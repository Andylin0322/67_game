import os

# --- PATHS ---
# Since index.html is in backend/, we serve static files from ./static
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_DIR = os.path.join(BASE_DIR, "uploads")
STATIC_DIR = os.path.join(BASE_DIR, "static")
RESULTS_DIR = os.path.join(STATIC_DIR, "results")
DB_FILE = os.path.join(BASE_DIR, "players.json")

# --- GEMINI CONFIG ---
# Get this from https://aistudio.google.com/
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "AIzaSyDYVHOW58LPoMGkdpoL1v-U3MYe73Eydu8")

# --- ENSURE DIRECTORIES EXIST ---
os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(RESULTS_DIR, exist_ok=True)

