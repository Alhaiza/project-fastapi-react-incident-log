# Rencana Migrasi `be-fastapi`: MongoDB → PostgreSQL + SQLAlchemy

> Status: **Fase 0–9 SELESAI. Fase 10 (ERP add-on + purpose preset) SELESAI untuk base + scaffold-service; sisa 10.5 (`ai.py --addon`) menyusul.** Sisa lama: pecah `docs/database-schema.md` (ditunda terpisah).
> Disusun oleh: Rosso (El Master of Fire)
> Tanggal: lihat riwayat sesi

---

## 1. Tujuan

Mengubah `be-fastapi` dari MongoDB (pymongo) menjadi PostgreSQL + SQLAlchemy,
dengan arsitektur berlapis yang lebih bersih:

```
routers (schemas) → services → repositories → models (ORM) → DB
```

Sekaligus memberi rumah bagi skill `fastapi-alembic-migration` yang sudah disiapkan
(file sumber `alembic-migration-skills.md` di root repo, referensi transisi).

---

## 2. Kondisi Saat Ini (Hasil Audit)

### 2.1 Status template di repo

- `be-fastapi` **tidak terdaftar di `templates.json`** dan tidak disebut di
  `README.md`. Template backend yang aktif hanya `be-python` dan `be-rust`.
- `be-fastapi` tetap punya folder lengkap di `.ai/boilerplates/be-fastapi/`
  dan brains sendiri di `.ai/brains/fastapi/skills/` (20 skill + `orchestra.md`).
- **Kesimpulan:** `be-fastapi` berstatus *semi-legacy* — folder hidup, tapi
  tidak tersambung ke alur `python .ai init --template=...`.

### 2.2 Arsitektur saat ini

```
Router (tipis) → Service (logika + akses data) → BaseMongoRepository → MongoDB
```

Semua akses DB lewat satu pintu: `BaseMongoRepository` di `service/__init__.py`.
Seluruh service (`User`, `Auth`, `Group`, `Role`, `Permission`, `Upload`)
mewarisinya. **Tidak ada akses Mongo liar dari router** — prasyarat migrasi
terpenuhi.

### 2.3 Kelemahan arsitektur saat ini

- Service **merangkap dua peran**: business logic + akses data
  (service mewarisi `BaseMongoRepository` dan langsung `find_one`/`update_one`).
- `mongo_query_builder` (~100 baris DSL Mongo) terpasang di `util/helper.py`,
  jadi seluruh logika filter terikat pada idiom Mongo (`$regex`, `$in`,
  `$gte`, `$expr`, `$toDate`).

### 2.4 Beban migrasi (area tersulit)

1. `util/helper.py` → `mongo_query_builder` + `mongo_filter_query_builder`
   + `query_filter_builder_mongo` — jantung seluruh endpoint list/filter.
2. `service/auth.py` (~40KB, 1128 baris) — luas permukaan terbesar, menyentuh
   keamanan (login, lock akun, reset password).

### 2.5 Yang TIDAK berubah (beban ringan)

`Kafka`, `Redis`, `S3` (`util/s3_filesystem.py`), `middleware/rate_limiter.py`,
JWT/auth handler, dan seluruh schema (request/response DTO) — tidak tersentuh
substansinya (hanya `dto/` di-rename → `schemas/`).

### 2.6 Nilai yang menguntungkan

- **PostgreSQL punya JSONB** — banyak field document-oriented (`address`,
  `additional`, `settings`, `tags`, `privileges`) bisa jadi kolom JSONB tanpa
  normalisasi menyakitkan.
- ID strategy saat ini `_id = MD5(string deterministik)` bisa dipertahankan
  sebagai TEXT primary key (data lama selamat) atau pindah ke UUID.

---

## 3. Keputusan Master (terkunci)

Ketiga keputusan sudah dikonfirmasi. Tidak ada lagi yang menggantung:

1. **Status `be-fastapi`** — **DIPUTUSKAN:**
   - `be-fastapi` (Mongo) **di-copy → `be-fastapi-mongo`** sebagai baseline
     yang tetap bisa dipakai.
   - `be-fastapi` yang baru **memakai konsep baru** (PostgreSQL + SQLAlchemy),
     dihidupkan kembali sebagai template aktif (didaftarkan ke `templates.json`).
   - `be-fastapi-mongo` = baseline legacy, tidak perlu didaftarkan sebagai
     template aktif.
   - **REVISI (22 Okt 2026, Fase 9):** `be-fastapi-mongo` **didaftarkan** ke
     `templates.json` + `_TEMPLATE_META` sebagai template legacy. Alasan: brain
     `erp` (Fase 10) bergantung keras pada stack ini, jadi ia harus bisa
     di-scaffold (termasuk fallback remote + scaffold-service).

2. **Terminologi `models/`** — **DIPUTUSKAN: Opsi A.**
   - `models/` di-reserve untuk **SQLAlchemy ORM** (definisi tabel).
   - Response envelope (`base_response.py`, `metadata.py`, `pagination.py`)
     dipindah ke `schemas/`.

3. **Penamaan schema** — **DIPUTUSKAN:** `dto/` **diganti → `schemas/`**.

> Catatan: karena Opsi A dipilih, semua referensi `dto/` dan response
> envelope di `models/` harus dipindah ke `schemas/` — satu folder schema
> yang menampung request DTO, response DTO, dan response envelope.

---

## 4. Arsitektur Target

```
routers (schemas) → services → repositories → models (ORM) → PostgreSQL
```

### 4.1 Aturan layering (harus dipegang ketat)

- `router` = lapisan tipis: validasi request, panggil service, kirim response.
- `service` = business logic murni. **Dilarang import model ORM langsung.**
- `repository` = akses data. Satu-satunya lapisan yang kenal model ORM.
- `models (ORM)` = definisi tabel, dipakai oleh repository.

> Jika service ikut import model ORM, layering bocor dan masalah lama muncul
> kembali dalam bentuk baru.

### 4.2 Pemetaan lapisan

| Lapisan lama | Lapisan baru |
|---|---|
| `BaseMongoRepository` | `BaseSQLRepository` |
| `service/*` (merangkap akses data) | `service/*` (murni) + `repositories/*` |
| `util/mongo.py` (MongoClient singleton) | SQLAlchemy `engine` + `session` |
| `models/` (response envelope) | `models/` (ORM) — response envelope pindah ke `schemas/` |
| `dto/` | `schemas/` (menampung request + response DTO + envelope) |
| `v_{collection}` (Mongo view) | PostgreSQL VIEW / select mapping |

---

## 5. Rencana Eksekusi (Fase per Fase)

### Fase 0 — Baseline & Keputusan
- [x] Konfirmasi 3 keputusan di §3 (sudah terkunci).
- [x] Copy `be-fastapi` → `be-fastapi-mongo` (preserve baseline, 48 file,
      terverifikasi identik via `diff -r`).
- [ ] Daftarkan `be-fastapi` (Postgres) ke `templates.json` sebagai template aktif.
      *Ditunda — deskripsi jujur baru bisa ditulis setelah kode benar-benar Postgres
      (saat ini masih Mongo). Lihat catatan §8.*

### Fase 1 — Fondasi
- [x] Pindahkan `dto/` → `schemas/` (request + response DTO + response envelope dari `models/`). *Selesai — git mendeteksi rename, compile-check lolos.*
- [x] SQLAlchemy engine/session — buat `util/database.py` baru (`engine`, `SessionLocal`, `session_scope`), build lazy supaya tidak crash saat `DATABASE_URL` belum di-set.
- [x] Update `config/base.py`: tambah `DATABASE_URL` (Optional, additive).
- [x] Update `.env.example`: tambah `BE_DATABASE_URL`.
- [x] Update `requirements.txt`: tambah `SQLAlchemy`, `psycopg2-binary`, `alembic` (pymongo **belum** dihapus).
- [~] `BaseSQLRepository` — *dipindah ke Fase 4 (butuh models ORM dari Fase 2).*
- [~] Hapus `util/mongo.py` + `MONGO_*` + `BaseMongoRepository` — *ditunda ke Fase 6 (setelah semua service porting), biar repo tetap runnable selama migrasi (pendekatan additive).*

### Fase 2 — Models (ORM)
- [x] Definisi skema via SQLAlchemy models: `users`, `groups`, `roles`,
      `permissions`, `uploads`, `connections`, `user_status`. *Selesai — 7 model
      di `models/` (`base.py` + per entitas), field dipetakan utuh dari DTO + service.*
- [x] JSONB untuk field document-oriented (`address`, `additional`, `tags`,
      `settings`, `filters`, `personalization`, `privileges`).
- [x] Strategi ID = **UUID v7** (package `uuid6==2025.0.1`, helper `util/uuid.py`).
      Kolom DB memakai **snake_case** — mapping camelCase dilakukan di lapisan
      repository/service, bukan di ORM.
- [x] VIEW `v_{collection}` (Mongo view) → **tidak diperlukan** — fungsi masking
      (sembunyikan `password` hash, dsb.) sudah dipindah ke lapisan
      repository/service (`UserRepository` + service `mask_password`,
      `get_one`/`get_one_by_username`, mapping field manual di `get_all`).
      Tidak ada konsumen DB eksternal yang baca VIEW langsung, jadi PostgreSQL
      VIEW dianggap beban tambahan tanpa konsumen. *Keputusan: coret, bukan
      diimplementasikan.*

### Fase 3 — Alembic (rumah skill Master)
- [x] `alembic init` — struktur dibuat manual (`alembic.ini` + `alembic/env.py`
      + `alembic/script.py.mako`) karena alembic CLI belum terpasang di dev.
- [x] Konfigurasi `env.py` → baca `BE_DATABASE_URL` (fallback `DATABASE_URL`),
      `target_metadata` dari `models`, plus pola aman dari skill: advisory
      lock, `lock_timeout`/`statement_timeout`, `transaction_per_migration=True`.
- [x] Revision pertama → `0001_initial_schema.py` (7 tabel, ditulis manual
      karena autogenerate butuh DB live; default id/created_at/updated_at
      adalah Python-side, jadi tanpa `server_default`).
- [x] Integrasi `alembic upgrade head` ke `.claude/commands/deploy.md` (langkah
      eksplisit sebelum server start) + section migration baru di `README.md`.
- [x] Masukkan skill `fastapi-alembic-migration` (dari `alembic-migration-skills.md`)
      ke `brains/fastapi/skills/fastapi-alembic-migration/` + daftarkan di
      `orchestra.md` (Directory Index, Mandatory Preloads, Trigger Conditions).

### Fase 4 — Repositories
- [x] Buat `BaseSQLRepository` (menerima session, helper commit/rollback) — dipindah dari Fase 1.
- [x] `repositories/*` per entitas (role, group, user, permission, upload,
      connection; **auth tidak punya entitas sendiri** — memakai `users`,
      jadi `Auth` service nanti cukup memakai `UserRepository`).
- [x] Porting idiom: `find_one` → `SELECT`, `update_one(upsert=True)` →
      `INSERT..ON CONFLICT`, `delete_one` → `DELETE`.

### Fase 5 — Query Builder (beban terbesar)
- [x] Tulis ulang `mongo_query_builder` → SQLAlchemy query builder
      (`util/sql_query_builder.py` + helper `util/case.py` untuk
      `camel_to_snake`/`snake_to_camel`/`to_uuid` yang dipindah dari
      `repositories/base.py` supaya tidak ada siklus import).
- [x] Pemetaan operator: `$regex .*x.*` → `ILIKE '%x%'`, `$regex \bword\b` →
      `~* '\mword\M'` (Postgres word boundary), `$in` → `IN`, `$in` (JSONB
      array) → `?|` dengan cast `text[]`, `$ne` → `!=` (prefix `!`), `$gte`/
      `$lte` → `>=`/`<=`, `$exists` → `IS NOT NULL`, `$all` (JSONB) → `@>`,
      `$expr/$toDate` → resolve by column type (DateTime/BigInteger epoch).
- [x] Catat operator tanpa padanan 1:1 (`$regex \bword\b` → `\m`/`\M`,
      `$expr/$toDate` atas string field, `searchIgnoreSpecial`) sebagai kasus
      khusus di docstring modul.
- [x] Jembatan `BaseSQLRepository.build_filter(dto, **kwargs)` — service tetap
      ORM-agnostic (pass DTO, repo bind `self.model`). *Smoke test 15/15 lulus
      terhadap Postgres live; 1 bug ditemukan & diperbaiki: JSONB `?|` butuh
      cast eksplisit `ARRAY(Text())`, bukan bind param JSONB.*

### Fase 6 — Porting Service (bertahap)
- [x] Mulai dari `Role` / `Group` (paling kecil).
- [x] Lalu `Permission`, `Upload`, `User`.
- [x] `Auth` terakhir (paling besar & sensitif).

### Fase 7 — Brain Split & Registrasi Template
*Dulu "pertimbangan terbuka" di §8 — kini wajib: `be-fastapi` (Postgres) dan
`be-fastapi-mongo` (baseline Mongo) adalah dua codebase dengan pola berbeda,
jadi brain `.ai/brains/fastapi/` (yang kini masih mengajarkan Mongo) tidak
boleh dipakai untuk dua-duanya. Harus dipecah.*

**Kontrak base (wajib diikuti — ini yang direkonstruksi service external):**
- Nama template → `ttype` ditentukan `_infer_meta()` di `ai.py`: strip prefix
  `be-`, sisa nama = `ttype`. Jadi `be-fastapi` → `brains/fastapi/`,
  `be-fastapi-mongo` → `brains/fastapi-mongo/` (fallback prefix sudah menangani,
  tanpa perlu entry baru di `_TEMPLATE_META`).
- Struktur brain: `skills/` **wajib punya `orchestra.md`** (AI baca ini
  dulu). `rules/` **opsional** — mekanisme `ai.py` (`_install_claude_content`
  dan `cmd_install_rules`) men-skip diam-diam kalau folder `rules/` tidak ada,
  bukan error. `brains/fastapi/` dan `brains/fastapi-mongo/` dari awal memang
  tanpa `rules/`, dan itu sah. (Brain `python/` punya `rules/` karena didesain
  begitu, bukan aturan universal.)
- Naming folder skill = `<ttype>-<nama>` (mis. `fastapi-auth`,
  `fastapi-alembic-migration`).
- Registrasi di `templates.json` section `backend`, field: `name`,
  `description`, `path`, `skills`, `rules` (URL ke git `master`).

Langkah:
- [x] Copy `brains/fastapi/` → `brains/fastapi-mongo/` (preserve pengajaran
      Mongo utuh untuk baseline `be-fastapi-mongo`). *KEPUTUSAN TERKUNCI:
      nama folder skill di copy-an di-rename `fastapi-mongo-<nama>`
      (konsisten pola `<ttype>-<nama>`), bukan tetap `fastapi-<nama>`.*
- [x] Tulis ulang `brains/fastapi/skills/` → ajarkan Postgres + SQLAlchemy
      (cocok dengan `be-fastapi` baru). 20 skill yang masih menyebut Mongo
      (`$regex`, `collection.find`, `pymongo`, `MongoClient`, `mongo_query_builder`).
- [x] *(Opsional — bukan kontrak base)* Tambah `rules/` di kedua brain kalau
      ingin sejajar dengan `brains/python/`. Mekanisme `ai.py` tidak mewajibkan;
      tanpa `rules/` scaffolding tetap jalan. *(Tidak diambil — dibiarkan tanpa
      `rules/`, konsisten dengan kondisi awal.)*
- [x] Registrasi `be-fastapi` ke `templates.json` section `backend`
      (deskripsi jujur: **PostgreSQL + SQLAlchemy** — kini kode sudah benar-benar
      Postgres). `be-fastapi-mongo` = baseline legacy, *opsional* didaftarkan
      (lihat §3 item 1 — "tidak perlu didaftarkan sebagai template aktif").
- [x] Update `_TEMPLATE_META` di `ai.py` (optional — fallback prefix sudah
      bekerja, tapi tambah eksplisit demi kejelasan base).
- [x] Update `README.md` tabel "Skills & Rules auto-install" (tambah baris
      `be-fastapi` → `brains/fastapi/`, dan perbaiki deskripsi `be-python`
      yang masih bilang "MongoDB" padahal kini Supabase).
- [x] Hapus `alembic-migration-skills.md` (root) — referensi transisi, sudah
      punya rumah permanen di `brains/fastapi/skills/fastapi-alembic-migration/`.

### Fase 8 — Dokumentasi & Pembersihan Sisa Mongo dari `be-fastapi` (Postgres)

> **Ruang lingkup tegas:** Fase 8 hanya menyentuh `be-fastapi` (template Postgres)
> — membuang sisa dead code Mongo yang tertinggal dari pendekatan additive.
> `be-fastapi-mongo` (baseline Mongo) **tidak disentuh sama sekali** dan tetap
> memakai `pymongo`/`MongoClient`/`BaseMongoRepository`.

- [x] Tulis ulang `AI_GUIDE.md` di `be-fastapi` (hapus referensi Mongo).
- [~] Update `docs/database-schema.md` (Postgres) — **DITUNDA.** Keputusan:
      file schema di root akan dipecah jadi `database-schema-postgres.md` +
      `database-schema-mongo.md` (atau dijadikan index), tapi ini menyentuh
      rantai referensi di `be-rust` + 2 `AI_GUIDE.md` + `review.md`. Ditangani
      terpisah, bukan bagian Fase 8.
- [x] Hapus sisa Mongo di `be-fastapi`: `pymongo` di `requirements.txt` +
      `MONGO_*` config di `config/base.py` + `util/mongo.py` +
      `BaseMongoRepository` + `Services.mongo()` (semua sudah dead code,
      tidak diwarisi service mana pun).
- [x] Kunci konvensi via skill `fastapi-file-naming` (case convention
      camelCase↔snake_case + UUID v7 + JSONB; frontmatter `name:` seluruh
      21 skill disamakan jadi `fastapi-<nama>`).


### Fase 9 — Audit Pasca-Migrasi & Penyelarasan Base (22 Okt 2026)

*Hasil audit menyeluruh `be-fastapi`, `be-fastapi-mongo`, `brains/fastapi`,
`brains/fastapi-mongo`, dan `brains/erp`. Inti migrasi dinyatakan sehat
(compile OK, layering bersih — tak ada `service/`/`router/` yang import
`models`, brain fastapi & fastapi-mongo konsisten `name:` ↔ folder, indeks
orchestra tanpa phantom). Yang dibereskan adalah lapisan di sekelilingnya.*

- [x] **Rules menolak be-fastapi** — `.claude/rules/architecture.md` (tabel
      Tech Stack: Backend/Database/Auth per template) + `.claude/rules/backend/orchestra.md`
      (tambah `fastapi/` & `fastapi-mongo/`; karena brain tanpa `rules/`, entry
      point diarahkan ke `.claude/skills/backend/<ttype>/orchestra.md`).
      Sebelumnya agent yang patuh Enforcement akan **TECH STACK WARNING & stop**.
- [x] **Kebocoran `.env` saat scaffold lokal** — `cmd_copy_template` di `ai.py`
      kini memakai `TEMPLATE_COPY_IGNORE` (`.env`, `.venv`, `__pycache__`,
      `*.pyc`). Sebelumnya `.env` berisi kredensial smoke DB ikut ke `apps/`.
- [x] **`ai.py` tidak jalan di Python 3.10** — `'\u2014'` di dalam ekspresi
      f-string (`cmd_new_sprint`) diganti karakter `—` literal. Bug lama (HEAD
      juga gagal). Kini compile OK di 3.10 & 3.12. Catatan: `rich` tetap harus
      terpasang (`pip install rich questionary`).
- [x] **Sisa Mongo di `be-fastapi`** — `util/helper.py`: hapus
      `mongo_query_builder`, `mongo_filter_query_builder`,
      `query_filter_builder_mongo`, `_KEY_LOCATION`, import `dateparser`/`logger`
      (−276 baris, semua dead code). `README.md` be-fastapi: `BE_MONGO_URI` →
      `BE_DATABASE_URL`, path `.builder/template/...` diperbaiki.
- [x] **Docs** — `.ai/README.md` (docker + prasyarat DB per template, baris
      `be-fastapi-mongo` di 2 tabel) dan `README.md` root (Stack, Layout,
      Workflow langkah 3, tabel port).
- [x] **Registrasi `be-fastapi-mongo`** — `templates.json` (section `backend`,
      `rules: ""`) + `_TEMPLATE_META` di `ai.py` (lihat revisi §3 item 1).
- [x] **Brain `erp`** — duplikat `fastapi-mongo-data` dihapus (3 titik di
      `erp-network-graph`), referensi phantom `reactjs-unit-test` dihapus dari
      `erp-dashboard-migrator`.

### Fase 10 — ERP sebagai Add-on Brain + Purpose Preset di Scaffold Service

*Menjadikan `brains/erp/` (12 skill, ~850 file) **add-on** yang dipasang di
atas kombinasi template, bukan template sendiri. Konsumen utama:
`fs-vibe-scaffold-service` (API + UI + OpenAPI). `ai.py` menyusul.*

#### 10.1 Hasil analisis kompatibilitas stack

| Stack | Status | Alasan |
|---|---|---|
| `web-reactjs` | **wajib** | skill ERP merujuk `reactjs-*`; output shadcn/Vite + ECharts + GridStack |
| `be-fastapi-mongo` | **wajib** | Mongo ERP = source of truth (widget/menu/connection/maps, read-only); RBAC `permission.privileges[]` di Mongo; 8/12 skill merujuk `fastapi-mongo-*` |
| `be-fastapi` (Postgres) | ditunda | butuh Mongo sebagai DB kedua + porting rujukan di 8 skill — hanya jika ada kebutuhan nyata |
| `web-nextjs`, `be-python`, `be-rust`, `mobile-*` | ❌ | nol rujukan |

Pengelompokan skill: **frontend-only** (`erp-design-polish`, `erp-chart-widget`),
**full-stack** (`erp-dashboard-migrator`, `erp-backend-per-widget`,
`erp-network-graph`, `erp-rbac-privileges`, `erp-report-generator`,
`erp-data-manager-plugin`), **dual-mode** (`erp-signin-auth`,
`erp-administrator`), **Fusion-native/referensi** (`erp-data-manager`,
`erp-fusion-layout`).

#### 10.2 Keputusan (terkunci, 22 Okt 2026)

1. **Add-on hanya untuk mode `default`.** `argus-builder` memasang skill per
   stack (`{project}/{out}/skills/`) sehingga 15 rujukan relatif
   `../fastapi-mongo-*` / `../reactjs-*` di skill ERP patah. Request add-on +
   `mode: "argus-builder"` → **400** dengan pesan eksplisit (bukan diabaikan).
   Di mode `default` skill di-install flat ke `.claude/skills/` → rujukan
   relatif valid tanpa rewrite.
2. **Prasyarat tidak terpenuhi → tolak, bukan install parsial.** Hanya
   `web-reactjs` tanpa `be-fastapi-mongo` → **400**
   (`addon erp butuh web-reactjs + be-fastapi-mongo`).
3. **Opsi A — field opsional `addons: string[]`** di level project (bukan
   per stack, karena ERP lintas web + backend) pada `POST /scaffold` dan
   `POST /scaffold/check`. **Aditif murni:** request lama tetap valid 100%,
   tanpa `addons` perilaku identik dengan sekarang. Ditolak: opsi B
   (auto-install ERP saat kombinasi stack cocok) — menyuntik 12 skill ERP ke
   project yang tidak memintanya.
4. **"Purpose" = preset murni di UI**, bukan konsep API. Purpose hanya
   mengisi parameter API yang sudah ada (+ `addons` bila perlu); user tetap
   bisa mengubah form sebelum submit. Purpose awal:

   | Purpose | stacks | theme | addons |
   |---|---|---|---|
   | Fusion ERP | `web-reactjs` + `be-fastapi-mongo` | `fusion` | `["erp"]` |
   | Fullstack Vite + PostgreSQL | `web-reactjs` + `be-fastapi` | pilih | — |
   | Custom | manual (seperti sekarang) | pilih | — |

5. **Format `templates.json` TIDAK diubah.** `ai.py` (`_resolve_template_entry`
   + 6 pemanggil) menelusuri format grup → array; format keyed-by-name yang
   diharapkan scaffold-service akan mematahkan `ai.py`. **Service yang
   menyesuaikan.**
6. **Manifest add-on terpisah: `.ai/brains/<addon>/addon.json`** — tidak
   ditumpuk ke `templates.json` (yang sudah dibaca berbeda oleh dua konsumen).

#### 10.3 Langkah — `fs-vibe-base`

- [x] Buat `.ai/brains/erp/addon.json`:
      ```json
      {
        "name": "erp",
        "label": "Fusion ERP",
        "description": "Migrasi dashboard Fusion ke web-reactjs + be-fastapi-mongo",
        "modes": ["default"],
        "requires": { "web": ["web-reactjs"], "backend": ["be-fastapi-mongo"] }
      }
      ```
- [x] Buat `.ai/brains/erp/skills/orchestra.md` (wajib per kontrak base) —
      Directory Index 12 skill + 4 kelompok di 10.1 + urutan load
      (`erp-dashboard-migrator/CONTRACTS.md` dulu).
- [x] Perbaiki `AGENTS.md:30` — tautan `.claude/skills/erp-dashboard-migrator/SKILL.md`
      valid hanya setelah add-on terpasang; tandai sebagai "(add-on erp)".
- [x] *(Temuan saat verifikasi)* 2 rujukan relatif patah di
      `erp-backend-per-widget/references/shared-core.md` (`../fastapi-mongo-*` dari
      dalam `references/` → harus `../../`, konvensi yang sudah dipakai
      `ops-runbook.md`). Setelah fix: 15/15 rujukan `SKILL.md` ter-resolve di layout
      flat. Sisa 33 path `../` lain di skill ERP diaudit — semuanya import path di
      contoh kode TSX, URL aplikasi, atau placeholder (`.../scripts/`), bukan navigasi.
- **Catatan:** scaffold-service meng-exclude `orchestra.md` saat install flat (konsisten
  dengan brain template), jadi di output service skill ERP ditemukan lewat frontmatter
  `SKILL.md` masing-masing. `orchestra.md` ERP melayani `ai.py` + indeks sumber.

#### 10.4 Langkah — `fs-vibe-scaffold-service`

- [x] **Registry template baca format grup** (`core/registry.ts`
      `readManifest`): platform = key grup, name = `entry.name`, type = nama
      minus prefix (`be-`/`web-`/`fe-`/`mobile-`/`agent-`, aturan sama dengan
      `_infer_meta()` di `ai.py`). Efek: `be-fastapi-mongo` (dan template baru
      berikutnya) dikenali tanpa edit `TEMPLATE_META` statis. *Saat ini
      `be-fastapi-mongo` jatuh sebagai **orphan** → ditolak.*
- [x] **Registry add-on** — readdir `.ai/brains/*/addon.json`, validasi skema,
      status `ready` / `brains-missing`; refresh bersamaan dengan registry
      template (startup, webhook, admin refresh).
- [x] **`POST /scaffold` & `/scaffold/check`** — field opsional `addons`;
      validasi: nama dikenal, `mode === "default"`, `requires` terpenuhi oleh
      `stacks`. Install: `brains/<addon>/skills/*` → `.claude/skills/` flat,
      `orchestra.md` di-exclude (konsisten dengan brain template).
- [x] **`GET /templates`** — field baru `addons: [{ name, label, description,
      requires, modes, status }]` (field lama tidak berubah).
- [x] **`openapi.ts`** — `addons` di request schema dengan `enum` dinamis dari
      registry add-on; contoh request "Fusion ERP"; dokumentasi error 400
      (mode & prasyarat).
- [x] **`ui.html`** — selector **Purpose** di atas form (Fusion ERP /
      Fullstack Vite + PostgreSQL / Custom) yang mengisi stacks/theme/addons;
      pratinjau tree `/scaffold/check` menampilkan skill `erp-*`.
- [x] Update `README.md` + `CHANGELOG.md` service (CHANGELOG 1.4.0).
- [x] *(Temuan, ikut diperbaiki)* `meta` di `GET /templates` + contoh OpenAPI selalu `{}`
      (`Object.entries()` pada `Map`); `GET /templates` kini benar-benar refresh cache
      registry sesuai komentarnya. Endpoint UI (`/ui/scaffold`, `/ui/scaffold/check`)
      punya parser sendiri → ikut mendukung `addons`.

**Hasil verifikasi (22 Okt 2026, bootstrap = salinan fs-vibe-base):** `tsc --noEmit`
lulus; registry 9 template (semua `source: manifest`, `be-fastapi-mongo` dikenali) +
1 add-on; matriks validasi 31/31 di 3 endpoint; ZIP ERP = 12 `erp-*` + 20
`fastapi-mongo-*` + 29 `reactjs-*` flat, 847 file add-on cocok persis antara
`/scaffold/check` dan ZIP; **regresi 7/7 identik byte-per-byte** vs HEAD untuk request
tanpa `addons`; uji UI headless 28/28 (preset, auto-lepas add-on, argus disabled,
payload tanpa `addons` untuk preset non-ERP, lebar 390px tanpa overflow, nol JS error).

#### 10.5 Langkah — `ai.py` (menyusul, paritas)

- [ ] `python .ai init --addon=erp` dengan cek prasyarat yang sama.
      Catatan: `ai.py` meng-install skill ke `.claude/skills/<platform>/<ttype>/`
      (bukan flat) → rujukan relatif ERP perlu strategi sendiri (install
      flat khusus add-on, atau rewrite path) — diputuskan saat fase ini dikerjakan.

#### 10.6 Definisi selesai Fase 10

- [x] `POST /scaffold` dengan `addons: ["erp"]` + stack prasyarat menghasilkan
      ZIP berisi `.claude/skills/erp-*` + `fastapi-mongo-*` + `reactjs-*` flat,
      dan semua rujukan relatif `../<skill>/SKILL.md` di skill ERP ter-resolve.
- [x] Request tanpa `addons` menghasilkan output identik dengan sebelum Fase 10.
- [x] 400 yang jelas untuk: add-on tak dikenal, mode `argus-builder`,
      prasyarat stack tidak lengkap.
- [x] `be-fastapi-mongo` dikenali service (bukan orphan) tanpa edit `TEMPLATE_META`.
- [x] UI Purpose "Fusion ERP" mengisi form dengan benar; OpenAPI memuat `addons`.

---

## 6. Risiko & Mitigasi

| Risiko | Mitigasi |
|---|---|
| Regresi di query builder | Porting operator satu per satu + test per operator |
| Regresi di `auth.py` | Porting terakhir, review ketat, uji alur login/lock/reset |
| Layering bocor (service import ORM) | Aturan tegas + kunci lewat skill file-naming |
| Operator tanpa padanan 1:1 | Dokumentasikan sebagai kasus khusus, jangan dipaksakan |
| Data lama hilang | Backfill `_id` MD5 lama → kolom `legacy_id` saat migrasi data (keputusan UUID v7) |
| (Fase 10) Add-on mengubah perilaku request lama | `addons` opsional & aditif; uji regresi: output tanpa `addons` harus identik |
| (Fase 10) Rujukan relatif skill ERP patah | Add-on dibatasi mode `default` (install flat); `/scaffold/check` diverifikasi resolve semua `../<skill>/SKILL.md` |
| (Fase 10) Format `templates.json` divergen antar konsumen | Format tidak diubah; service membaca format grup (adapter), bukan sebaliknya |

---

## 7. Definisi Selesai

- [x] `be-fastapi-mongo` tersimpan utuh sebagai baseline (Mongo, tetap jalan).
- [x] `be-fastapi` berjalan di atas PostgreSQL + SQLAlchemy (semua service porting).
- [x] `be-fastapi` **tanpa `pymongo`** (Fase 8: hapus dependency + `util/mongo.py` + `BaseMongoRepository`). *Khusus `be-fastapi`; `be-fastapi-mongo` tetap pakai pymongo.*
- [x] `be-fastapi` terdaftar aktif di `templates.json` (Fase 7).
- [x] `schemas/` menampung request DTO + response DTO + response envelope; `models/` murni ORM.
- [x] Semua endpoint berfungsi dengan filter yang setara (smoke test per fase lulus).
- [x] `alembic upgrade head` berjalan di deploy.
- [x] Skill `fastapi-alembic-migration` aktif di brains `fastapi/`.
- [x] Brain terpecah: `brains/fastapi/` (Postgres) + `brains/fastapi-mongo/` (Mongo baseline).
- [x] `AI_GUIDE.md` + docs `be-fastapi` bebas referensi Mongo (Fase 8). *Brains sudah bebas di Fase 7. `docs/database-schema.md` di root ditunda — dipecah terpisah (bukan bagian Fase 8).*

---

## 8. Catatan Tambahan

- Estimasi usaha: ~60–70% ada di query builder + `auth.py`, sisanya mekanis.
- Bukan pekerjaan setengah hari — tapi karena layer boundary sudah rapi,
  tidak ada jebakan arsitektur yang menghalangi.
- File sumber skill `alembic-migration-skills.md` (root) sudah **dihapus** —
  punya rumah permanen di `brains/fastapi/skills/fastapi-alembic-migration/`.
- **Registrasi `templates.json` tuntas** (Fase 7): `be-fastapi` terdaftar aktif
  dengan deskripsi jujur "PostgreSQL + SQLAlchemy" (kode kini benar-benar
  Postgres).
- **Jumlah skill brains dikoreksi: 20 skill + `orchestra.md`** (bukan 11).
  Fase 7 wajib menyentuh semua yang berasumsi Mongo, termasuk yang tersembunyi
  di `fastapi-crud-collection`, `fastapi-build-filter-elasticsearch`, dsb.
- **KEPUTUSAN (dulu "pertimbangan terbuka") — preserve brains Mongo:** kini
  wajib, diformalkan sebagai **Fase 7 — Brain Split & Registrasi Template**.
  Urutan: copy `brains/fastapi/` → `brains/fastapi-mongo/` **dulu** (preserve
  pengajaran Mongo utuh), baru tulis ulang `brains/fastapi/` ke Postgres.
  Alasan: satu brain tidak boleh dipakai dua codebase berpola berbeda.
  **Nama folder skill di copy-an = `fastapi-mongo-<nama>`** (konsisten pola
  `<ttype>-<nama>`), bukan tetap `fastapi-<nama>` — sudah terkunci.
- **Kontrak base (analisis keterkaitan, wajib diikuti service external):**
  sambungan template↔brain ditentukan `_infer_meta(template_name)` di `ai.py`
  — strip prefix `be-`, sisa nama = `ttype` (fallback), jadi nama folder brain
  = nama template minus `be-`. Satu template = kesatuan 3 titik: **kode**
  (`.ai/boilerplates/<name>/`) + **otak** (`.ai/brains/<ttype>/`) + **registri**
  (`.ai/templates.json`). Target scaffold: `.claude/skills/<platform>/<ttype>/`
  dan `.claude/rules/<platform>/<ttype>/` — dua tipe terpisah, tidak bentrok.
  Struktur brain: `skills/` wajib `orchestra.md`; `rules/` **opsional** (lihat
  Fase 7 — mekanisme `ai.py` men-skip kalau `rules/` tidak ada). Naming skill
  folder = `<ttype>-<nama>`.
  **Template backend saat ini:** `be-python` (Supabase — `supabase==2.10.0`,
  bukan Mongo; README.md keliru bilang "MongoDB") + `be-rust` (Axum+Tokio).
  `be-fastapi` (Postgres+SQLAlchemy murni, tanpa Supabase) = **template
  backend ketiga**.
- **Inkonsistensi `orchestra.md` (sudah diperbaiki):** indeks menyebut 2 skill
  yang foldernya tidak ada (`fastapi-build-filter-mongodb`,
  `fastapi-build-filter-sql`) dan melewatkan 1 skill yang foldernya ada
  (`fastapi-topic`, 558 baris). Sudah dibenahi: 2 phantom dihapus dari
  Directory Index + Mandatory Preloads + Trigger Conditions; `fastapi-topic`
  didaftarkan. Referensi phantom di `fastapi-crud-collection` dan
  `fastapi-data-management` juga sudah dibersihkan.
- **Referensi phantom tersisa di `brains/erp/`** (di luar brains/fastapi, belum
  disentuh): `erp-network-graph` (SKILL.md, README.md, references/03-backend/
  _INDEX.md, crud-endpoints.md) masih menunjuk `fastapi-build-filter-mongodb`.
- **Pendekatan migrasi = additive:** fondasi SQLAlchemy ditambah berdampingan
  dengan Mongo, bukan menggantinya langsung. `util/mongo.py`, `MONGO_*`, dan
  `BaseMongoRepository` tetap hidup sampai Fase 6 (setelah semua service
  porting), sehingga repo tetap runnable di setiap tahap. Penghapusan Mongo
  dilakukan sekaligus di akhir Fase 6.
- **`BaseSQLRepository` dipindah dari Fase 1 → Fase 4**: class ini butuh models
  ORM (Fase 2) untuk method query-nya, jadi membuatnya di Fase 1 hanya akan
  menghasilkan kerangka kosong. Fase 1 cukup engine + session + config.
  Perlu keputusan apakah ikut dibersihkan atau dibiarkan (brain terpisah).
- **Keputusan Fase 2 (terkunci):** primary key = **UUID v7** via package
  `uuid6==2025.0.1` (stdlib `uuid.uuid7()` baru ada di Python 3.14; sistem ini
  3.10). v7 time-ordered → ramah index B-tree, tetap random → tidak bocor
  MAC/IP seperti v1. Kolom DB memakai **snake_case** (konvensi Postgres);
  API response tetap camelCase via mapping di repository/service. Data lama
  `_id` MD5 di-backfill ke kolom `legacy_id` saat migrasi data.
- **Bug laten ditemukan (akan dibereskan di Fase 6):** `service/user.py`
  memakai `self.collection_user_status` + `self.collection_user_status_view`
  tapi keduanya tidak pernah diinisialisasi di `__init__`, dan config tidak
  punya `MONGO_COLLECTION_USER_STATUS`. Model `UserStatus` sudah disiapkan di
  Fase 2; porting-nya harus menambahkan config + inisialisasi yang hilang.
- **Desain Fase 4 (repository layer):** `BaseSQLRepository` menyediakan method
  generik `get_by_id`, `find_one`, `find`, `count`, `create`, `upsert`,
  `delete` — cukup untuk menutupi seluruh idiom Mongo yang benar-benar dipakai
  service (hasil audit: hanya `find_one`/`find`/`count_documents`/
  `update_one(upsert)`/`delete_one`; tidak ada `aggregate`/`bulk_write`/
  `insert_many`). Mapping camelCase↔snake_case dipusatkan di repository lewat
  `camel_to_snake`/`snake_to_camel` (regex, terverifikasi konsisten dengan
  seluruh kolom model Fase 2). `id` PK (UUID) di-coerce string→UUID otomatis.
  Timestamp (`created_at`/`updated_at`) dikelola repository, bukan service —
  service cukup kirim data bisnis. `upsert` memakai `pg_insert ... ON CONFLICT`
  (Postgres-native), `created_at` hanya ditulis saat insert, `updated_at`
  selalu refresh. Parameter `where` di `find`/`count` adalah hook untuk
  SQLAlchemy expression dari query-builder Fase 5 (operator kompleks).
- **Smoke test Fase 2–4 (lulus, 21 Okt 2026):** fondasi SQLAlchemy divalidasi
  terhadap Postgres live (`playground-postgres` di `localhost:19002`,
  database `be_fastapi_smoke`). Terverifikasi: UUID v7 valid + time-ordered,
  mapping camelCase↔snake_case, JSONB roundtrip, CRUD generik `BaseSQLRepository`
  (create/get_by_id/find_one/find/count/upsert ON CONFLICT/delete), dan
  `alembic upgrade head` menghasilkan 7 tabel. **2 bug ditemukan & diperbaiki:**
  (1) `alembic/env.py` tidak meng-inject URL yang sudah di-resolve ke
  `engine_from_config` (online mode membaca `sqlalchemy.url` kosong dari
  alembic.ini) → ditambah `set_main_option("sqlalchemy.url", _database_url())`;
  (2) `util/database.py` mengakses `settings.DATABASE_URL` langsung sehingga
  import polos saat `settings` masih `None` melempar AttributeError → di-route
  via `getattr`. **Infra smoke test (dipakai ulang Fase 5/6):** virtualenv
  `.venv/` di root repo (Python 3.11.14, `sqlalchemy 2.0.36` + `uuid6` +
  `psycopg2-binary` + `alembic` + `python-dotenv` + `pydantic` + `loguru`);
  `.env` di `be-fastapi/` (gitignored) berisi `BE_DATABASE_URL` → smoke DB.
  Dependency runtime config (`python-dotenv`, `pydantic`, `loguru`) sudah ada
  di `requirements.txt`, jadi hanya smoke venv yang perlu install manual.


- **Desain Fase 5 (query builder):** `util/sql_query_builder.py` berisi
  `build_query(model, dto, ...)` (padanan `mongo_query_builder`) dan
  `build_filter_conditions(model, filters, ...)` (padanan
  `mongo_filter_query_builder`). Output = list SQLAlchemy expression yang
  di-AND-kan, dipakai lewat `BaseSQLRepository.build_filter(dto, **kwargs)` —
  service tetap ORM-agnostic. `query_filter_builder_mongo` (agregasi) **tidak
  diport** karena tak ada satu pun service yang memakainya. `date_fields` dan
  `multi_field` dipertahankan sebagai parameter demi kompatibilitas API, tapi
  hasil audit: keduanya tidak pernah dipakai service (default `multi_field`
  menunjuk `account_id` yang tidak ada di DTO mana pun). Helper case/UUID
  (`camel_to_snake`/`snake_to_camel`/`to_uuid`) dipindah dari
  `repositories/base.py` ke `util/case.py` supaya query builder bisa import
  tanpa siklus (`repositories` → `util.query_builder` → `repositories`).
- **Bug JSONB `?|` (ditemukan & diperbaiki di smoke Fase 5):** `$in` pada kolom
  JSONB array (mis. `tags`) awalnya dipetakan ke `col.op("?|")(list)` yang
  menghasilkan `jsonb ?| jsonb` (error: operator tidak ada) karena bind param
  mewarisi tipe JSONB dari kolom. Perbaikan: cast eksplisit sisi kanan ke
  `ARRAY(Text())` — `col.op("?|")(cast(literal(value), ARRAY(Text())))`.
  Sedangkan `$all` (JSONB) memakai `col.contains(value)` → `@>` yang sudah
  benar tanpa cast tambahan (bind param JSONB sesuai).
- **Bug laten tambahan (ditemukan saat pemetaan Fase 5, dibereskan di Fase 6):**
  `service/upload.py` mengimport `date_converter` dari `util.helper`, tapi fungsi
  itu **tidak ada** di `helper.py` (ImportError saat runtime). Porting upload
  (Fase 6) harus menyediakan `date_converter` (untuk `json.dumps(default=...)`
  di Kafka producer) atau menghapus import yang salah.
- **Smoke test Fase 5 (lulus 15/15, 21 Okt 2026):** query builder divalidasi
  terhadap Postgres live. Terverifikasi: `text_type` ILIKE, equality, `$in`
  (scalar + JSONB `?|`), `$ne` prefix `!`, `search_by` word-boundary `~*`
  (operator and + tanpa operator), `build_filter_conditions` untuk `is` /
  `is one of` / `is not` ($nor) / `is exist` / `is not exist` / `is contains` /
  `all` ($@>), dan filter `id` → PK UUID.
- Fase 6 part 3 (be-fastapi migrasi): service/user.py sudah diport ke PostgreSQL + SQLAlchemy, commit 9785a18. UserRepository/UserStatusRepository lewat session_scope. Bug laten user_status (collection tak pernah diinisialisasi) dibereskan via tabel user_status. Uniqueness check di add_or_update_process hanya jalan kalau email dikirim (email=None masuk cabang restore) — ini perilaku asli, dipertahankan setia. Smoke 33/33 lulus. Sisa Fase 6: service/auth.py (1128 baris, terbesar; auth.py masih pakai account["_id"] Mongo yang nanti harus jadi account["id"] UUID).

- Fase 6 part 4 (be-fastapi migrasi): service/auth.py diport ke PostgreSQL — `account["_id"]` Mongo → `account["id"]` UUID, akses data via `UserRepository`, `self.collection_user` dihapus. Temuan penting: `Auth()` dan `TwoFactorService()` adalah **singleton module-level** di `router/auth.py` (bukan per-request), sehingga `self.user_repo` yang persistent menyimpan satu session SQLAlchemy untuk seluruh umur proses — mutasi tanpa commit = idle in transaction selamanya. Solusi: 6 titik mutasi (`get_user_properties`, `_update_login_status`, `verify_email`, `change_password_by_otp`, `refresh`, `verify_two_factor`) dibungkus `with self.user_repo.transaction():` (commit on success, rollback on error, always close). Smoke auth 11/11 lulus (sebelumnya 2 FAIL: `lastLogin`/`login` tidak persist karena tidak commit). Warning harmless `get_by_id(None)` → SAWarning "fully NULL primary key identity" adalah noise, bukan bug. Bug pre-existing `self.domain` sengaja tidak disentuh (di luar scope migrasi). **Fase 6 TUNTAS** — semua service (Role/Group/Permission/Upload/User/Auth) sudah di atas PostgreSQL + SQLAlchemy.
