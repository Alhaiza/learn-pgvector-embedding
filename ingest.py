"""Membuat skema pgvector dan menyimpan daftar catatan harian beserta embedding-nya."""

from __future__ import annotations

import math
import os
import sys
from pathlib import Path

import psycopg
import requests

# --- Konfigurasi & Data Catatan ---
EMBED_DIM = 768

NOTES: list[str] = [
    (
        "Pagi ini hujan deras sejak subuh, akhirnya saya pesan ojek online "
        "dan membawa jas hujan agar tidak basah kuyup saat berangkat kerja."
    ),
    (
        "Siang tadi perut keroncongan, jadi mampir ke warung dekat kantor "
        "untuk menyantap soto ayam hangat dan es teh manis."
    ),
    (
        "Sore hari laptop mendadak sangat lambat saat membuka banyak tab browser, "
        "sepertinya RAM sudah penuh dan perlu dibersihkan."
    ),
    (
        "Malam ini saya menyempatkan lari santai keliling kompleks selama 30 menit "
        "supaya badan tetap bugar dan tidur lebih nyenyak."
    ),
    (
        "Sebelum tidur, saya mencatat pengeluaran bulan ini dan menyisihkan "
        "sebagian gaji ke rekening tabungan untuk dana darurat."
    ),
    (
        "Pagi akhir pekan saya menyeduh kopi Arabika pakai metode pour-over di dapur, "
        "aromanya harum dan bikin semangat memulai hari."
    ),
    (
        "Kucing oranye di rumah terus mengeong minta makan ikan rebus, lalu tertidur "
        "pulas di atas sofa ruang tamu."
    ),
    (
        "Minggu pagi saya pergi ke pasar tradisional membeli sayuran segar, cabai "
        "rawit, bawang merah, dan ayam kampung untuk stok seminggu."
    ),
    (
        "Malam ini saya mencoba resep nasi goreng spesial pakai telur mata sapi dan "
        "kerupuk udang, rasanya tidak kalah dari restoran."
    ),
    (
        "Hari ini saya menghabiskan dua jam mempelajari cara kerja database vektor "
        "dan menulis skrip Python untuk pencarian berbasis makna."
    ),
    (
        "Sebelum tidur saya membaca tiga bab novel fiksi ilmiah yang alur ceritanya "
        "penuh kejutan tentang penjelajahan luar angkasa."
    ),
    (
        "Siang tadi saya datang ke klinik dokter gigi untuk membersihkan karang gigi "
        "rutin agar gusi tetap sehat dan tidak mudah berdarah."
    ),
    (
        "Bulan depan saya dan teman-teman berencana berlibur ke Bali untuk menikmati "
        "matahari terbenam di pantai dan mencicipi kuliner khas lokal."
    ),
    (
        "Rantai motor mulai berisik saat dipakai macet-macetan, jadi saya mampir ke "
        "bengkel dekat rumah untuk ganti oli dan stel rem."
    ),
    (
        "Saya memindahkan tanaman monstera dan anggrek ke pot tanah liat yang lebih "
        "besar, lalu menyiramnya sedikit agar akarnya tidak busuk."
    ),
    (
        "Akhir pekan kemarin saya menonton film dokumenter alam liar di bioskop "
        "bersama keluarga, gambarnya jernih dan musiknya sangat megah."
    ),
    (
        "Pagi ini rapat evaluasi proyek berjalan cukup panjang karena tim produk dan "
        "engineer menyepakati jadwal rilis fitur baru pekan depan."
    ),
    (
        "Paket berisi sepatu lari baru yang saya pesan lewat marketplace akhirnya "
        "tiba lewat kurir ekspedisi dalam kondisi kotak masih rapi."
    ),
    (
        "Sore hari sempat terjadi pemadaman listrik sekitar satu jam di sekitar "
        "rumah, untungnya lampu darurat dan power bank sudah terisi penuh."
    ),
    (
        "Saat bekerja sendirian di meja belajar, saya suka memutar daftar putar "
        "musik akustik dan lo-fi agar pikiran tetap tenang dan fokus."
    ),
    (
        "Setiap malam saya meluangkan lima belas menit menghafal kosakata Bahasa "
        "Inggris dan berlatih pengucapan lewat aplikasi belajar di ponsel."
    ),
    (
        "Hari Sabtu saya membereskan kamar tidur, mengganti sprei, menyapu lantai, "
        "dan mencuci tumpukan pakaian kotor sampai semuanya rapi."
    ),
    (
        "Setelah menyisihkan dana darurat, saya mulai rutin membeli reksa dana pasar "
        "uang setiap awal bulan untuk tujuan keuangan jangka panjang."
    ),
    (
        "Minggu sore kami sekeluarga berkumpul di rumah nenek sambil menikmati kue "
        "tradisional dan berbincang hangat tentang rencana mudik lebaran."
    ),
    (
        "Menjelang senja saya berjalan kaki di taman kota sambil membawa kamera "
        "mirrorless untuk memotret siluet pepohonan dan langit jingga."
    ),
]


# --- Konfigurasi Environment (.env) ---
def load_env(env_path: Path | None = None) -> None:
    """Muat file .env sederhana ke os.environ tanpa library tambahan."""
    path = env_path or (Path(__file__).resolve().parent / ".env")
    if not path.is_file():
        return

    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key:
            os.environ.setdefault(key, value)


# --- Pembuatan & Format Vektor Embedding ---
def get_embedding(text: str, ollama_url: str, model: str) -> list[float]:
    """Minta vektor embedding dari Ollama /api/embed dan validasi dimensinya."""
    if not ollama_url.startswith(("http://", "https://")):
        raise ValueError("OLLAMA_URL harus diawali http:// atau https://")

    endpoint = f"{ollama_url.rstrip('/')}/api/embed"
    response = requests.post(
        endpoint,
        json={"model": model, "input": text},
        timeout=60,
    )
    response.raise_for_status()
    payload = response.json()

    embeddings = payload.get("embeddings")
    if not isinstance(embeddings, list) or not embeddings:
        raise ValueError("Respons Ollama tidak memiliki field 'embeddings' yang valid.")

    vector = embeddings[0]
    if not isinstance(vector, list) or len(vector) != EMBED_DIM:
        actual_len = len(vector) if isinstance(vector, list) else 0
        raise ValueError(
            f"Dimensi vektor tidak cocok: diharapkan {EMBED_DIM}, diterima {actual_len}."
        )

    floats = [float(value) for value in vector]
    if not all(math.isfinite(value) for value in floats):
        raise ValueError("Vektor embedding mengandung nilai non-finite (NaN/Inf).")
    return floats


def format_vector(vector: list[float]) -> str:
    """Ubah list float menjadi literal vector PostgreSQL, misalnya '[0.1,0.2,...]'."""
    return "[" + ",".join(f"{value:.8f}" for value in vector) + "]"


# --- Koneksi Database PostgreSQL ---
def connect_db() -> psycopg.Connection[tuple[object, ...]]:
    """Buka koneksi PostgreSQL menggunakan variabel dari .env."""
    password = os.getenv("PGPASSWORD")
    if not password:
        raise ValueError("PGPASSWORD belum diatur. Periksa file .env Anda.")

    return psycopg.connect(
        host=os.getenv("PGHOST", "127.0.0.1"),
        port=int(os.getenv("PGPORT", "5432")),
        dbname=os.getenv("PGDATABASE", "db_learn_embedding"),
        user=os.getenv("PGUSER", "postgres"),
        password=password,
        connect_timeout=10,
    )


# --- Alur Utama Ingestion ---
def main() -> int:
    load_env()
    ollama_url = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434")
    model = os.getenv("EMBED_MODEL", "paraphrase-multilingual")

    try:
        with connect_db() as conn:
            with conn.cursor() as cur:
                # 1. Inisialisasi ekstensi pgvector, tabel notes, dan reset isi lama
                cur.execute("CREATE EXTENSION IF NOT EXISTS vector;")
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS notes (
                        id SERIAL PRIMARY KEY,
                        content TEXT NOT NULL,
                        embedding vector(768) NOT NULL
                    );
                    """
                )
                # Bersihkan data lama agar ingest.py aman dijalankan ulang saat belajar
                cur.execute("TRUNCATE TABLE notes RESTART IDENTITY;")

                # 2. Buat embedding tiap catatan dan simpan ke PostgreSQL
                print(f"Mengubah {len(NOTES)} catatan menjadi embedding ({model})...\n")
                for idx, note in enumerate(NOTES, start=1):
                    vector = get_embedding(note, ollama_url, model)
                    cur.execute(
                        "INSERT INTO notes (content, embedding) VALUES (%s, %s::vector);",
                        (note, format_vector(vector)),
                    )
                    preview = [round(num, 4) for num in vector[:5]]
                    print(f"[{idx}] Dimensi: {len(vector)} | 5 angka awal: {preview}")
                    print(f"    Catatan: {note}\n")

            conn.commit()
    except requests.RequestException as exc:
        print(f"Gagal menghubungi Ollama ({ollama_url}): {exc}", file=sys.stderr)
        return 1
    except psycopg.Error as exc:
        print(f"Gagal mengakses PostgreSQL: {exc}", file=sys.stderr)
        return 1
    except ValueError as exc:
        print(f"Konfigurasi atau data tidak valid: {exc}", file=sys.stderr)
        return 1

    print(f"Selesai! {len(NOTES)} catatan harian tersimpan di tabel 'notes'.")
    return 0


# --- Entrypoint CLI ---
if __name__ == "__main__":
    raise SystemExit(main())
