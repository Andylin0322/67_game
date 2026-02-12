import json
import random
import os
from datetime import datetime, timedelta

# --- CONFIG ---
DB_FILE = "players.json"
NUM_PINS_TO_ADD = 50

# Singapore Bounds (approximate)
LAT_MIN, LAT_MAX = 1.25, 1.45
LON_MIN, LON_MAX = 103.60, 104.00

# Cyberpunk Lore Generators
RARITIES = ["COMMON", "UNCOMMON", "RARE", "LEGENDARY"]
REASONS = [
    "Detected trace amounts of glitch energy in sector.",
    "Visual anomaly confirmed. Structure mimics numerical constant 67.",
    "Shadow alignment optimal. Target verified.",
    "Bio-digital feedback loop detected.",
    "Man-made interference found. Low relevance.",
    "Atmospheric disturbance pattern matches protocol 67."
]
BOT_NAMES = ["Sector_7_Drone", "Net_Runner_X", "System_Daemon", "Ghost_In_Shell", "Unit_67"]

def load_db():
    if not os.path.exists(DB_FILE):
        return {"_system_settings": {}}
    with open(DB_FILE, 'r') as f:
        return json.load(f)

def save_db(data):
    with open(DB_FILE, 'w') as f:
        json.dump(data, f, indent=4)

def generate_pin():
    # Random Coord in SG
    lat = random.uniform(LAT_MIN, LAT_MAX)
    lon = random.uniform(LON_MIN, LON_MAX)
    
    # Random Stats
    rarity = random.choice(RARITIES)
    score = 0
    if rarity == "COMMON": score = random.randint(10, 50)
    elif rarity == "UNCOMMON": score = random.randint(51, 150)
    elif rarity == "RARE": score = random.randint(151, 300)
    elif rarity == "LEGENDARY": score = random.randint(301, 500)
    
    return {
        "timestamp": str(datetime.now() - timedelta(hours=random.randint(0, 48))),
        "score": score,
        "rarity": rarity,
        "reason": random.choice(REASONS),
        "lat": lat,
        "lon": lon,
        "media_url": "/static/results/static_noise.jpg", # Placeholder image
        "type": "image"
    }

def main():
    db = load_db()
    
    print(f"Injecting {NUM_PINS_TO_ADD} false signals into the matrix...")
    
    for _ in range(NUM_PINS_TO_ADD):
        # Pick a random bot (create if not exists)
        bot_name = random.choice(BOT_NAMES)
        if bot_name not in db:
            db[bot_name] = {
                "password": "bot",
                "region": "GLOBAL",
                "lifetime_finds": 0,
                "total_score": 0,
                "find_history": []
            }
        
        # Generate and add pin
        pin = generate_pin()
        db[bot_name]["find_history"].append(pin)
        
        # Update stats
        db[bot_name]["lifetime_finds"] += 1
        db[bot_name]["total_score"] += pin["score"]
        
        # Randomly update daily/weekly for realism
        if "daily_finds" not in db[bot_name]: db[bot_name]["daily_finds"] = 0
        db[bot_name]["daily_finds"] += pin["score"]

    save_db(db)
    print("Injection complete. Map populated.")

if __name__ == "__main__":
    main()