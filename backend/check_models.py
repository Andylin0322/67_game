from google import genai
import os

# Paste your NEW API key here directly for this test
client = genai.Client(api_key="AIzaSyDYVHOW58LPoMGkdpoL1v-U3MYe73Eydu8")

print("--- AVAILABLE MODELS ---")
for m in client.models.list():
    if "generateContent" in m.supported_actions:
        print(f"Name: {m.name} | Display: {m.display_name}")