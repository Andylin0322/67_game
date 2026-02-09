import os
import json
from datetime import date
from config import DB_FILE

def load_data():
    """Loads the DB and initializes system settings if missing."""
    if not os.path.exists(DB_FILE):
        init_data = {
            "_system_settings": {
                "last_daily_reset": str(date.today()),
                "last_weekly_reset_week": date.today().isocalendar()[1]
            }
        }
        with open(DB_FILE, "w") as f:
            json.dump(init_data, f)
    
    with open(DB_FILE, "r") as f:
        data = json.load(f)
        
    # Migration safety: Ensure system settings exist
    if "_system_settings" not in data:
        data["_system_settings"] = {
            "last_daily_reset": str(date.today()),
            "last_weekly_reset_week": date.today().isocalendar()[1]
        }
    
    return data

def save_data(data):
    """Writes data back to the JSON file."""
    with open(DB_FILE, "w") as f:
        json.dump(data, f, indent=4)

def check_global_resets(data):
    """
    Checks if we need to wipe daily or weekly scores based on the current date.
    Returns True if data was modified (needs saving).
    """
    today = date.today()
    current_week = today.isocalendar()[1]
    modified = False
    
    settings = data.get("_system_settings", {})

    # 1. Daily Reset Check
    if settings.get("last_daily_reset") != str(today):
        print(f"[SYSTEM] Performing DAILY reset...")
        for user, stats in data.items():
            if user == "_system_settings": continue
            if isinstance(stats, dict):
                stats["daily_finds"] = 0
        settings["last_daily_reset"] = str(today)
        modified = True

    # 2. Weekly Reset Check
    if settings.get("last_weekly_reset_week") != current_week:
        print(f"[SYSTEM] Performing WEEKLY reset...")
        for user, stats in data.items():
            if user == "_system_settings": continue
            if isinstance(stats, dict):
                stats["weekly_finds"] = 0
        settings["last_weekly_reset_week"] = current_week
        modified = True

    return modified