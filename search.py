"""Mencari catatan harian paling relevan berdasarkan makna menggunakan pgvector."""

from __future__ import annotations

import math
import os
import sys

import psycopg
import requests
from dotenv import load_dotenv

# --- Konfigurasi & Batasan Query ---
EMBED_DIM = 768
MAX_QUERY_LENGTH = 500


# --- Pembuatan & Format Embedding ---
def get_embedding(text: str, ollama_url: str, model: str) -> list[float]:
    """Ubah teks query menjadi vektor menggunakan model embedding yang sama."""
    if not ollama_url.startswith(("http://", "https://")):
        raise ValueError("OLLAMA_URL harus diawali http:// atau https://")

    # Kirim kalimat pencarian ke Ollama pakai model yang SAMA dengan ingest.py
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

    # Ambil daftar angka pertama [0] lalu pastikan jumlahnya pas 768 & valid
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
    # Gabungkan 768 angka jadi teks '[0.12345678,...]' untuk dipakai di query SQL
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


# --- Proses Utama Pencarian Semantik ---
def main(argv: list[str] | None = None) -> int:
    # 1. Muat .env dan gabungkan teks yang diketik di terminal jadi 1 query
    load_dotenv()
    args = sys.argv[1:] if argv is None else argv
    query = " ".join(args).strip()

    if not query:
        print('Cara pakai: python search.py "<kata pencarian>"', file=sys.stderr)
        return 1

    if len(query) > MAX_QUERY_LENGTH:
        print(
            f"Query terlalu panjang (maksimal {MAX_QUERY_LENGTH} karakter).",
            file=sys.stderr,
        )
        return 1

    ollama_url = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434")
    model = os.getenv("EMBED_MODEL", "paraphrase-multilingual")

    try:
        # 2. Ubah query jadi 768 angka lalu cari catatan paling mirip di PostgreSQL
        query_vector = format_vector(get_embedding(query, ollama_url, model))
        with connect_db() as conn, conn.cursor() as cur:
            cur.execute(
                """
                    SELECT
                        id,
                        content,
                        -- <=> = jarak makna (0 sama persis, makin kecil makin mirip)
                        embedding <=> %s::vector AS cosine_distance,
                        -- Skor kemiripan (1 - jarak): makin dekat 1.0 makin nyambung
                        1 - (embedding <=> %s::vector) AS cosine_similarity
                    FROM notes
                    -- Urutkan dari jarak paling kecil (paling mirip ditaruh atas)
                    ORDER BY embedding <=> %s::vector ASC;
                    """,
                (query_vector, query_vector, query_vector),
            )
            rows = cur.fetchall()
    except requests.RequestException as exc:
        print(f"Gagal menghubungi Ollama ({ollama_url}): {exc}", file=sys.stderr)
        return 1
    except psycopg.errors.UndefinedTable:
        print(
            "Tabel 'notes' belum ada. Jalankan 'python ingest.py' terlebih dahulu.",
            file=sys.stderr,
        )
        return 1
    except psycopg.Error as exc:
        print(f"Gagal mengakses PostgreSQL: {exc}", file=sys.stderr)
        return 1
    except ValueError as exc:
        print(f"Konfigurasi atau data tidak valid: {exc}", file=sys.stderr)
        return 1

    if not rows:
        print(
            "Tabel 'notes' masih kosong. Jalankan 'python ingest.py' terlebih dahulu."
        )
        return 0

    print(f'Query: "{query}"')
    print(f"Model: {model}\n")
    print("Hasil Pencarian Semantik (terurut dari paling mirip):")
    print("-" * 72)
    # 3. Cetak semua hasil dari skor kemiripan tertinggi ke terendah
    for rank, row in enumerate(rows, start=1):
        note_id = int(row[0])  # type: ignore[arg-type]
        content = str(row[1])
        distance = float(row[2])  # type: ignore[arg-type]
        similarity = float(row[3])  # type: ignore[arg-type]
        print(
            f"#{rank} | Similarity: {similarity:.4f} | Distance: {distance:.4f} "
            f"| Note ID: {note_id}"
        )
        print(f"    {content}\n")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
