import time
import json
import os
from google import genai
from google.genai import types
from config import GEMINI_API_KEY

client = genai.Client(api_key=GEMINI_API_KEY)

class GeminiScanner:
    def __init__(self):
        # Gemini 1.5 Flash is the most stable for video ingestion
        self.model_name = "gemini-flash-latest"

    def analyze_media(self, file_path, mime_type):
        try:
            # The "Judge" Prompt
            prompt = """
            You are the AI Arbiter for 'Project 67'.
            GOAL: Verify if "67" is present in this media.
            
            DEFINITION OF "67":
            1. VISUAL: The numerals "6" and "7" appearing adjacent, or 6 of a certain item, followed by 7 of a certain item, in two distinct groups.
            2. ACTION/MOTION: An object moving, oscillating, or tracing the shape of 67.
            3. AUDITORY: A sound pattern (e.g. 6 beats then 7 beats) or announcement.

            STRICT SCORING RULES (0-500):
            
            [TIER 0: REJECT] (Score: 0)
            - Digital screens, phones, or computer monitors (ANTI-CHEAT).
            - No 67 detected.

            [TIER 1: MAN-MADE / INTENTIONAL] (Score: 10-50)
            - Handwritten on paper.
            - A human manually tracing "67" with their hand (Boring).

            [TIER 2: INCIDENTAL / UNCOMMON] (Score: 51-150)
            - Printed signs, receipts, license plates.
            
            [TIER 3: MECHANICAL / DYNAMIC] (Score: 151-300)
            - Weighing scales, clocks, shadow patterns.

            [TIER 4: LEGENDARY / NATURAL] (Score: 301-500)
            - Clouds, smoke, nature, massive scale.

            OUTPUT JSON ONLY:
            {
                "valid": boolean,
                "score": integer,
                "rarity_label": "GLITCH" | "COMMON" | "UNCOMMON" | "RARE" | "LEGENDARY",
                "reason": "Short tactical log. If motion detected, describe it.",
                "detected_objects": ["list"]
            }
            """

            # --- IMAGE PATH (INLINE) ---
            if "image" in mime_type:
                print(f"Scanning Image ({mime_type})...")
                with open(file_path, "rb") as f:
                    file_bytes = f.read()

                response = client.models.generate_content(
                    model=self.model_name,
                    contents=[
                        types.Part.from_bytes(data=file_bytes, mime_type=mime_type),
                        prompt
                    ],
                    config=types.GenerateContentConfig(response_mime_type="application/json")
                )

            # --- VIDEO PATH (FILE API) ---
            else:
                # TRICK: Force video/mp4 for .mov files
                # This fixes the "State: Failed" error for iPhone videos
                upload_mime = "video/mp4" 
                print(f"Uploading Video as {upload_mime}...")
                
                # Upload using the path string
                file_ref = client.files.upload(
                    file=file_path,
                    config=types.UploadFileConfig(
                        mime_type=upload_mime, 
                        display_name="Project 67 Video"
                    )
                )
                
                # Wait for processing
                print(f"Video ID: {file_ref.name}. Processing...")
                while file_ref.state.name == "PROCESSING":
                    time.sleep(2) # Poll every 2 seconds
                    file_ref = client.files.get(name=file_ref.name)
                
                # Check for failure
                if file_ref.state.name == "FAILED":
                    # Detailed error logging
                    raise ValueError(f"Google Processing FAILED. (Video might be empty or corrupt). State: {file_ref.state.name}")
                
                print(f"Video Ready (State: {file_ref.state.name}). Analyzing...")
                
                response = client.models.generate_content(
                    model=self.model_name,
                    contents=[file_ref, prompt],
                    config=types.GenerateContentConfig(response_mime_type="application/json")
                )

            return json.loads(response.text)

        except Exception as e:
            print(f"Gemini Error: {e}")
            return {
                "valid": False, "score": 0, "rarity_label": "ERROR",
                "reason": f"SIGNAL LOST: {str(e)[:100]}",
                "detected_objects": []
            }

scanner = GeminiScanner()