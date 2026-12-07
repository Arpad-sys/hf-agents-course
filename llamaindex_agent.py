import asyncio
import os
from dotenv import load_dotenv
from llama_index.core.agent.workflow import AgentWorkflow, ToolCall, ToolCallResult
from llama_index.llms.google_genai import GoogleGenAI

# 1. Környezeti változók betöltése (.env)
load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")
if not api_key:
    raise RuntimeError("Hiányzik a GEMINI_API_KEY a .env fájlból vagy a környezetből.")

# 2. Natív Google GenAI illesztő (nincs OpenAI-emulációs fordítási hiba)
llm = GoogleGenAI(
    model="gemini-flash-lite-latest",
    api_key=api_key,
)


# 3. Natív Python-függvény eszközként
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


# 4. Eseményvezérelt AgentWorkflow összeállítása
workflow = AgentWorkflow.from_tools_or_functions(
    [get_port_service],
    llm=llm,
    system_prompt=(
        "Egy precíz hálózati rendszergazda asszisztens vagy. "
        "Mindig használd a rendelkezésre álló eszközt a portok ellenőrzésére."
    ),
)


# 5. Aszinkron futtatás és közbenső események figyelése
async def main() -> None:
    print("--- LlamaIndex AgentWorkflow indítása (natív GoogleGenAI) ---")
    try:
        handler = workflow.run(user_msg="Milyen szolgáltatás fut az 53-as és a 80-as TCP porton?")

        async for event in handler.stream_events():
            if isinstance(event, ToolCall):
                print(f"[Esemény - Eszközhívás]: {event.tool_name} -> {event.tool_kwargs}")
            elif isinstance(event, ToolCallResult):
                print(f"[Esemény - Eredmény]: {event.tool_output}")

        response = await handler
        print("\nVégső válasz:\n", response)
    except Exception as exc:
        print(f"\nHiba történt a workflow futása közben: {exc}")


if __name__ == "__main__":
    asyncio.run(main())