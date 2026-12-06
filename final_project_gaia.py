import os
from dotenv import load_dotenv
from smolagents import CodeAgent, OpenAIServerModel, tool

# 1. Környezeti változók biztonságos betöltése (.env)
load_dotenv()

model = OpenAIServerModel(
    model_id="gemini-flash-lite-latest",
    api_base="https://generativelanguage.googleapis.com/v1beta/openai/",
    api_key=os.getenv("GEMINI_API_KEY"),
)

# 2. Determinisztikus segédeszköz (@tool) szöveg- és számellenőrzéshez
@tool
def normalize_answer(text: str) -> str:
    """Eltávolítja a felesleges szóközöket és sortöréseket egy rövid, tényalapú válaszból.

    Args:
        text: A tisztítandó rövid válaszszöveg.
    """
    return " ".join(text.strip().split())

# 3. GAIA-stílusú precíz ágens (szigorú lépés- és importkorláttal)
gaia_agent = CodeAgent(
    tools=[normalize_answer],
    model=model,
    max_steps=5,
    additional_authorized_imports=[],
)

def solve_gaia_question(question: str) -> str:
    prompt = (
        "Válaszolj pontosan, röviden és tényalapon az alábbi kérdésre. "
        "Ne adj felesleges körítést vagy magyarázatot, csak a pontos választ.\n\n"
        f"Kérdés: {question}"
    )
    return str(gaia_agent.run(prompt)).strip()

if __name__ == "__main__":
    print("--- Unit 4: GAIA-stílusú ágens tesztelése ---")
    sample_q = (
        "Hány bit hosszú az Ed25519 nyilvános kulcs az OpenSSH-ban? "
        "Csak a számot add meg."
    )
    print("Válasz:", solve_gaia_question(sample_q))