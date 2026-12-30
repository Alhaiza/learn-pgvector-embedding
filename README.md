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
| `ingest.py` | Mengaktifkan ekstensi `vector`, membuat tabel `notes (vector(768))`, dan menyimpan 5 catatan harian Bahasa Indonesia beserta vektor embedding-nya. |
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

### 5. Masukkan 5 Catatan Harian (`ingest.py`)
```powershell
.\.venv\Scripts\python.exe ingest.py
```

Skrip ini otomatis menjalankan `CREATE EXTENSION IF NOT EXISTS vector;`, membuat tabel `notes` (`vector(768)`), membersihkan isi lama agar aman dijalankan berulang kali, lalu menyimpan 5 catatan beserta embedding-nya.

### 6. Cari Catatan Berdasarkan Makna (`search.py`)
```powershell
.\.venv\Scripts\python.exe search.py "lagi lapar mau cari makanan"
```

## Konsep Inti yang Dipelajari

1. **Text Embedding:** Model `paraphrase-multilingual` mengubah kalimat Bahasa Indonesia menjadi 768 angka *float* yang mewakili maknanya, bukan sekadar kecocokan huruf.
2. **Tipe Data `vector(768)`:** Ekstensi `pgvector` menyimpan vektor berdimensi tetap di PostgreSQL; dimensinya wajib sama persis dengan output model.
3. **Cosine Distance (`<=>`) & Similarity (`1 - distance`):** Query diubah menjadi vektor menggunakan **model yang sama**, lalu dibandingkan jaraknya ke setiap baris. Semakin mendekati `1.0` nilai `Similarity` (atau mendekati `0.0` nilai `Distance`), semakin dekat maknanya.

## Contoh Hasil Output Uji CLI

### Uji 1 — Cocok (Kata Berbeda, Makna Nyambung: Lapar/Makanan)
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

### Uji 2 — Cocok (Kata Berbeda, Makna Nyambung: Olahraga/Kesehatan)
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

### Uji 3 — Di Luar Topik (Mengamati Penurunan Skor Similarity)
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
