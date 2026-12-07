import os
from dotenv import load_dotenv
from smolagents import ToolCallingAgent, OpenAIServerModel, tool

# 1. Környezeti változók biztonságos betöltése a .env fájlból
load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")
if not api_key:
    raise RuntimeError("Hiányzik a GEMINI_API_KEY a .env fájlból vagy a környezetből.")

# 2. Ugyanaz az ingyenes Google AI Studio végpont és modell, mint a Unit 1-ben
model = OpenAIServerModel(
    model_id="gemini-flash-lite-latest",
    api_base="https://generativelanguage.googleapis.com/v1beta/openai/",
    api_key=api_key,
)


# 3. A meglévő hálózati eszközünk (@tool)
@tool
def get_port_service(port: int) -> str:
    """Visszaadja a leggyakoribb hálózati szolgáltatást egy adott TCP portszámhoz.

    Args:
        port: A vizsgálandó TCP portszám (pl. 22, 53, 80, 443).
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


# 4. JSON-alapú ToolCallingAgent példányosítása (nincs Python kódfuttató sandbox)
agent = ToolCallingAgent(
    tools=[get_port_service],
    model=model,
    max_steps=4,
)

if __name__ == "__main__":
    print("--- ToolCallingAgent indítása ---")
    result = agent.run("Milyen szolgáltatás fut a 22-es és a 443-as TCP porton?")
    print("\nVégső válasz:", result)