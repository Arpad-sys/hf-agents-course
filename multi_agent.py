import os
from dotenv import load_dotenv
from smolagents import CodeAgent, ToolCallingAgent, OpenAIServerModel, tool

load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")
if not api_key:
    raise RuntimeError("Hiányzik a GEMINI_API_KEY a .env fájlból vagy a környezetből.")

model = OpenAIServerModel(
    model_id="gemini-flash-lite-latest",
    api_base="https://generativelanguage.googleapis.com/v1beta/openai/",
    api_key=api_key,
)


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


# 1. Specializált al-ágens (Managed Agent) – kötelező a name és a description!
port_specialist = ToolCallingAgent(
    tools=[get_port_service],
    model=model,
    max_steps=3,
    name="port_specialist",
    description="Hálózati TCP portokhoz tartozó szolgáltatások azonosítását végzi. Adj neki konkrét portszámokat!",
)

# 2. Vezető ágens (Manager Agent) – nincs saját eszköze, csak az al-ágenst irányítja
manager_agent = CodeAgent(
    tools=[],
    model=model,
    managed_agents=[port_specialist],
    max_steps=3,
    additional_authorized_imports=[],
)

if __name__ == "__main__":
    print("--- Multi-Agent delegálás indítása ---")
    result = manager_agent.run(
        "Derítsd ki a hálózati szakértő segítségével, mi fut a 80-as és a 22-es TCP porton, "
        "majd röviden írd le, melyiket kell titkosított alternatívára cserélni!"
    )
    print("\nVezető ágens végső válasza:\n", result)