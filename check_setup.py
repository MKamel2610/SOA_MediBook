"""Smoke test: run from the repo root with `python check_setup.py`."""
import os
from pathlib import Path

import mysql.connector
import requests
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env.example", encoding="utf-8-sig")
load_dotenv(ROOT / ".env", encoding="utf-8-sig", override=True)

print("== Database ==")
try:
    conn = mysql.connector.connect(
        host=os.getenv("DB_HOST", "127.0.0.1"),
        port=int(os.getenv("DB_PORT", "3306")),
        user=os.getenv("DB_USER", "clinic_user"),
        password=os.getenv("DB_PASSWORD", ""),
        database=os.getenv("DB_NAME", "clinic_system"),
    )
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM doctors")
    print("OK  doctors:", cur.fetchone()[0])
    cur.execute("SELECT COUNT(*) FROM slots")
    print("OK  slots:  ", cur.fetchone()[0])
    conn.close()
except Exception as e:
    print("FAIL", e)

print("\n== Services ==")
for name, port in [("appointment", 5001), ("doctor", 5002), ("billing", 5003),
                   ("patient", 5004), ("notification", 5005)]:
    try:
        r = requests.get(f"http://localhost:{port}/health", timeout=2)
        print("OK  " if r.status_code == 200 else "FAIL", name, port, r.status_code)
    except requests.RequestException:
        print("DOWN", name, port)