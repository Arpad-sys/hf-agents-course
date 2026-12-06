import os
import re
from dotenv import load_dotenv
from rank_bm25 import BM25Okapi
from smolagents import CodeAgent, OpenAIServerModel, tool

# 1. Környezeti változók biztonságos betöltése (.env)
load_dotenv()

model = OpenAIServerModel(
    model_id="gemini-flash-lite-latest",
    api_base="https://generativelanguage.googleapis.com/v1beta/openai/",
    api_key=os.getenv("GEMINI_API_KEY"),
)

# 2. Helyi hálózati és kiberbiztonsági tudásbázis (dokumentumok)
SECURITY_DOCS = [
    {
        "id": "POLICY-SSH-01",
        "title": "SSH Távoli Elérés Szabályzat",
        "content": (
            "Linux szervereken az SSH (TCP 22) elérésnél kötelező az ed25519 típusú kulcsalapú "
            "hitelesítés használata. A jelszavas belépést (PasswordAuthentication no) és a "
            "közvetlen root bejelentkezést (PermitRootLogin no) az /etc/ssh/sshd_config fájlban tiltani kell."
        ),
    },
    {
        "id": "POLICY-FW-02",
        "title": "UFW Tűzfal Alapelvek",
        "content": (
            "Minden Ubuntu és Debian munkaállomáson az UFW tűzfalat default-deny bejövő (ufw default deny incoming) "
            "és default-allow kimenő irányelvvel kell üzemeltetni. Csak a kifejezetten engedélyezett "
            "szolgáltatások portjai nyithatók meg."
        ),
    },
    {
        "id": "POLICY-VLAN-03",
        "title": "Hálózati Szegmentáció és Vendég Wi-Fi",
        "content": (
            "Az IoT eszközöket és a vendég klienseket külön VLAN-ba (VLAN 20 - Guest/IoT) kell szeparálni "
            "a belső adminisztrációs hálózattól (VLAN 10 - Management). A VLAN 20-ból tilos a közvetlen "
            "forgalom kezdeményezése a VLAN 10 felé."
        ),
    },
    {
        "id": "POLICY-PRIV-04",
        "title": "Metaadat-eltávolítás és Titokkezelés",
        "content": (
            "Nyilvános felületekre történő képfeltöltés előtt az EXIF metaadatokat az exiftool -all= "
            "paranccsal el kell távolítani. A jelszavakat és API-kulcsokat Bitwarden széfben, valamint "
            "Git-ből kizárt .env fájlban kell tárolni."
        ),
    },
]

def tokenize(text: str) -> list[str]:
    return re.findall(r"\w+", text.lower())

corpus = [tokenize(f"{doc['title']} {doc['content']}") for doc in SECURITY_DOCS]
bm25 = BM25Okapi(corpus)

# 3. Agentic RAG keresőeszköz (@tool)
@tool
def search_security_kb(query: str) -> str:
    """Kulcsszó- és relevanciaalapú (BM25) keresést végez a belső hálózati és kiberbiztonsági szabályzatokban.

    Args:
        query: A keresett műszaki kifejezések (pl. 'SSH kulcs hitelesítés', 'UFW tűzfal', 'VLAN szegmentáció').
    """
    tokenized_query = tokenize(query)
    scores = bm25.get_scores(tokenized_query)
    ranked_indices = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)

    results = []
    for idx in ranked_indices[:2]:
        if scores[idx] > 0:
            doc = SECURITY_DOCS[idx]
            results.append(f"[{doc['id']}] {doc['title']}: {doc['content']}")

    if not results:
        return "Nincs találat a tudásbázisban a megadott kulcsszavakra. Próbálj más műszaki kifejezést!"
    return "\n\n".join(results)

# 4. Agentic RAG ágens példányosítása (szigorú lépés- és importkorláttal)
rag_agent = CodeAgent(
    tools=[search_security_kb],
    model=model,
    max_steps=6,
    additional_authorized_imports=[],
)

if __name__ == "__main__":
    print("--- Unit 3: Agentic RAG ágens indítása ---")
    question = (
        "A belső szabályzatunk szerint milyen titkosítási típust kell használni SSH-hoz, "
        "és milyen alapértelmezett bejövő irányelvet ír elő az UFW tűzfalra?"
    )
    answer = rag_agent.run(question)
    print("\nÁgens válasza a tudásbázis alapján:\n", answer)