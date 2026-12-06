import os
from dotenv import load_dotenv
from huggingface_hub import HfApi

load_dotenv()

token = os.getenv("HF_TOKEN")
if not token:
    raise ValueError("Nem található a HF_TOKEN a .env fájlban!")

api = HfApi(token=token)
user_info = api.whoami()
print(f"Sikeres hitelesítés! Felhasználónév: {user_info['name']}")