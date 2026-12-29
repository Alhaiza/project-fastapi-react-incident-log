---
name: fastapi-alembic-migration
description: Menulis, mereview, dan men-debug migration Alembic untuk PostgreSQL agar aman dari lock contention dan deadlock, terutama saat dijalankan sebagai Job di Kubernetes. Gunakan skill ini setiap kali user membuat atau mengubah file migration Alembic (alembic revision, autogenerate, op.add_column, op.create_index, op.alter_column, dll), mengedit env.py, menyiapkan job/Helm hook migration, atau melaporkan migration yang hang, timeout, "deadlock detected", "lock timeout", aplikasi macet saat deploy, atau pod migration yang terus restart, walaupun user tidak menyebut kata "lock" atau "deadlock". Also use for English requests about Alembic/SQLAlchemy Postgres migrations, zero-downtime schema changes, or migration jobs stuck in Kubernetes.
---

# Alembic Migration (PostgreSQL + Kubernetes)

Tujuan skill ini: setiap migration yang ditulis atau direview harus bisa jalan di database production yang sedang melayani traffic tanpa membuat aplikasi macet dan tanpa deadlock.

## Konsep inti yang harus selalu diingat

Kebanyakan "deadlock" saat migration sebenarnya adalah **lock queue blocking**:

1. Ada transaksi panjang dari aplikasi (report, worker, sesi `idle in transaction`) yang memegang lock ringan di tabel.
2. Migration menjalankan DDL yang butuh `ACCESS EXCLUSIVE` dan menunggu.
3. Antrian lock Postgres bersifat FIFO, sehingga **semua query baru ke tabel itu, termasuk SELECT, ikut antri di belakang migration**.
4. Aplikasi timeout, pool habis, health check gagal, pod restart.

Deadlock sungguhan (`ERROR: deadlock detected`, SQLSTATE `40P01`) muncul dari siklus saling tunggu, biasanya karena migration dan aplikasi mengambil lock beberapa tabel dengan urutan berbeda, foreign key yang mengunci tabel parent, atau UPDATE besar dalam satu transaksi.

Faktor yang memperparah di Kubernetes:
- Migration dijalankan di startup aplikasi atau `initContainer`, sehingga N replica = N migrator yang saling berebut.
- Pod di-kill (deadline, OOM, evict) tapi sesi Postgres-nya masih hidup dan memegang lock.
- Job retry lewat `backoffLimit` bertabrakan dengan sesi zombie dari percobaan sebelumnya.
- Koneksi lewat PgBouncer mode transaction membuat advisory lock berbasis sesi tidak efektif.
- Pod versi lama masih melayani traffic saat migration versi baru berjalan.

**Default Alembic yang berbahaya:** di Postgres, `alembic upgrade head` menjalankan semua revision pending dalam **satu transaksi**. Lock dari revision pertama baru dilepas setelah revision terakhir selesai. Selalu pakai `transaction_per_migration=True`.

## Alur kerja

### Saat menulis migration baru
1. Tentukan apakah tabel yang disentuh besar atau sering ditulis. Kalau ragu, perlakukan sebagai besar.
2. Pilih pola aman dari tabel "Operasi berisiko" di bawah.
3. Pisahkan: satu revision = satu tabel berat atau satu operasi berat. Schema change dan data backfill dipisah.
4. Tulis `downgrade()` dengan pola aman yang sama (misalnya `drop_index` juga `CONCURRENTLY`).
5. Sarankan user mengecek SQL hasilnya dengan `alembic upgrade <rev_sebelumnya>:<rev_baru> --sql`.

### Saat mereview migration (termasuk hasil autogenerate)
Hasil `--autogenerate` hampir selalu memakai DDL versi blocking. Periksa setiap operasi terhadap tabel di bawah, lalu laporkan dengan format "Format review".

### Saat men-debug migration yang hang atau deadlock
1. Minta atau jalankan query diagnosa (bagian "Diagnosa").
2. Identifikasi pemblokir: transaksi aplikasi yang panjang, sesi migration lama, atau migrator paralel.
3. Perbaiki akar masalah (timeout di aplikasi, satu migrator, pola DDL aman), bukan hanya menaikkan timeout.

## Operasi berisiko dan pengganti yang aman

| Operasi | Masalah | Pola aman |
|---|---|---|
| `op.create_index(...)` | Memblokir write selama build index | `postgresql_concurrently=True` di dalam `autocommit_block()` |
| `op.drop_index(...)` | `ACCESS EXCLUSIVE` | `postgresql_concurrently=True` di dalam `autocommit_block()` |
| `op.create_foreign_key(...)` | Scan penuh sambil mengunci kedua tabel | `ADD CONSTRAINT ... NOT VALID`, lalu `VALIDATE CONSTRAINT` di revision terpisah |
| `op.create_check_constraint(...)` | Scan penuh di bawah lock berat | Sama: `NOT VALID` lalu `VALIDATE` |
| `op.alter_column(nullable=False)` | Scan penuh di bawah `ACCESS EXCLUSIVE` | CHECK `(col IS NOT NULL) NOT VALID` → `VALIDATE` → `SET NOT NULL` (PG12+ tidak scan ulang) → drop CHECK |
| `op.alter_column(type_=...)` | Biasanya rewrite seluruh tabel | Kolom baru → backfill batch → aplikasi baca kolom baru → drop kolom lama |
| `op.add_column(..., server_default=<volatile>)` | Default volatile (misal `now()`, `gen_random_uuid()`) me-rewrite tabel | Default konstan aman di PG11+. Untuk volatile: tambah kolom tanpa default, backfill, lalu set default |
| `op.add_column(..., nullable=False)` tanpa default | Gagal kalau tabel ada isinya | Tambah nullable dulu, backfill, lalu pola NOT NULL di atas |
| `op.execute("UPDATE ...")` besar | Row lock lama, rawan deadlock, WAL membengkak | Backfill batch dengan keyset pagination di `autocommit_block()` |
| `op.rename_table` / `rename_column` | Aplikasi versi lama langsung error | Expand–contract: buat baru, dual-write, pindahkan pembaca, hapus lama |
| `op.drop_column` / `drop_table` | Aplikasi versi lama masih mengaksesnya | Hapus dulu pemakaian di kode dan deploy, baru drop di rilis berikutnya |
| Banyak tabel besar dalam satu revision | Lock menumpuk, peluang siklus | Pecah per tabel. Kalau terpaksa, urutan konsisten (parent → child) |

## Template

### env.py

Gabungkan advisory lock (hanya satu migrator), timeout, keepalive, dan transaksi per revision. Untuk SQLAlchemy 2.x.

```python
from sqlalchemy import engine_from_config, pool, text
from alembic import context

MIGRATION_LOCK_ID = 7271001  # angka bebas, konsisten antar deploy

def run_migrations_online():
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
        connect_args={
            "application_name": "fastapi-alembic-migration",
            "keepalives": 1,
            "keepalives_idle": 30,
            "keepalives_interval": 10,
            "keepalives_count": 3,
        },
    )

    with connectable.connect() as conn:
        # Ambil advisory lock dulu: migrator kedua menunggu di sini.
        conn.execute(text("SELECT pg_advisory_lock(:id)"), {"id": MIGRATION_LOCK_ID})
        # Timeout di-set SETELAH lock didapat agar migrator kedua tidak langsung error.
        conn.execute(text("SET lock_timeout = '5s'"))
        conn.execute(text("SET statement_timeout = '30min'"))
        conn.commit()

        try:
            context.configure(
                connection=conn,
                target_metadata=target_metadata,
                transaction_per_migration=True,
            )
            with context.begin_transaction():
                context.run_migrations()
        finally:
            conn.execute(text("SELECT pg_advisory_unlock(:id)"), {"id": MIGRATION_LOCK_ID})
            conn.commit()
```

Alasan tiap bagian:
- `lock_timeout` membuat migration gagal cepat daripada membuat seluruh aplikasi antri di belakangnya. Gagal cepat lalu retry jauh lebih murah daripada downtime.
- `transaction_per_migration=True` memperpendek waktu lock dipegang, dan retry melanjutkan dari revision yang gagal.
- Keepalive membuat sesi dari pod yang mati cepat terdeteksi dan lock-nya dilepas.
- `application_name` memudahkan pencarian sesi migration di `pg_stat_activity`.
- Koneksi migrator harus langsung ke Postgres (atau PgBouncer mode session), karena advisory lock berbasis sesi.

Override per revision: `op.execute("SET LOCAL lock_timeout = '2s'")` di awal `upgrade()`.

### migrate.py (entrypoint dengan retry)

```python
import sys, time
from alembic import command
from alembic.config import Config
from sqlalchemy.exc import DBAPIError

RETRYABLE = {"55P03", "40P01"}  # lock_not_available, deadlock_detected
MAX_ATTEMPTS = 6

for attempt in range(1, MAX_ATTEMPTS + 1):
    try:
        command.upgrade(Config("alembic.ini"), "head")
        sys.exit(0)
    except DBAPIError as e:
        code = getattr(e.orig, "pgcode", None) or getattr(e.orig, "sqlstate", None)
        if code in RETRYABLE and attempt < MAX_ATTEMPTS:
            wait = min(2 ** attempt, 60)
            print(f"[migrate] lock conflict {code}, retry {attempt} dalam {wait}s", flush=True)
            time.sleep(wait)
            continue
        raise
```

Jangan retry `57014` (statement_timeout). Itu tanda operasinya terlalu berat dan perlu diubah polanya. `pgcode` untuk psycopg2, `sqlstate` untuk psycopg 3.

### Index concurrently

```python
def upgrade():
    with op.get_context().autocommit_block():
        op.create_index(
            "ix_orders_customer_id", "orders", ["customer_id"],
            postgresql_concurrently=True, if_not_exists=True,
        )

def downgrade():
    with op.get_context().autocommit_block():
        op.drop_index(
            "ix_orders_customer_id", table_name="orders",
            postgresql_concurrently=True, if_exists=True,
        )
```

`postgresql_concurrently=True` menghasilkan SQL `CREATE INDEX CONCURRENTLY`. Cek dengan `alembic upgrade --sql`.

Varian SQL mentah, berguna untuk unique index, partial index, atau index ekspresi:

```python
def upgrade():
    with op.get_context().autocommit_block():
        op.execute("""
            CREATE INDEX CONCURRENTLY IF NOT EXISTS ix_orders_customer_id
            ON orders (customer_id)
        """)
        op.execute("""
            CREATE UNIQUE INDEX CONCURRENTLY IF NOT EXISTS ux_users_email_lower
            ON users (lower(email))
        """)
        op.execute("""
            CREATE INDEX CONCURRENTLY IF NOT EXISTS ix_orders_pending
            ON orders (created_at)
            WHERE status = 'pending'
        """)

def downgrade():
    with op.get_context().autocommit_block():
        op.execute("DROP INDEX CONCURRENTLY IF EXISTS ix_orders_pending")
        op.execute("DROP INDEX CONCURRENTLY IF EXISTS ux_users_email_lower")
        op.execute("DROP INDEX CONCURRENTLY IF EXISTS ix_orders_customer_id")
```

Aturan penting untuk `CONCURRENTLY`:
- Wajib di dalam `autocommit_block()`. Tanpa itu, Postgres menolak dengan error `CREATE INDEX CONCURRENTLY cannot run inside a transaction block`.
- Satu statement per `op.execute`. Jangan gabungkan beberapa statement dalam satu string, karena dikirim sebagai satu transaksi implisit.
- Masih menunggu transaksi lain yang sedang berjalan di tabel itu selesai (dua kali, di awal dan di akhir build). `lock_timeout` tetap berlaku, jadi retry tetap diperlukan.
- Butuh waktu lebih lama dan scan tabel dua kali dibanding index biasa. Itu harga yang wajar untuk tidak memblokir write.
- Untuk unique index berbasis constraint: buat `CREATE UNIQUE INDEX CONCURRENTLY` dulu, lalu `ALTER TABLE ... ADD CONSTRAINT nama UNIQUE USING INDEX nama_index` di revision berikutnya.

Jika `CONCURRENTLY` gagal di tengah, Postgres meninggalkan index `INVALID` dan `if_not_exists` akan melewatinya. Untuk tabel kritikal, drop index invalid sebelum membuat ulang:

```python
op.execute("""
DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM pg_index i JOIN pg_class c ON c.oid = i.indexrelid
             WHERE c.relname = 'ix_orders_customer_id' AND NOT i.indisvalid) THEN
    EXECUTE 'DROP INDEX ix_orders_customer_id';
  END IF;
END $$;
""")
```

`DROP INDEX` di blok ini tidak concurrent, tapi index invalid tidak dipakai query sehingga dampaknya kecil. `if_not_exists`/`if_exists` butuh Alembic 1.12+.

### Foreign key dua tahap

```python
# revision A
def upgrade():
    op.execute("""
        ALTER TABLE orders
        ADD CONSTRAINT fk_orders_customer
        FOREIGN KEY (customer_id) REFERENCES customers(id) NOT VALID
    """)

# revision B (file terpisah)
def upgrade():
    op.execute("ALTER TABLE orders VALIDATE CONSTRAINT fk_orders_customer")
```

### NOT NULL tanpa scan di bawah lock berat

```python
# revision A
def upgrade():
    op.execute("ALTER TABLE orders ADD CONSTRAINT orders_status_nn CHECK (status IS NOT NULL) NOT VALID")

# revision B
def upgrade():
    op.execute("ALTER TABLE orders VALIDATE CONSTRAINT orders_status_nn")
    op.alter_column("orders", "status", nullable=False)  # PG12+ memakai CHECK, tanpa scan
    op.drop_constraint("orders_status_nn", "orders", type_="check")
```

### Backfill batch

```python
import sqlalchemy as sa

BATCH = 5000

def upgrade():
    conn = op.get_bind()
    with op.get_context().autocommit_block():
        last_id = 0
        while True:
            rows = conn.execute(sa.text("""
                WITH batch AS (
                    SELECT id FROM orders
                    WHERE id > :last_id
                    ORDER BY id
                    LIMIT :batch
                )
                UPDATE orders o
                SET status_v2 = o.status
                FROM batch
                WHERE o.id = batch.id
                RETURNING o.id
            """), {"last_id": last_id, "batch": BATCH}).fetchall()
            if not rows:
                break
            last_id = max(r[0] for r in rows)
```

Untuk tabel sangat besar, sarankan memindahkan backfill ke job terpisah di luar Alembic agar deploy tidak tertahan lama.

### Kubernetes Job

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: db-migrate-{{ .Release.Revision }}
  annotations:
    "helm.sh/hook": pre-install,pre-upgrade
    "helm.sh/hook-weight": "0"
    "helm.sh/hook-delete-policy": before-hook-creation
spec:
  parallelism: 1
  completions: 1
  backoffLimit: 2
  activeDeadlineSeconds: 2400   # lebih besar dari statement_timeout
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: migrate
          image: your-app:{{ .Values.image.tag }}
          command: ["python", "migrate.py"]
          env:
            - name: DATABASE_URL
              valueFrom:
                secretKeyRef: { name: db-direct, key: url }
```

Aturan:
- Jangan jalankan `alembic upgrade head` di startup aplikasi atau `initContainer`.
- `activeDeadlineSeconds` harus lebih besar dari `statement_timeout` agar Postgres yang membatalkan query secara bersih, bukan Kubernetes yang membunuh pod di tengah transaksi.
- `DATABASE_URL` untuk migrator mengarah langsung ke Postgres.

### Pengaturan di sisi database

```sql
ALTER DATABASE mydb SET idle_in_transaction_session_timeout = '60s';
ALTER SYSTEM SET log_lock_waits = on;
SELECT pg_reload_conf();
```

Sesi `idle in transaction` dari aplikasi adalah pemblokir migration yang paling umum.

## Diagnosa

Siapa memblokir siapa:

```sql
SELECT a.pid,
       pg_blocking_pids(a.pid) AS blocked_by,
       a.application_name,
       a.state,
       now() - a.xact_start AS xact_age,
       a.wait_event_type,
       left(a.query, 120) AS query
FROM pg_stat_activity a
WHERE a.datname = current_database()
  AND (cardinality(pg_blocking_pids(a.pid)) > 0
       OR a.pid IN (SELECT unnest(pg_blocking_pids(pid)) FROM pg_stat_activity))
ORDER BY xact_age DESC NULLS LAST;
```

Transaksi tertua dan sesi migration yang tertinggal:

```sql
SELECT pid, application_name, client_addr, state,
       now() - xact_start AS umur, left(query, 100)
FROM pg_stat_activity
WHERE xact_start IS NOT NULL
ORDER BY xact_start
LIMIT 20;
```

Pemegang advisory lock migration:

```sql
SELECT l.pid, a.application_name, a.state, now() - a.backend_start AS umur_sesi
FROM pg_locks l JOIN pg_stat_activity a USING (pid)
WHERE l.locktype = 'advisory' AND l.objid = 7271001;
```

Untuk deadlock sungguhan, cek log Postgres pada pesan `deadlock detected`: log menampilkan PID dan query yang membentuk siklus.

Penghentian darurat: `SELECT pg_terminate_backend(<pid>);`. Sarankan ini hanya setelah user memastikan pid tersebut aman dihentikan, dan jelaskan dampaknya (transaksi di-rollback).

## Format review

Saat mereview file migration atau env.py, gunakan struktur ini:

```markdown
## Ringkasan
[1–2 kalimat: aman / berisiko / harus diubah sebelum deploy]

## Temuan
### [Tingkat: Kritis | Perlu diperbaiki | Saran] — [nama operasi, file:baris]
Masalah: [lock apa yang diambil dan dampaknya di production]
Perbaikan:
[potongan kode pengganti]

## Checklist deploy
- [ ] transaction_per_migration=True
- [ ] lock_timeout dan statement_timeout di-set
- [ ] Hanya satu migrator (Job, parallelism 1, advisory lock)
- [ ] Index memakai CONCURRENTLY
- [ ] Constraint memakai NOT VALID + VALIDATE
- [ ] Backfill dalam batch, terpisah dari schema change
- [ ] Kode aplikasi versi lama tetap kompatibel dengan skema baru
```

"Kritis" dipakai untuk operasi yang bisa memblokir tabel besar atau membuat aplikasi versi lama error. "Perlu diperbaiki" untuk konfigurasi yang meningkatkan risiko (tanpa timeout, satu transaksi untuk semua revision). "Saran" untuk peningkatan observabilitas atau kerapian.

## Catatan

- Kalau ukuran tabel tidak diketahui, tanyakan atau sarankan `SELECT pg_size_pretty(pg_total_relation_size('nama_tabel'));`. Tabel kecil (ribuan baris) boleh memakai DDL biasa, tapi `lock_timeout` tetap wajib karena yang menentukan antrian adalah transaksi lain, bukan ukuran tabel.
- Sarankan linter seperti `squawk` di CI terhadap output `alembic upgrade --sql` untuk menangkap DDL berbahaya secara otomatis.
- Jangan menyarankan menaikkan `lock_timeout` sebagai solusi utama. Itu hanya memperpanjang waktu aplikasi antri. Cari dan hilangkan pemblokirnya.
