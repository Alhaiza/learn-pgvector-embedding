# simple-embedding-pgvector

Study case tingkat pemula untuk memahami konsep dasar **Text Embedding** dan pencarian semantik menggunakan **PostgreSQL (`pgvector`)** serta model embedding lokal **Ollama** (`paraphrase-multilingual`, 768 dimensi) lewat terminal (CLI).

## 1. Gambaran Bisnis & Alur Kerja (Non-Teknis)

### Masalah yang Diselesaikan
Pada pencarian konvensional (`Ctrl+F` atau SQL `LIKE '%kata%'`), komputer hanya mencocokkan **huruf yang persis sama**. Akibatnya, ketika pengguna mengetik *"lagi lapar mau cari makanan"*, sistem biasa tidak akan menemukan catatan *"Siang tadi perut keroncongan, jadi mampir ke warung dekat kantor untuk menyantap soto ayam hangat dan es teh manis"*, karena kata *"lapar"* dan *"makanan"* tidak tertulis di sana.

Proyek ini menyelesaikan masalah tersebut dengan **pencarian berbasis makna (*semantic search*)**: kalimat diubah terlebih dahulu menjadi **koordinat makna** berupa 768 angka, sehingga kalimat yang topiknya mirip memiliki posisi yang berdekatan meskipun pilihan katanya berbeda.

### Alur Bisnis End-to-End (2 Fase)
1. **Fase A (Persiapan Data / Ingestion via `ingest.py`):**
   Kumpulan catatan teks dikirim satu per satu ke "penerjemah makna" (Ollama) untuk diubah menjadi 768 angka koordinat, lalu teks asli beserta koordinatnya disimpan ke "gudang pencarian" (PostgreSQL).
2. **Fase B (Pencarian Pengguna / Retrieval via `search.py`):**
   Pengguna mengetik pertanyaan bebas di terminal. Pertanyaan itu diterjemahkan menjadi 768 angka memakai model yang **sama persis**, lalu PostgreSQL mengukur jarak antara koordinat pertanyaan dengan semua catatan yang tersimpan dan mengurutkannya dari yang paling relevan.

### Diagram Alur Sistem

```mermaid
flowchart LR
    DC["docker-compose.yml (Ollama 11434)"] --> OL["Ollama /api/embed (paraphrase-multilingual)"]
    ENV[".env (Kredensial DB & Ollama)"] --> ING["ingest.py (Fase A: Simpan)"]
    ENV --> SRC["search.py (Fase B: Cari)"]
    ING -->|"1. Kirim 25 catatan"| OL
    OL -->|"2. Vektor 768 angka"| ING
    ING -->|"3. INSERT teks + vector(768)"| DB["PostgreSQL pgvector (Tabel notes)"]
    USR["User di Terminal (CLI)"] -->|"4. Query bebas"| SRC
    SRC -->|"5. Kirim query"| OL
    OL -->|"6. Vektor query (768)"| SRC
    SRC -->|"7. SELECT & ORDER BY <=>"| DB
    DB -->|"8. Hasil terurut paling mirip"| USR
```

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

## Bedah Teknis: File-ke-File, Code-ke-Code, dan Syntax-ke-Syntax

Agar kode di `ingest.py` dan `search.py` tetap ringkas tanpa komentar berlebih di setiap baris, bagian ini membedah proyek secara teknis dari tingkat **antar-file**, **alur eksekusi kode**, **variabel**, hingga **sintaks Python & SQL**.

### A. Hubungan File-ke-File (Bagaimana Semua File Saling Terhubung)

| File / Komponen Sumber | Terhubung Ke | Peran & Alur Data |
|---|---|---|
| `docker-compose.yml` | Layanan Ollama (`127.0.0.1:11434`) | Menjalankan container `simple-embedding-ollama` dengan volume persisten `ollama_data` agar endpoint `/api/embed` siap melayani `ingest.py` dan `search.py`. |
| `.env.example` | `.env` | Template konfigurasi aman untuk Git yang disalin secara lokal menjadi `.env`, lalu diisi kredensial PostgreSQL lokal. |
| `.env` | `ingest.py` & `search.py` | Dimuat otomatis oleh `load_dotenv()` dan dibaca via `os.getenv(...)` untuk memasok `PGHOST`, `PGPORT`, `PGDATABASE`, `PGUSER`, `PGPASSWORD`, `OLLAMA_URL`, dan `EMBED_MODEL`. |
| `requirements.txt` | `.venv` | Daftar 3 paket Python (`psycopg[binary]`, `python-dotenv`, `requests`) yang dipasang ke virtual environment terisolasi proyek. |
| `.venv` | `pyrightconfig.json` | `pyrightconfig.json` (`venvPath: "."`, `venv: ".venv"`) mengarahkan BasedPyright/Pyright di editor ke `.venv` agar seluruh import terbaca tanpa error. |
| `ingest.py` | PostgreSQL (`tabel notes`) | Mengaktifkan ekstensi `vector`, membuat dan mengosongkan tabel `notes`, lalu mengisi 25 teks catatan beserta kolom `embedding vector(768)`. |
| PostgreSQL (`tabel notes`) | `search.py` | Menyimpan seluruh vektor catatan yang dibaca oleh `search.py` untuk dihitung jaraknya (`<=>`) dan diurutkan berdasarkan kemiripan makna. |
| `.gitignore` | Git | Mencegah `.env`, `.venv/`, `.ruff_cache/`, dan `__pycache__/` masuk ke riwayat commit agar kredensial lokal tidak bocor. |

### B. Alur Code-ke-Code (Urutan Eksekusi Fungsi di Dalam Kode)

#### 1. Trace Eksekusi `ingest.py` (Menyimpan Catatan)
```text
if __name__ == "__main__"
  -> main()
     -> load_dotenv()                              # baca .env
     -> connect_db()                               # buka koneksi PostgreSQL
     -> SQL: CREATE EXTENSION -> CREATE TABLE -> TRUNCATE
     -> loop setiap note di NOTES (25 catatan):
          -> get_embedding(note, ollama_url, model) # POST /api/embed -> validasi 768 float finite
          -> format_vector(vector)                  # ubah list float jadi '[0.12345678,...]'
          -> SQL: INSERT INTO notes (content, embedding) VALUES (%s, %s::vector)
     -> conn.commit()                              # simpan permanen ke database
```

- **`get_embedding(text, ollama_url, model)`:** memvalidasi awalan `http://`/`https://`, mengirim `POST /api/embed` (`timeout=60`), memeriksa status HTTP (`raise_for_status()`), mengambil `embeddings[0]`, lalu memastikan panjangnya tepat `768` (`EMBED_DIM`) dan semua angka valid (`math.isfinite`).
- **`format_vector(vector)`:** mengubah daftar 768 angka Python menjadi teks `"[0.12345678,...]"` (8 angka di belakang koma) agar dapat di-cast menjadi tipe `::vector` di PostgreSQL.
- **`connect_db()`:** memastikan `PGPASSWORD` tersedia di `.env`, lalu membuka koneksi ke PostgreSQL melalui `psycopg.connect(...)`.

#### 2. Trace Eksekusi `search.py` (Mencari Berdasarkan Makna)
```text
if __name__ == "__main__"
  -> main()
     -> load_dotenv()                              # baca .env
     -> sys.argv[1:] -> gabung jadi query          # validasi tidak kosong & maks 500 karakter
     -> get_embedding(query, ollama_url, model)    # ubah query jadi 768 float (model wajib sama)
     -> format_vector(...)                         # ubah jadi string '[0.12345678,...]'
     -> connect_db()                               # buka koneksi PostgreSQL
     -> SQL: SELECT id, content,
             embedding <=> %s::vector AS cosine_distance,
             1 - (embedding <=> %s::vector) AS cosine_similarity
             FROM notes ORDER BY embedding <=> %s::vector ASC
     -> cur.fetchall()                             # ambil seluruh baris hasil terurut
     -> loop enumerate(rows, start=1)              # cetak #rank, Similarity, Distance, Note ID, isi
```

### C. Variabel & Struktur Data (Ini Nampung Apa?)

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

### D. Kamus Sintaks Python & SQL (Syntax-ke-Syntax)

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
