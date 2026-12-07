# Hugging Face AI Agents Course – Portfolio (`Arpad-sys`)

Ez a repó a **Hugging Face AI Agents Course** (Unit 0–4) során megépített AI-ágens architektúrákat, eszközintegrációkat és a **GAIA benchmark** záróprojekt megoldását tartalmazza.

## Eredmények és élő demók
- **GAIA Benchmark (Unit 4 Evaluation):** **35.0% (`7 / 20` helyes válasz)** – hivatalos ranglistán rögzítve (`Arpad-sys`)
- **Hugging Face profil:** [huggingface.co/Arpad-sys](https://huggingface.co/Arpad-sys)
- **Unit 4 GAIA Agent Space (kódrepó):** [huggingface.co/spaces/Arpad-sys/gaia-agent](https://huggingface.co/spaces/Arpad-sys/gaia-agent)
- **Unit 1 First Network Agent (élő demó):** [huggingface.co/spaces/Arpad-sys/First_Network_Agent](https://huggingface.co/spaces/Arpad-sys/First_Network_Agent)

## Főbb modulok és architektúra
- **`final_project_gaia.py` & `submit_gaia.py`:** `smolagents` `CodeAgent` alapú autonóm ágens kétlépcsős, *rate-limit* (`429`/`503`) védett Wikipédia-lekérdezővel, DuckDuckGo webkeresővel (`ddgs`), valamint biztonságos fájlfeldolgozó modulokkal (`.py`, `.xlsx`, képelemzés és hangátírás).
- **`first_agent.py` & `tool_calling_agent.py`:** Alapvető ReAct ciklusok és egyedi `@tool` függvényhívások.
- **`agentic_rag.py`:** Tudásbázis-alapú visszakereséssel kombinált ágensmunkafolyamat.
- **`multi_agent.py`:** Többágenses feladatdelegálás (*Manager Agent -> Managed Agents*).
- **`llamaindex_agent.py` & `langgraph_agent.py`:** Alternatív ágens-keretrendszerek gyakorlati implementációi.
- **`security_runbook.md`:** Biztonsági és izolációs irányelvek a kódvégrehajtó ágensekhez.

## Tanúsítványok

### Certificate of Excellence (Teljes kurzus és GAIA záróprojekt)
![Certificate of Excellence](certificates/certificate_of_excellence.webp)

### Certificate of Fundamentals (Unit 0–2)
![Certificate of Fundamentals](certificates/certificate_of_fundamentals.png)
