# Moela · Coffee Passport

[![CI](https://github.com/HaidarMustt/moela/actions/workflows/ci.yml/badge.svg)](https://github.com/HaidarMustt/moela/actions/workflows/ci.yml)

Sistem pencatatan rantai produksi kopi dari kebun petani mitra sampai kemasan, dengan **Coffee Passport**: halaman publik yang dibuka konsumen lewat QR di kemasan untuk melihat asal, proses, dan perjalanan kopinya.

*An internal traceability tool for a specialty coffee roaster, plus a public, bilingual (ID/EN) "Coffee Passport" page that consumers open by scanning the QR code on the bag.*

<!--
  Tambahkan tangkapan layar di docs/screenshots/ lalu hapus tanda komentar ini:
  | Beranda publik | Coffee Passport | Dashboard Admin | Form Staf |
  | --- | --- | --- | --- |
  | ![](docs/screenshots/beranda.png) | ![](docs/screenshots/passport.png) | ![](docs/screenshots/admin.png) | ![](docs/screenshots/staf.png) |
-->

## Masalah yang diselesaikan

Roastery kecil biasanya mencatat setoran ceri, pascapanen, roasting, dan pengemasan di buku atau chat. Akibatnya sulit menjawab dua pertanyaan sederhana: *kopi di kantong ini berasal dari kebun mana?* dan *berapa sebenarnya biaya per kantongnya?*

Moela menjawab keduanya dari satu rantai data:

- **Staf** mencatat tahap kerjanya. Setiap tahap menghasilkan **lot** dengan kode sendiri dan terhubung ke lot sebelumnya.
- **Admin** memverifikasi tiap lot, mengisi harga beli dan biaya proses, lalu melihat HPP dan margin per kemasan.
- **Konsumen** membuka Passport tanpa akun. Isinya asal kebun, metode proses, catatan rasa, dan perjalanan lot, **tanpa angka biaya dan tanpa data pribadi petani**.

## Alur lot

```mermaid
flowchart LR
    A[Setoran petani<br/>PAN-2026-001] -->|Pascapanen| B[Green bean<br/>GRN-2026-001]
    B -->|Roasting| C[Roasted<br/>RST-2026-001]
    C -->|Pengemasan| D[Kemasan<br/>PKG-2026-001]
    D -->|Admin menerbitkan| E[(Passport + QR)]
    A -. DRAFT lalu diverifikasi Admin .- B
```

Setiap lot lahir sebagai **DRAFT** dan baru bisa dipakai tahap berikutnya setelah **diverifikasi Admin**. Stok tiap lot dihitung dari berat lot dikurangi proses aktif yang memakainya.

## Peran

| Peran | Bisa | Tidak bisa |
| --- | --- | --- |
| **Konsumen** (tanpa akun) | Buka Passport, ganti bahasa ID/EN, cari kode lot, laporkan data yang salah | Melihat biaya atau data pribadi |
| **Staf** (4 divisi) | Mencatat tahap divisinya, melihat semua lot, membatalkan draft miliknya, melaporkan penanda | Melihat harga dan biaya, memverifikasi |
| **Admin** | Verifikasi, HPP dan margin, kelola kebun, produk, pengguna, terbitkan Passport, putuskan laporan | Mengubah lot yang sudah terverifikasi |

## Coba sendiri

Di laptop:

```bash
git clone https://github.com/HaidarMustt/moela.git
cd moela
python -m venv .venv
.venv\Scripts\activate            # macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
copy .env.example .env            # macOS/Linux: cp .env.example .env
flask db upgrade
python seed.py                    # data contoh, kata sandi semua akun: moela123
flask run
```

Buka <http://127.0.0.1:5000>. Passport contoh ada di `/p/pkg-2026-001`. Untuk menampilkan akun contoh di halaman login, isi `DEMO_MODE=1` di `.env`.

Akun hasil `seed.py`: `admin`, `kebun`, `pasca`, `roast`, `kemas`.

```bash
pytest -q          # tes
ruff check .       # lint
```

## Keputusan teknis

**Aturan bisnis hanya ada di `app/services.py`.** Route cuma memanggil fungsi di sana dan menampilkan `ServiceError`. Jadi aturan seperti "input tidak boleh melebihi stok" atau "cuma Admin yang memverifikasi" berlaku sama di halaman mana pun, dan bisa dites tanpa membuka browser.

**Snapshot Passport tidak boleh berisi biaya.** Saat terbit, isi Passport disalin sebagai JSON ke tabel `passport_versions`. Sebelum disimpan, seluruh isinya ditelusuri dan terbitnya ditolak kalau ada kunci seperti harga, biaya, HPP, atau nama petani. Dua akibatnya: biaya tidak mungkin bocor lewat halaman publik, dan Passport yang sudah terbit tidak berubah diam-diam kalau data lot diubah. Perubahan lewat **versi baru** dengan catatan, dan versi lama diarsipkan.

**Data tidak pernah dihapus.** Lot dibatalkan dengan alasan, akun dinonaktifkan, versi Passport diarsipkan. Riwayat selalu bisa ditelusuri, dan lot yang sudah dipakai proses lain tidak bisa dibatalkan.

**Uang dan berat memakai `Decimal`.** Pembulatan hanya terjadi saat ditampilkan (`Rp11.000`, `297,6 kg`). Input diterima dalam gaya Indonesia (`297,6`, `12.000`), dan aturan bacanya sama persis di server (`app/angka.py`) dan di JavaScript (`app/static/js/moela.js`).

**Laporan konsumen tidak langsung mengubah Passport.** Laporan masuk berstatus *Dilaporkan*. Bagian Passport baru disembunyikan kalau Admin memilih *Buka*. Tanpa aturan ini, siapa pun bisa mengosongkan Passport dengan mengirim laporan. Form publik tidak menyimpan nama, email, atau IP, dan dilindungi field jebakan bot serta batas 5 laporan per jam.

**Keamanan dasar:** CSRF aktif di semua form, pesan login salah dibuat sama untuk username dan sandi, tujuan `next` dibatasi ke dalam situs sendiri, percobaan login gagal dibatasi per IP, cookie `HttpOnly` dan `SameSite=Lax`, dan `ProductionConfig` menolak start tanpa `SECRET_KEY` yang kuat.

**Daftar lot tetap ringan walau datanya banyak.** Daftar lot Admin dan Staf dibagi 25 per halaman dan bisa dicari pakai potongan kode lot (`pan-2026-01` ketemu `PAN-2026-010` sampai `019`). Stok semua lot di satu halaman dihitung dalam **satu query** (`available_kg_many`), bukan satu query per baris. Versi paket di `requirements.txt` dikunci supaya yang terpasang di server sama dengan yang dites di CI.

**Waktu memakai WIB.** Tanggal "hari ini" dihitung dari WIB, bukan dari zona waktu server, supaya validasi tanggal tidak bergeser di server luar negeri.

## Model data

```mermaid
erDiagram
    USERS ||--o{ LOTS : "mencatat / memverifikasi"
    FARMS ||--o{ CHERRY_RECEIPTS : "menyetor"
    LOTS ||--o{ CHERRY_RECEIPTS : "berisi"
    PRODUCTS ||--o{ LOTS : "dikemas jadi"
    LOTS ||--o{ PROCESSES : "sumber"
    PROCESSES ||--|| LOTS : "menghasilkan"
    LOTS ||--o| PASSPORTS : "diterbitkan"
    PASSPORTS ||--|{ PASSPORT_VERSIONS : "punya"
    PASSPORTS ||--o{ PASSPORT_FLAGS : "dilaporkan"
    USERS ||--o{ PASSPORT_VERSIONS : "menerbitkan"
    USERS |o--o{ PASSPORT_FLAGS : "melaporkan (Staf)"

    USERS { int id PK string username enum role enum division bool is_active }
    FARMS { int id PK string name string region int altitude_min int altitude_max }
    PRODUCTS { int id PK string name int weight_g json flavor_notes }
    LOTS { int id PK string code UK enum lot_type enum status decimal quantity_kg }
    CHERRY_RECEIPTS { int id PK int lot_id FK int farm_id FK decimal quantity_kg }
    PROCESSES { int id PK enum process_type int source_lot_id FK int output_lot_id FK decimal input_kg decimal output_kg }
    PASSPORTS { int id PK int lot_id FK string slug UK }
    PASSPORT_VERSIONS { int id PK int version_no enum status json snapshot_json }
    PASSPORT_FLAGS { int id PK enum section enum status enum source }
```

Kolom rahasia (hanya terlihat Admin): `price_per_kg_idr` di setoran, `process_cost_idr` di proses, dan `price_idr` di produk.

## Struktur

```
app/
  services.py      aturan bisnis (satu-satunya tempat)
  models.py        9 tabel, enum status
  angka.py         baca dan tampil angka gaya Indonesia
  flavor.py        catatan rasa jadi warna foil (lexicon WCR)
  demo.py, cli.py  data demo dan `flask reset-demo`
  admin/ staf/ public/ auth/    blueprint per peran
  templates/ static/
migrations/        Alembic
tests/             pytest (aturan bisnis, hak akses, Passport, laporan, tampilan)
```

## Deploy

Panduan lengkap untuk PythonAnywhere (termasuk reset data demo terjadwal): [docs/deploy-pythonanywhere.md](docs/deploy-pythonanywhere.md).

## Catatan

Moela adalah proyek portofolio. Data contoh (petani, kebun, harga) fiktif.
