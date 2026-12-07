import os
import re
from dotenv import load_dotenv
from rank_bm25 import BM25Okapi
from smolagents import CodeAgent, OpenAIServerModel, tool

# 1. Környezeti változók biztonságos betöltése (.env)
load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")
if not api_key:
    raise RuntimeError("Hiányzik a GEMINI_API_KEY a .env fájlból vagy a környezetből.")

model = OpenAIServerModel(
    model_id="gemini-flash-lite-latest",
    api_base="https://generativelanguage.googleapis.com/v1beta/openai/",
    api_key=api_key,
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

# Külső security_runbook.md betöltése MÉG AZ INDEXELÉS ELŐTT
runbook_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "security_runbook.md")
if os.path.exists(runbook_path):
    with open(runbook_path, "r", encoding="utf-8") as f:
        sections = f.read().split("## ")
    for section in sections[1:]:
        lines = section.strip().splitlines()
        if not lines:
            continue
        header = lines[0].strip()
        body = " ".join(line.strip() for line in lines[1:] if line.strip())
        doc_id = header.split(":", 1)[0].strip()
        title = header.split(":", 1)[1].strip() if ":" in header else header
        SECURITY_DOCS.append({
            "id": doc_id,
            "title": title,
            "content": body,
        })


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
    for idx in ranked_indices:
        doc = SECURITY_DOCS[idx]
        full_text = f"{doc['id']} {doc['title']} {doc['content']}".lower()
        word_match = any(tok in full_text for tok in tokenized_query if len(tok) >= 2)
        if scores[idx] > 0 or word_match:
            results.append(f"[{doc['id']}] {doc['title']}: {doc['content']} (BM25: {scores[idx]:.2f})")

    if not results:
        return "Nincs találat a tudásbázisban a megadott kulcsszavakra. Próbálj más műszaki kifejezést!"
    return "\n\n".join(results[:3])


# 4. Agentic RAG ágens példányosítása (szigorú lépés- és importkorláttal)
rag_agent = CodeAgent(
    tools=[search_security_kb],
    model=model,
    max_steps=6,
    additional_authorized_imports=[],
)

if __name__ == "__main__":
    print("--- Unit 3: Agentic RAG ágens indítása ---")
    print(f"Betöltött dokumentumok száma: {len(SECURITY_DOCS)} -> {[d['id'] for d in SECURITY_DOCS]}")
    question = (
        "Mit ír elő a belső runbook a külső DNS-megkerülés tiltására, "
        "és mit kell tenni kritikus rendszerváltoztatások előtt a mentések/pillanatképek terén?"
    )
    try:
        answer = rag_agent.run(question)
        print("\nÁgens válasza a tudásbázis alapján:\n", answer)
    except Exception as exc:
        print(f"\nHiba történt az Agentic RAG futása közben: {exc}")