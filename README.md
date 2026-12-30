# simple-embedding-pgvector

Study case tingkat pemula untuk memahami konsep dasar **Text Embedding** dan pencarian semantik menggunakan **PostgreSQL (`pgvector`)** serta model embedding lokal **Ollama** (`paraphrase-multilingual`, 768 dimensi) lewat terminal (CLI).

## Arsitektur Singkat

- **Database:** Memanfaatkan container PostgreSQL `postgres-dev` yang sudah aktif di `127.0.0.1:5432`, dengan database terisolasi khusus bernama `db_learn_embedding`.
- **Embedding Model:** Container Ollama lokal (`docker-compose.yml`, port `127.0.0.1:11434`) dengan model `paraphrase-multilingual` (768 dimensi, mendukung Bahasa Indonesia).
- **Aplikasi CLI:** Dua skrip Python sederhana (`ingest.py` dan `search.py`) yang hanya bergantung pada `psycopg[binary]`, `python-dotenv`, dan `requests`, tanpa framework web, ORM, LangChain, atau index lanjutan (HNSW/IVFFlat).

## Struktur File

| File | Peran |
|---|---|
| `docker-compose.yml` | Menjalankan layanan Ollama lokal pada `127.0.0.1:11434` dengan volume persisten `ollama_data`. |
| `.env.example` | Template konfigurasi database & Ollama yang aman diunggah ke GitHub. |
| `.gitignore` | Memastikan `.env`, `.venv/`, dan cache Python tidak ter-commit ke Git. |
| `requirements.txt` | Daftar dependensi minimal (`psycopg[binary]`, `python-dotenv`, dan `requests`). |
| `pyrightconfig.json` | Mengarahkan BasedPyright/Pyright ke `.venv` proyek agar import paket terbaca tanpa error di editor. |
| `ingest.py` | Mengaktifkan ekstensi `vector`, membuat tabel `notes (vector(768))`, dan menyimpan 25 catatan harian Bahasa Indonesia beserta vektor embedding-nya. |
| `search.py` | Mengubah query CLI menjadi vektor lalu mengurutkan catatan paling mirip menggunakan *cosine distance* (`<=>`). |

## Cara Menjalankan

### 1. Siapkan Database Terisolasi di `postgres-dev`
Pastikan container `postgres-dev` (`pgvector/pgvector:pg16`) berjalan di port `5432`, lalu buat database khusus:

```powershell
docker exec postgres-dev psql -U postgres -d postgres -c "CREATE DATABASE db_learn_embedding;"
```

### 2. Siapkan File `.env`
Salin template konfigurasi lalu sesuaikan kredensial `postgres-dev` lokal Anda:

```powershell
Copy-Item .env.example .env
```

### 3. Jalankan Ollama & Unduh Model Embedding
```powershell
docker compose up -d
docker exec simple-embedding-ollama ollama pull paraphrase-multilingual
```

### 4. Buat Virtual Environment & Pasang Dependensi Python
```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 5. Masukkan 25 Catatan Harian (`ingest.py`)
```powershell
.\.venv\Scripts\python.exe ingest.py
```

Skrip ini otomatis menjalankan `CREATE EXTENSION IF NOT EXISTS vector;`, membuat tabel `notes` (`vector(768)`), membersihkan isi lama agar aman dijalankan berulang kali, lalu menyimpan 25 catatan beserta embedding-nya.

### 6. Cari Catatan Berdasarkan Makna (`search.py`)
```powershell
.\.venv\Scripts\python.exe search.py "lagi lapar mau cari makanan"
```

## Konsep Inti yang Dipelajari

1. **Text Embedding:** Model `paraphrase-multilingual` mengubah kalimat Bahasa Indonesia menjadi 768 angka *float* yang mewakili maknanya, bukan sekadar kecocokan huruf.
2. **Tipe Data `vector(768)`:** Ekstensi `pgvector` menyimpan vektor berdimensi tetap di PostgreSQL; dimensinya wajib sama persis dengan output model.
3. **Cosine Distance (`<=>`) & Similarity (`1 - distance`):** Query diubah menjadi vektor menggunakan **model yang sama**, lalu dibandingkan jaraknya ke setiap baris. Semakin mendekati `1.0` nilai `Similarity` (atau mendekati `0.0` nilai `Distance`), semakin dekat maknanya.

## Bedah Kode & Sintaks (Panduan Pemula Python)

Agar kode di `ingest.py` dan `search.py` tetap ringkas tanpa komentar berlebih di setiap baris, bagian ini merangkum **apa yang ditampung tiap variabel**, **apa yang dikerjakan tiap proses**, dan **arti sintaks Python/SQL** yang dipakai.

### 1. Ini Nampung Apa? (Variabel & Struktur Data Utama)

| Variabel | File | Menampung Apa? |
|---|---|---|
| `EMBED_DIM` | `ingest.py`, `search.py` | Angka tetap `768`, yaitu jumlah angka (dimensi) output bawaan model `paraphrase-multilingual`. Nilainya wajib sama persis dengan ukuran kolom `vector(768)` di PostgreSQL. |
| `MAX_QUERY_LENGTH` | `search.py` | Batas maksimal panjang kalimat pencarian (`500` karakter) agar input dari terminal tidak terlalu panjang. |
| `NOTES` | `ingest.py` | Daftar (`list[str]`) berisi 25 kalimat catatan harian Bahasa Indonesia yang akan diubah menjadi vektor lalu disimpan ke tabel `notes`. |
| `ollama_url`, `model` | `ingest.py`, `search.py` | Alamat server Ollama (default `http://127.0.0.1:11434`) dan nama model embedding (default `paraphrase-multilingual`) yang dibaca dari `.env`. |
| `payload` | `ingest.py`, `search.py` | Balasan JSON mentah dari Ollama dalam bentuk dictionary Python, contohnya `{"embeddings": [[0.01, -0.02, ...]]}`. |
| `embeddings` | `ingest.py`, `search.py` | Isi key `"embeddings"` dari `payload`, berbentuk daftar berisi daftar angka (Ollama mendukung banyak kalimat sekaligus dalam satu request). |
| `vector` | `ingest.py`, `search.py` | Daftar angka pertama (`embeddings[0]`) milik satu kalimat yang sedang diproses. |
| `floats` | `ingest.py`, `search.py` | Hasil konversi `vector` menjadi 768 angka desimal (`list[float]`) yang sudah lolos validasi bukan `NaN`/`Inf`. |
| `query_vector` | `search.py` | Vektor 768 angka milik kalimat pencarian yang sudah diformat menjadi teks `"[0.12345678,...]"` agar bisa dimasukkan ke query SQL PostgreSQL. |
| `conn`, `cur` | `ingest.py`, `search.py` | `conn` adalah koneksi aktif ke database PostgreSQL; `cur` (*cursor*) adalah objek untuk menjalankan perintah SQL (`CREATE`, `INSERT`, `SELECT`) dan mengambil hasilnya. |
| `rows`, `row` | `search.py` | `rows` adalah daftar seluruh baris hasil `SELECT`. Tiap `row` berisi 4 kolom berurutan: `row[0]` (`note_id`), `row[1]` (`content`), `row[2]` (`distance`), dan `row[3]` (`similarity`). |

### 2. Ini Proses Apa? (Alur Kerja Tiap Fungsi)

1. **`get_embedding(text, ollama_url, model)` (`ingest.py` & `search.py`):**
   - Memastikan `ollama_url` diawali `http://` atau `https://`.
   - Mengirim `text` dan nama `model` ke endpoint Ollama `/api/embed` via HTTP `POST` (batas tunggu `timeout=60` detik).
   - Mengecek status HTTP (`response.raise_for_status()`), mengubah balasan JSON menjadi dictionary Python (`response.json()`), lalu mengambil vektor pertama `embeddings[0]`.
   - Memastikan panjangnya tepat `768` (`EMBED_DIM`) dan semua elemen adalah angka desimal valid (`math.isfinite`), lalu mengembalikan `list[float]`.
2. **`format_vector(vector)` (`ingest.py` & `search.py`):**
   - Mengubah list 768 angka Python menjadi satu string teks `"[0.12345678,...]"` (8 angka di belakang koma) agar dapat di-cast ke tipe `::vector` oleh PostgreSQL.
3. **`connect_db()` (`ingest.py` & `search.py`):**
   - Memastikan `PGPASSWORD` sudah terisi di `.env`, lalu membuka koneksi PostgreSQL memakai `PGHOST`, `PGPORT`, `PGDATABASE`, `PGUSER`, dan `PGPASSWORD` melalui `psycopg.connect(...)`.
4. **`main()` di `ingest.py` (Proses Menyimpan Catatan):**
   - Memanggil `load_dotenv()` untuk memuat variabel dari file `.env`.
   - Membuka koneksi database, mengaktifkan ekstensi `pgvector` (`CREATE EXTENSION IF NOT EXISTS vector`), membuat tabel `notes` dengan kolom `embedding vector(768)`, lalu membersihkan isi lama (`TRUNCATE TABLE notes RESTART IDENTITY`) supaya aman dijalankan ulang.
   - Melakukan loop terhadap 25 catatan di `NOTES`: mengubah tiap kalimat menjadi 768 angka lewat `get_embedding()`, menyimpan teks beserta vektornya via `INSERT INTO notes ... VALUES (%s, %s::vector)`, lalu menampilkan 5 angka pertama sebagai pratinjau.
   - Menjalankan `conn.commit()` agar seluruh data tersimpan permanen di database.
5. **`main()` di `search.py` (Proses Mencari Berdasarkan Makna):**
   - Memanggil `load_dotenv()`, mengambil kata yang diketik di terminal (`sys.argv[1:]`), lalu menggabungkannya menjadi satu string `query`.
   - Menolak `query` jika kosong atau lebih panjang dari `500` karakter (`MAX_QUERY_LENGTH`).
   - Mengubah `query` menjadi 768 angka dengan **model yang sama persis** dengan `ingest.py`, lalu memformatnya lewat `format_vector()`.
   - Menjalankan SQL `SELECT` di PostgreSQL menggunakan operator `<=>` (*cosine distance*) dan rumus `1 - (embedding <=> %s::vector)` (*cosine similarity*), lalu mengurutkan dari jarak terkecil ke terbesar (`ORDER BY embedding <=> %s::vector ASC`).
   - Mengambil seluruh hasil lewat `cur.fetchall()` dan mencetak daftar peringkat (`#1`, `Similarity`, `Distance`, `Note ID`, dan isi catatan) di terminal.

### 3. Sintaks Apa Ini? (Kamus Sintaks Python & SQL)

| Sintaks | Penjelasan Sederhana |
|---|---|
| `"""..."""` (di baris 1 file atau setelah `def`) | **Docstring** (*documentation string*), yaitu catatan dokumentasi bawaan Python yang tampil saat *hover* di editor. **Bukan prompt AI** dan tidak dikirim ke Ollama. |
| `from __future__ import annotations` dan *type hints* (`text: str`, `-> list[float]`, `list[str] \| None`) | Penanda tipe data untuk membantu editor dan *type checker* (BasedPyright) mengecek kecocokan tipe sebelum program dijalankan. Tanda `\|` berarti "atau", dan `->` menandakan tipe nilai yang dikembalikan fungsi. |
| `load_dotenv()` dan `os.getenv("KEY", "default")` | `load_dotenv()` (dari library `python-dotenv`) membaca isi file `.env` ke environment Python. `os.getenv("KEY", "default")` mengambil nilainya, atau memakai `"default"` jika variabel belum diatur. |
| `f"..."`, `:.8f`, `:.4f`, `rstrip("/")` | `f"..."` (*f-string*) menyisipkan nilai variabel langsung ke dalam teks; `:.8f` / `:.4f` memformat angka desimal menjadi 8 atau 4 angka di belakang koma; `rstrip("/")` menghapus tanda `/` berlebih di ujung URL. |
| `isinstance(x, list)` dan `math.isfinite(value)` | `isinstance` mengecek apakah `x` bertipe `list`; `math.isfinite` memastikan angka valid (bukan `NaN` atau tak hingga `Inf` yang dapat merusak perhitungan jarak vektor). |
| `[float(value) for value in vector]` dan `vector[:5]` | Bentuk pertama adalah *list comprehension* (cara ringkas membuat list baru dengan mengubah tiap elemen menjadi `float`); `vector[:5]` adalah *slicing* untuk mengambil 5 elemen pertama (indeks `0` sampai `4`). |
| `with connect_db() as conn:` dan `with conn.cursor() as cur:` | *Context manager* Python yang otomatis menutup koneksi database dan cursor begitu blok selesai dijalankan, termasuk saat terjadi error. |
| `enumerate(NOTES, start=1)` dan `sys.argv[1:]` | `enumerate(..., start=1)` melakukan loop sambil memberi nomor urut mulai dari `1`; `sys.argv[1:]` mengambil semua argumen setelah nama skrip di terminal (`sys.argv[0]` adalah nama file skrip). |
| `try / except ... as exc:` dan `file=sys.stderr` | Menangkap error jaringan Ollama, tabel belum ada, error PostgreSQL, atau konfigurasi salah agar program menampilkan pesan jelas ke saluran error (`stderr`) lalu keluar dengan kode `1`. |
| `if __name__ == "__main__": raise SystemExit(main())` | Menjalankan `main()` hanya saat file dijalankan langsung dari terminal (bukan saat di-`import` oleh file lain), lalu mengembalikan kode keluar `0` (sukses) atau `1` (gagal) ke terminal. |
| SQL `%s`, `%s::vector`, `<=>`, `1 - (embedding <=> %s::vector)` | `%s` adalah placeholder aman dari `psycopg` (mencegah SQL Injection); `::vector` mengubah teks `'[0.1,0.2,...]'` menjadi tipe `vector` PostgreSQL; `<=>` menghitung *cosine distance* (`0` paling mirip); `1 - distance` menghasilkan skor kemiripan (*cosine similarity*, mendekati `1.0` paling relevan). |

## Contoh Hasil Output Uji CLI

### Uji 1: Cocok (Kata Berbeda, Makna Nyambung: Lapar/Makanan)
```text
$ .\.venv\Scripts\python.exe search.py "lagi lapar mau cari makanan"
Query: "lagi lapar mau cari makanan"
Model: paraphrase-multilingual

Hasil Pencarian Semantik (terurut dari paling mirip):
------------------------------------------------------------------------
#1 | Similarity: 0.6353 | Distance: 0.3647 | Note ID: 2
    Siang tadi perut keroncongan, jadi mampir ke warung dekat kantor untuk menyantap soto ayam hangat dan es teh manis.

#2 | Similarity: 0.3086 | Distance: 0.6914 | Note ID: 4
    Malam ini saya menyempatkan lari santai keliling kompleks selama 30 menit supaya badan tetap bugar dan tidur lebih nyenyak.

#3 | Similarity: 0.2433 | Distance: 0.7567 | Note ID: 1
    Pagi ini hujan deras sejak subuh, akhirnya saya pesan ojek online dan membawa jas hujan agar tidak basah kuyup saat berangkat kerja.

#4 | Similarity: 0.2269 | Distance: 0.7731 | Note ID: 3
    Sore hari laptop mendadak sangat lambat saat membuka banyak tab browser, sepertinya RAM sudah penuh dan perlu dibersihkan.

#5 | Similarity: 0.2093 | Distance: 0.7907 | Note ID: 5
    Sebelum tidur, saya mencatat pengeluaran bulan ini dan menyisihkan sebagian gaji ke rekening tabungan untuk dana darurat.
```

### Uji 2: Cocok (Kata Berbeda, Makna Nyambung: Olahraga/Kesehatan)
```text
$ .\.venv\Scripts\python.exe search.py "aktivitas fisik agar tubuh sehat"
Query: "aktivitas fisik agar tubuh sehat"
Model: paraphrase-multilingual

Hasil Pencarian Semantik (terurut dari paling mirip):
------------------------------------------------------------------------
#1 | Similarity: 0.5139 | Distance: 0.4861 | Note ID: 4
    Malam ini saya menyempatkan lari santai keliling kompleks selama 30 menit supaya badan tetap bugar dan tidur lebih nyenyak.

#2 | Similarity: 0.2757 | Distance: 0.7243 | Note ID: 2
    Siang tadi perut keroncongan, jadi mampir ke warung dekat kantor untuk menyantap soto ayam hangat dan es teh manis.
...
```

### Uji 3: Di Luar Topik (Mengamati Penurunan Skor Similarity)
```text
$ .\.venv\Scripts\python.exe search.py "cara merawat tanaman anggrek di pot"
Query: "cara merawat tanaman anggrek di pot"
Model: paraphrase-multilingual

Hasil Pencarian Semantik (terurut dari paling mirip):
------------------------------------------------------------------------
#1 | Similarity: 0.2604 | Distance: 0.7396 | Note ID: 2
    Siang tadi perut keroncongan, jadi mampir ke warung dekat kantor untuk menyantap soto ayam hangat dan es teh manis.

#2 | Similarity: 0.1406 | Distance: 0.8594 | Note ID: 1
    Pagi ini hujan deras sejak subuh, akhirnya saya pesan ojek online dan membawa jas hujan agar tidak basah kuyup saat berangkat kerja.
...
```

> **Catatan Pembelajaran:** SQL `ORDER BY embedding <=> ...` selalu mengembalikan seluruh baris terurut dari yang paling dekat, meskipun query tidak nyambung sama sekali. Perhatikan perbedaan skornya: query relevan menghasilkan similarity **0.51–0.64**, sedangkan query di luar topik turun jauh ke **0.26** ke bawah.
