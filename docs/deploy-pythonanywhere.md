# Deploy demo ke PythonAnywhere

Panduan ini untuk **situs demo** dengan SQLite dan data contoh yang direset otomatis tiap hari. Untuk data asli, jangan aktifkan `DEMO_MODE`.

Ganti `USERNAME` dengan nama akun PythonAnywhere-mu.

## 1. Ambil kode

Buka **Consoles → Bash**:

```bash
git clone https://github.com/HaidarMustt/moela.git
cd moela
mkvirtualenv moela --python=python3.13      # pilih versi Python terbaru yang tersedia
pip install -r requirements.txt
```

## 2. Isi `.env`

Buat file `~/moela/.env` (file ini tidak masuk git):

```bash
python -c "import secrets; print(secrets.token_hex(32))"   # salin hasilnya untuk SECRET_KEY
nano .env
```

Isinya:

```
SECRET_KEY=hasil-token-di-atas
MOELA_ENV=production
DEMO_MODE=1
JUMLAH_PROXY=1
```

`MOELA_ENV=production` membuat aplikasi menolak start tanpa `SECRET_KEY` yang kuat dan memaksa cookie lewat HTTPS.

## 3. Siapkan database

```bash
cd ~/moela
flask --app app db upgrade
flask --app app reset-demo
```

`reset-demo` hanya mau jalan kalau `DEMO_MODE=1`, dan menghapus semua data lalu mengisi data contoh.

## 4. Buat web app

Tab **Web → Add a new web app → Manual configuration**, pilih versi Python yang sama dengan langkah 1. Lalu isi:

- **Virtualenv:** `/home/USERNAME/.virtualenvs/moela`
- **Static files:** URL `/static/` → Directory `/home/USERNAME/moela/app/static`
- **Force HTTPS:** aktifkan
- **WSGI configuration file:** ganti seluruh isinya dengan

```python
import sys

path = "/home/USERNAME/moela"
if path not in sys.path:
    sys.path.insert(0, path)

from app import create_app  # noqa: E402

application = create_app()
```

Tekan **Reload**, lalu buka `https://USERNAME.pythonanywhere.com/`.

## 5. Reset data tiap hari

Tab **Tasks → Scheduled**, tambah tugas harian dengan perintah:

```
cd /home/USERNAME/moela && /home/USERNAME/.virtualenvs/moela/bin/flask --app app reset-demo
```

## 6. Cek

- `/` menampilkan tiga Passport contoh.
- `/masuk` menampilkan kotak "Akun demo".
- `/p/pkg-2026-001/qr.png` menghasilkan gambar QR.
- Salah kata sandi 6 kali berturut-turut menghasilkan halaman "Terlalu sering".

Kalau ternyata **semua pengunjung terblokir sekaligus** setelah beberapa percobaan login, alamat IP mereka terbaca sama. Coba ubah `JUMLAH_PROXY` (0 atau 2) di `.env`, lalu Reload.

## Memperbarui

```bash
cd ~/moela && git pull
pip install -r requirements.txt
flask --app app db upgrade
```

Lalu tekan **Reload** di tab Web.

## Catatan

- Panduan ini belum saya jalankan langsung di PythonAnywhere. Langkah dan nama menunya mengikuti dokumentasi mereka, jadi kalau ada yang berbeda, ikuti pesan di layar dan perbarui berkas ini.
- Bootstrap dan font dimuat dari CDN di browser pengunjung, jadi tidak perlu internet keluar dari server.
- Semua akun demo memakai kata sandi publik. Itu sengaja untuk demo, dan sebabnya data direset berkala.
