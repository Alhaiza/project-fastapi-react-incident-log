# Panduan Deployment Produksi — VPS Ubuntu 24.04 + Dokploy + GHCR

Panduan operasional end-to-end untuk men-deploy **Tactical Incident & Operations Log** ke VPS Ubuntu 24.04 LTS menggunakan **Dokploy**, image pre-built dari **GitHub Container Registry (GHCR)**, dan otomasi **GitHub Actions**.

Seluruh langkah di bawah ini disinkronkan langsung dengan artefak produksi repositori:
- `compose.prod.yaml`
- `.env.prod.example`
- `.github/workflows/deploy.yml`
- `apps/web/nginx.conf`

---

## 1. Arsitektur & Prasyarat

### Alur Trafik & Isolasi Network

```mermaid
flowchart LR
    Internet["Internet HTTPS :443"] --> Traefik["Traefik (Dokploy)<br/>network: dokploy-network"]
    Traefik --> Web["web (Nginx non-root)<br/>expose :8080 | mem 128m"]
    Web -->|"app_net (internal)<br/>/api/v1/apps/*"| Backend["backend (FastAPI non-root)<br/>expose :8020 | mem 512m"]
    Migrate["migrate (alembic upgrade head)<br/>one-shot | mem 256m"] -->|"service_completed_successfully"| Backend
    Migrate -->|"prod_db_net"| Postgres["PostgreSQL 16<br/>postgres:5432 (db_tactical_incident)"]
    Backend -->|"prod_db_net"| Postgres
    Backend -->|"prod_db_net"| Redis["Redis 7<br/>redis:6379"]
```

### Ringkasan Service di `compose.prod.yaml`

| Service | Image GHCR | Port Internal | Batas RAM | Network | Peran |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `migrate` | `${GHCR_IMAGE_PREFIX}-backend:${IMAGE_TAG}` | — | `256m` | `db_net` (`prod_db_net`) | Inisialisasi skema (`alembic upgrade head`, advisory lock `7271001`, `restart: "no"`). |
| `backend` | `${GHCR_IMAGE_PREFIX}-backend:${IMAGE_TAG}` | `8020` (`expose` saja) | `512m` | `db_net`, `app_net` | FastAPI API non-root (`UID 10001`), menunggu `migrate` selesai sukses, healthcheck `/monitoring/threadpool`. |
| `web` | `${GHCR_IMAGE_PREFIX}-web:${IMAGE_TAG}` | `8080` (`expose` saja) | `128m` | `app_net`, `proxy_net` (`dokploy-network`) | Nginx SPA non-root (`UID 101`), proxy `/api/v1/apps/` & `/cdn-assets/`, healthcheck `/healthz`. |

Seluruh container berjalan tanpa publikasi `ports:` host, memakai `read_only: true`, `tmpfs: [/tmp]`, `cap_drop: [ALL]`, `security_opt: [no-new-privileges:true]`, dan rotasi log `json-file` (`10m` × 3).

### Prasyarat Minimum
- **VPS:** Ubuntu 24.04 LTS, minimal **2 vCPU, 4 GB RAM, 40 GB SSD/NVMe**.
- **DNS:** A-Record domain aplikasi (misal `incidents.example.com`) dan opsional subdomain panel Dokploy (misal `dokploy.example.com`) diarahkan ke IP publik VPS.
- **SSH Public Key:** Pasangan kunci SSH lokal (`ssh-ed25519`) sudah siap di mesin operator.
- **GitHub PAT (khusus package GHCR private):** Personal Access Token (Classic) dengan scope minimal **`read:packages`** agar Dokploy dapat menarik image dari `ghcr.io`.

---

## 2. Langkah 1 — Hardening Awal VPS Ubuntu 24.04 (SSH Key-Only & UFW)

Login pertama kali ke VPS sebagai `root`, lalu jalankan perintah berikut secara berurutan.

### 2.1 Update OS & Buat User Non-Root (`deploy`)

```bash
apt update && apt upgrade -y

# Buat user operasional non-root dengan hak sudo
adduser --gecos "" deploy
usermod -aG sudo deploy

# Salin authorized_keys dari root ke user deploy
mkdir -p /home/deploy/.ssh
cp /root/.ssh/authorized_keys /home/deploy/.ssh/authorized_keys
chown -R deploy:deploy /home/deploy/.ssh
chmod 700 /home/deploy/.ssh
chmod 600 /home/deploy/.ssh/authorized_keys
```

### 2.2 Nonaktifkan Login `root` & Autentikasi Password (Termasuk Drop-In Ubuntu 24.04)

> [!IMPORTANT]
> Di Ubuntu 24.04, `sshd_config` memuat `/etc/ssh/sshd_config.d/*.conf` lebih awal (seperti `50-cloud-init.conf` yang sering berisi `PasswordAuthentication yes`). Karena OpenSSH menganut aturan **nilai pertama yang cocok menang**, buat file drop-in berawalan `00-` agar selalu menang sebelum `50-cloud-init.conf`.

```bash
# Periksa drop-in SSH bawaan cloud provider
ls -la /etc/ssh/sshd_config.d/
grep -rnE "PasswordAuthentication|PermitRootLogin|KbdInteractiveAuthentication" /etc/ssh/sshd_config /etc/ssh/sshd_config.d/ || true

# Buat drop-in hardening prioritas tertinggi (00- selalu dievaluasi sebelum 50-cloud-init.conf)
cat <<'EOF' > /etc/ssh/sshd_config.d/00-hardening.conf
PermitRootLogin no
PasswordAuthentication no
KbdInteractiveAuthentication no
ChallengeResponseAuthentication no
PubkeyAuthentication yes
MaxAuthTries 3
EOF

# Validasi sintaks dan verifikasi konfigurasi efektif
sshd -t
sshd -T | grep -E '^(permitrootlogin|passwordauthentication|kbdinteractiveauthentication|pubkeyauthentication) '

# Reload layanan SSH (Ubuntu 24.04 memakai unit 'ssh')
systemctl reload ssh
```

> [!WARNING]
> **WAJIB UJI LOGIN DI TERMINAL BARU SEBELUM MENUTUP SESI INI!**
> Buka terminal baru di komputer lokal lalu uji:
> `ssh deploy@<IP_VPS>` dan pastikan `sudo whoami` mengembalikan `root`. Hanya tutup sesi `root` lama setelah login SSH sebagai `deploy` terbukti berhasil.

### 2.3 Konfigurasi Firewall UFW

Jalankan sebagai user `deploy` (dengan `sudo`):

```bash
sudo ufw default deny incoming
sudo ufw default allow outgoing
sudo ufw allow 22/tcp comment 'SSH'
sudo ufw allow 80/tcp comment 'HTTP (ACME / Redirect HTTPS)'
sudo ufw allow 443/tcp comment 'HTTPS'
sudo ufw --force enable
sudo ufw status verbose
```

> [!NOTE]
> **Mengapa port `5432` (PostgreSQL), `6379` (Redis), dan `8020` (FastAPI) tidak dibuka di UFW?**
> Docker menulis aturan `iptables` langsung yang dapat melewati filter UFW jika container mempublikasikan port ke `0.0.0.0`. Oleh karena itu, database dan backend **tidak pernah diberi `ports:` host** (hanya diakses internal lewat `prod_db_net` dan `app_net`), sehingga tidak ada port DB/API yang terekspos ke internet maupun ke host.

---

## 3. Langkah 2 — Instalasi Dokploy & Koneksi Registry GHCR

### 3.1 Instalasi Dokploy

Jalankan di VPS sebagai user dengan `sudo` (atau `root`):

```bash
curl -sSL https://dokploy.com/install.sh | sh
```

Setelah instalasi selesai:
1. Buka `http://<IP_VPS>:3000` sesegera mungkin dan buat akun administrator pertama kali.
2. Segera masuk ke **Settings → Server Domain**, arahkan subdomain khusus panel (misal `dokploy.example.com`) dengan **HTTPS (Let's Encrypt)** agar dashboard Dokploy tidak lagi diakses lewat HTTP port `3000`.
3. Setelah dashboard dapat diakses melalui `https://dokploy.example.com`, tutup akses publik port `3000` (pastikan tidak ada rule UFW `3000/tcp`).

### 3.2 Tambahkan Kredensial GHCR (Untuk Image Private)

1. Di GitHub, buat **Personal Access Token (Classic)** dengan permission **`read:packages`**.
2. Di dashboard Dokploy, buka **Settings → Registry → Add Registry**:
   - **Registry Name:** `ghcr`
   - **Registry URL:** `ghcr.io`
   - **Username:** `<github-username-lowercase>`
   - **Password / Token:** `<GITHUB_PAT_READ_PACKAGES>`
3. Simpan dan klik **Test Registry** untuk memastikan autentikasi ke `ghcr.io` berhasil.

---

## 4. Langkah 3 — Setup PostgreSQL 16 + Redis 7 di Private Network (`prod_db_net`)

Buat external Docker network privat yang akan dipakai bersama oleh database dan service `migrate` + `backend`:

```bash
docker network create prod_db_net
```

Jalankan stack database privat (bisa dibuat sebagai project Compose terpisah di Dokploy bernama `shared-db` atau dijalankan di `/opt/prod-db/compose.yaml` pada VPS). **Perhatikan: nol blok `ports:` dan hanya terhubung ke `prod_db_net`.**

```yaml
# /opt/prod-db/compose.yaml
name: prod-db

services:
  postgres:
    image: postgres:16-alpine
    container_name: prod-postgres
    restart: unless-stopped
    mem_limit: 768m
    security_opt:
      - no-new-privileges:true
    environment:
      POSTGRES_USER: ${POSTGRES_USER:?Set POSTGRES_USER}
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD:?Set POSTGRES_PASSWORD}
      POSTGRES_DB: db_tactical_incident
    volumes:
      - prod_pg_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U \"$${POSTGRES_USER}\" -d db_tactical_incident"]
      interval: 10s
      timeout: 5s
      retries: 5
      start_period: 15s
    logging:
      driver: json-file
      options:
        max-size: "10m"
        max-file: "3"
    networks:
      - prod_db_net

  redis:
    image: redis:7-alpine
    container_name: prod-redis
    restart: unless-stopped
    mem_limit: 256m
    security_opt:
      - no-new-privileges:true
    environment:
      REDIS_PASSWORD: ${REDIS_PASSWORD:?Set REDIS_PASSWORD}
      REDISCLI_AUTH: ${REDIS_PASSWORD:?Set REDIS_PASSWORD}
    command:
      - sh
      - -c
      - exec redis-server --appendonly yes --maxmemory 192mb --maxmemory-policy allkeys-lru --requirepass "$${REDIS_PASSWORD}"
    volumes:
      - prod_redis_data:/data
    healthcheck:
      test: ["CMD-SHELL", "redis-cli ping | grep -q PONG"]
      interval: 10s
      timeout: 5s
      retries: 5
      start_period: 10s
    logging:
      driver: json-file
      options:
        max-size: "10m"
        max-file: "3"
    networks:
      - prod_db_net

volumes:
  prod_pg_data:
  prod_redis_data:

networks:
  prod_db_net:
    external: true
    name: prod_db_net
```

Siapkan file env lokal VPS (hak akses ketat `600`, jangan pernah di-commit) dan nyalakan stack DB:

```bash
sudo mkdir -p /opt/prod-db && sudo chown deploy:deploy /opt/prod-db
cat <<'EOF' > /opt/prod-db/.env
POSTGRES_USER=incident_app
POSTGRES_PASSWORD=CHANGE_ME_STRONG_PG_PASSWORD
REDIS_PASSWORD=CHANGE_ME_STRONG_REDIS_PASSWORD
EOF
chmod 600 /opt/prod-db/.env

# Ganti nilai CHANGE_ME_* di /opt/prod-db/.env (misal dengan: openssl rand -hex 24)
# Lalu nyalakan dan tunggu sampai healthy:
docker compose -f /opt/prod-db/compose.yaml --env-file /opt/prod-db/.env up -d --wait
docker compose -f /opt/prod-db/compose.yaml ps
```

---

## 5. Langkah 4 — Deploy & Menghubungkan `compose.prod.yaml` di Dokploy

### 5.1 Buat Service Docker Compose di Dokploy
1. Buka **Projects → Create Project** (misal `incident-log`) → **Create Service → Compose**.
2. Pada tab **General → Provider**, hubungkan repository GitHub proyek:
   - **Branch:** `main`
   - **Compose Path:** `./compose.prod.yaml` *(wajib `compose.prod.yaml`, bukan `compose.yaml`)*
3. Pastikan Dokploy memiliki network `dokploy-network` (bawaan instalasi Dokploy; cek dengan `docker network ls | grep dokploy`).

### 5.2 Tabel Environment Variables Wajib (Sinkron 1:1 dengan `.env.prod.example`)

Masukkan seluruh variabel berikut pada tab **Environment** di Dokploy (ganti semua `CHANGE_ME_*` dengan nilai kuat produksi; gunakan `openssl rand -hex 32` untuk secret):

| Key | Wajib | Nilai Contoh / Default Aman | Keterangan |
| :--- | :--- | :--- | :--- |
| `GHCR_IMAGE_PREFIX` | Ya | `ghcr.io/change-me-owner/tactical-incident` | **Wajib huruf kecil semua**, sesuai `ghcr.io/<owner>/tactical-incident`. |
| `IMAGE_TAG` | Ya | `latest` atau `sha-51e6f46` | Tag deterministik dari GHCR (`sha-<7>` disarankan untuk rilis ter-pin). |
| `PROD_DB_NETWORK` | Ya | `prod_db_net` | Nama network eksternal tempat `postgres` & `redis` berjalan. |
| `PROD_PROXY_NETWORK` | Ya | `dokploy-network` | Nama network reverse proxy Dokploy (`coolify` jika memakai Coolify). |
| `BE_DATABASE_URL` | Ya | `postgresql+psycopg2://incident_app:CHANGE_ME_STRONG_PG_PASSWORD@postgres:5432/db_tactical_incident` | Hostname **`postgres`** adalah nama service di `prod_db_net` (bukan `localhost`). |
| `BE_REDIS_HOST` | Ya | `redis` | Nama service Redis di `prod_db_net`. |
| `BE_REDIS_PORT` | Ya | `6379` | Port internal Redis. |
| `BE_REDIS_PASSWORD` | Ya | `CHANGE_ME_STRONG_REDIS_PASSWORD` | Harus sama dengan `REDIS_PASSWORD` di stack DB. |
| `BE_REDIS_DB` | Ya | `0` | Index database Redis. |
| `BE_JWT_ACTIVE` | Ya | `true` | **Wajib `true` di produksi** agar semua route terproteksi `JWTBearer`. |
| `BE_JWT_ALGORITH` | Ya | `HS256` | Algoritma penandatanganan JWT. |
| `BE_JWT_EXPIRED` | Ya | `3600` | Masa berlaku access token (detik). |
| `BE_JWT_REFRESH` | Ya | `604800` | Masa berlaku refresh token (detik). |
| `BE_LIFETIME_JWT` | Ya | `604800` | Lifetime JWT sesi (detik). |
| `BE_JWT_SECRET` | Ya | `CHANGE_ME_STRONG_JWT_SECRET_MIN_32_CHARS` | Secret penandatanganan JWT & `SessionMiddleware` (min 32 karakter acak). |
| `BE_CORS_ORIGINS` | Ya | `https://incidents.example.com` | Daftar origin produksi dipisah koma (tanpa trailing slash; `*` otomatis diblokir). |
| `BE_ACTIVE_ROUTERS` | Ya | `{}` | Peta filter endpoint aktif (`{}` = semua endpoint router aktif). |
| `BE_ENABLED_ROUTERS` | Opsional | *(kosong)* | Kosong = aktifkan semua router (`auth,group,incident,permission,user`). |
| `BE_ALLOWED_GATEWAY_NETWORKS` | Opsional | *(kosong)* | CIDR gateway bila mengaktifkan API gateway filter. |
| `BE_BASE_RESPONSE_CASE` | Ya | `camelCase` | Format casing response JSON. |
| `BE_EXCLUDE_UPLOAD_EXTENSIONS` | Opsional | *(kosong)* | Daftar ekstensi upload yang diblokir (pisah koma). |
| `BE_ENC_ACTIVE` | Ya | `false` | Aktifkan enkripsi payload AES bila klien mendukung (`false` default). |
| `BE_ENC_SECRET` | Ya | `CHANGE_ME_32_HEX_ENC_SECRET_KEY0` | Kunci AES 32 karakter (wajib diisi di `BaseSetting`). |
| `BE_ENC_SECRET_PERMISSION` | Ya | `CHANGE_ME_32_HEX_PERM_SECRET_KY0` | Kunci AES permission 32 karakter (wajib diisi di `BaseSetting`). |
| `BE_MAX_THREADS_WORKERS` | Opsional | `64` | Maksimal threadpool sync FastAPI. |
| `BE_RATE_LIMIT` | Opsional | `100000` | Batas request per window pada `RateLimitMiddleware`. |
| `BE_RATE_LIMIT_WINDOW` | Opsional | `60` | Durasi window rate limit (detik). |
| `BE_PROOFY_API_KEY` | Ya | `CHANGE_ME_PROOFY_API_KEY` | Key layanan Proofy (wajib terisi di `BaseSetting`; gunakan placeholder aman bila tidak dipakai). |
| `BE_PROOFY_URL` | Ya | `https://proofy.example.com` | URL layanan Proofy. |
| `BE_SMTP_EMAIL` | Ya | `noreply@example.com` | Alamat email pengirim SMTP. |
| `BE_SMTP_PASSWORD` | Opsional | `CHANGE_ME_SMTP_PASSWORD` | Password akun SMTP. |
| `BE_SMTP_HOST` | Ya | `smtp.example.com` | Host server SMTP. |
| `BE_SMTP_PORT` | Ya | `587` | Port SMTP (`587` untuk STARTTLS). |
| `BE_SMTP_USE_TLS` | Ya | `true` | Aktifkan STARTTLS. |
| `BE_SMTP_TYPE` | Ya | `smtp` | Tipe konfigurasi SMTP (`smtp` atau `google`). |
| `BE_SMTP_SENDER` | Opsional | `noreply@example.com` | Header `From` SMTP. |
| `BE_S3FS_KEY` | Ya | `CHANGE_ME_S3FS_ACCESS_KEY` | Access key S3/R2 (wajib terisi di `BaseSetting`). |
| `BE_S3FS_SECRET` | Ya | `CHANGE_ME_S3FS_SECRET_KEY` | Secret key S3/R2. |
| `BE_S3FS_END_POINT` | Ya | `https://s3.example.com` | Endpoint S3/R2. |
| `BE_S3FS_PATH_AGENT` | Ya | `/tmp` | Bucket/path target S3 (`s3://<bucket>` atau `/tmp`). |
| `BE_KAFKA_SERVER` | Opsional | *(kosong)* | Broker Kafka (kosongkan bila ekstraksi file Kafka tidak dipakai). |
| `BE_KAFKA_TOPIC_FILE_EXTRACTION` | Opsional | *(kosong)* | Nama topic Kafka ekstraksi file. |
| `BE_KAFKA_MAX_REQUEST` | Opsional | `1048576` | Maksimal ukuran pesan Kafka (byte). |

### 5.3 Pengaturan Domain & HTTPS di Dokploy
1. Buka tab **Domains → Add Domain** pada service Compose:
   - **Service Name:** `web`
   - **Host:** `incidents.example.com`
   - **Container Port:** **`8080`**
   - **HTTPS:** Aktif (**Certificate Provider: Let's Encrypt**)
2. **Jangan membuat domain atau port mapping untuk service `backend` (`8020`).** Semua permintaan frontend menuju API masuk secara *same-origin* lewat `https://incidents.example.com/api/v1/apps/*` dan diteruskan internal oleh Nginx ke `http://backend:8020/*`.
3. Klik **Deploy** untuk rilis perdana. Dokploy akan menarik image GHCR, menjalankan `migrate` hingga selesai (`alembic upgrade head`), menyalakan `backend` hingga `healthy`, lalu menyalakan `web`.

### 5.4 Integrasi Auto-Deploy GitHub Actions (`.github/workflows/deploy.yml`)
1. Di Dokploy, buka tab **Deployments / Advanced → Webhook URL** dan salin URL webhook deploy (serta token/header jika diaktifkan).
2. Di GitHub repository, buka **Settings → Environments → `production`** (buat environment `production` jika belum ada) lalu tambahkan:
   - **Secret `DEPLOY_WEBHOOK_URL`:** URL webhook Dokploy.
   - **Secret `DEPLOY_WEBHOOK_TOKEN`:** *(Opsional)* Bearer token jika endpoint webhook Dokploy/reverse proxy membutuhkannya.
   - **Variable `PROD_BASE_URL`:** `https://incidents.example.com` (tanpa trailing slash; memicu otomatis *post-deploy smoke test* 12×10s terhadap `/healthz` dan `/api/v1/apps/monitoring/threadpool`).
3. Mulai sekarang, setiap `push` ke `main` otomatis menjalankan: `test-backend` → `test-web` → `build-push` (`sha-<7>` + `latest` ke GHCR) → `deploy` (trigger webhook + smoke test).

---

## 6. Langkah 5 — Verifikasi Pasca-Deploy, Backup & Rollback Cepat

### 6.1 Suite Verifikasi Pasca-Deploy

Jalankan dari komputer lokal atau VPS setelah deploy selesai (ganti `https://incidents.example.com` dengan domain produksi Anda):

```bash
export PROD_URL="https://incidents.example.com"

# 1. Cek health Nginx & HTTPS valid (harus HTTP 200, body: ok)
curl -fsSI "${PROD_URL}/healthz"
curl -fsS "${PROD_URL}/healthz"

# 2. Cek health Backend via reverse proxy Nginx (harus HTTP 200 JSON)
curl -fsS "${PROD_URL}/api/v1/apps/monitoring/threadpool"

# 3. Cek proteksi JWT aktif (BE_JWT_ACTIVE=true -> wajib HTTP 401 tanpa header Authorization)
curl -sS -o /dev/null -w "Unauthenticated HTTP: %{http_code}\n" \
  -X POST "${PROD_URL}/api/v1/apps/incident/get-all" \
  -H "Content-Type: application/json" \
  -d '{"page":1,"size":5}'

# 4. Cek halaman SPA /incidents merespons 200 dan bersih dari placeholder {{...}}
curl -fsS "${PROD_URL}/incidents" | grep -q "Tactical Incident" && echo "SPA OK"
! curl -fsS "${PROD_URL}/incidents" | grep -q "{{" && echo "No placeholders OK"
```

Jalankan langsung di VPS untuk audit status container, migrasi Alembic, dan keterbukaan port:

```bash
# 5. Pastikan 'migrate' selesai dengan Exited (0), dan 'backend' + 'web' berstatus Up (healthy)
docker ps -a --format "table {{.Names}}\t{{.Image}}\t{{.Status}}\t{{.Ports}}"

# 6. Audit port listening di VPS — pastikan 5432, 6379, dan 8020 TIDAK tampil di 0.0.0.0 / [::]
sudo ss -tulpn | grep -E ':(22|80|443|3000|5432|6379|8020)\b'
```

### 6.2 Backup Berkala PostgreSQL (`pg_dump`)

Buat direktori backup di VPS dan jadwalkan cron harian (retensi 14 hari):

```bash
sudo mkdir -p /var/backups/db_tactical_incident && sudo chown deploy:deploy /var/backups/db_tactical_incident

# Uji backup manual terkompresi (format custom .dump, aman untuk pg_restore)
docker exec prod-postgres pg_dump -U incident_app -d db_tactical_incident -Fc \
  > "/var/backups/db_tactical_incident/db_tactical_incident_$(date +%F_%H%M).dump"
ls -lh /var/backups/db_tactical_incident/
```

Tambahkan ke `crontab -e` milik user `deploy` (jalan setiap pukul 02:00 UTC + hapus file >14 hari):

```cron
0 2 * * * docker exec prod-postgres pg_dump -U incident_app -d db_tactical_incident -Fc > /var/backups/db_tactical_incident/db_tactical_incident_$(date +\%F_\%H\%M).dump && find /var/backups/db_tactical_incident -name "*.dump" -mtime +14 -delete
```

### 6.3 Prosedur Rollback Cepat ke Tag `sha-<7>` Sebelumnya

Jika rilis terbaru bermasalah, lakukan rollback (< 1 menit) dengan salah satu cara berikut:

- **Opsi A — Melalui Dashboard Dokploy (Paling Cepat):**
  1. Buka **Environment** pada service Compose di Dokploy.
  2. Ubah `IMAGE_TAG` dari `latest` (atau tag bermasalah) menjadi tag stabil sebelumnya, misal `sha-51e6f46`.
  3. Klik **Save** → **Deploy**.
- **Opsi B — Melalui GitHub Actions (`workflow_dispatch`):**
  1. Buka tab **Actions → Build and Deploy Production → Run workflow**.
  2. Isi input **`deploy_tag`** dengan tag GHCR sebelumnya (misal `sha-51e6f46`) lalu klik **Run workflow**.
  3. Job `build-push` otomatis melewati rebuild image dan langsung memicu webhook deploy + *post-deploy smoke test* menggunakan tag tersebut.
- **Rollback Skema DB (hanya bila migrasi terakhir perlu dibatalkan dan aman terhadap data):**
  ```bash
  docker exec -it <nama-container-backend> alembic downgrade -1
  ```
