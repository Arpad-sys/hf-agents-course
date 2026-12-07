import os
import gradio as gr
from dotenv import load_dotenv
from smolagents import CodeAgent, OpenAIServerModel, tool

# 1. Környezeti változók (GEMINI_API_KEY) betöltése a .env fájlból
load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")
if not api_key:
    raise RuntimeError("Hiányzik a GEMINI_API_KEY a .env fájlból vagy a környezetből.")


# 2. Saját eszköz (Tool) definiálása az ágens számára
@tool
def get_port_service(port: int) -> str:
    """
    Visszaadja a leggyakoribb hálózati szolgáltatást egy adott TCP portszámhoz.

    Args:
        port: A vizsgált TCP port száma (pl. 22, 80, 443).
    """
    try:
        port_num = int(port)
    except (TypeError, ValueError):
        return f"Érvénytelen portszám: {port!r}. Egész számot adj meg (pl. 22, 80, 443)."

    services = {
        22: "SSH (Secure Shell - titkosított távoli elérés)",
        53: "DNS (Domain Name System - névfeloldás)",
        80: "HTTP (titkosítatlan webes forgalom)",
        443: "HTTPS (TLS-sel titkosított webes forgalom)",
    }
    return services.get(port_num, f"A {port_num}-es port nincs az alapértelmezett listában.")


# 3. Nyelvi modell csatlakoztatása a Google Gemini OpenAI-kompatibilis végpontjához
model = OpenAIServerModel(
    model_id="gemini-flash-lite-latest",
    api_base="https://generativelanguage.googleapis.com/v1beta/openai/",
    api_key=api_key,
)

# 4. Ágens példányosítása biztonsági és kvótakorlátokkal
agent = CodeAgent(
    tools=[get_port_service],
    model=model,
    max_steps=4,
    additional_authorized_imports=[],
)


# 5. Összekötő függvény a Gradio felület és az ágens között
def ask_agent(message: str, history: list) -> str:
    if not message or not message.strip():
        return "Kérlek, írj be egy kérdést vagy egy TCP portszámot (pl. 22, 53, 80, 443)."
    try:
        return str(agent.run(message.strip()))
    except Exception as exc:
        return f"Hiba történt a kérés feldolgozása közben: {exc}"


# 6. Webes felület konfigurálása
demo = gr.ChatInterface(
    fn=ask_agent,
    title="Hálózati TCP Port Asszisztens (smolagents)",
    description="Kérdezz rá egy TCP portszámra (pl. 22, 53, 80, 443), és az AI-ágens a saját Python-eszközével ellenőrzi!",
)

if __name__ == "__main__":
    # Kizárólag a localhost (127.0.0.1) interfészen hallgat
    demo.launch(server_name="127.0.0.1")