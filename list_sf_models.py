import httpx
import os
from dotenv import load_dotenv

# Path to backend/.env
env_path = os.path.join("backend", ".env")
load_dotenv(env_path)

api_key = os.getenv("SILICONFLOW_API_KEY")
base_url = "https://api.siliconflow.cn/v1"

print(f"Listing SiliconFlow Speech-to-Text Models...")

try:
    with httpx.Client() as client:
        resp = client.get(
            f"{base_url}/models?sub_type=speech-to-text",
            headers={"Authorization": f"Bearer {api_key}"}
        )
        if resp.status_code == 200:
            models = resp.json().get("data", [])
            for m in models:
                print(f"- {m['id']}")
        else:
            print(f"Failed to list models: {resp.status_code}")
            print(resp.text)

except Exception as e:
    print(f"Request failed: {e}")
