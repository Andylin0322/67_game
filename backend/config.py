import os

# --- PATHS ---
UPLOAD_DIR = "uploads"
RESULTS_DIR = "static/results"
DB_FILE = "players.json"

# --- ENSURE DIRECTORIES EXIST ---
os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(RESULTS_DIR, exist_ok=True)