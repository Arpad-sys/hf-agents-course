import base64
import mimetypes
import os
import random
import re
import time
from html import unescape
from html.parser import HTMLParser

import requests
from ddgs import DDGS
from dotenv import load_dotenv
from smolagents import CodeAgent, OpenAIModel, tool

load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")
if not api_key:
    raise RuntimeError("Hiányzik a GEMINI_API_KEY a .env fájlból vagy a környezetből.")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
GAIA_FILES_DIR = os.path.abspath(os.path.join(BASE_DIR, "gaia_files"))
GEMINI_MODEL_NAME = "gemini-flash-lite-latest"

model = OpenAIModel(
    model_id=GEMINI_MODEL_NAME,
    api_base="https://generativelanguage.googleapis.com/v1beta/openai/",
    api_key=api_key,
    client_kwargs={"max_retries": 0},
)
if hasattr(model, "retryer") and hasattr(model.retryer, "max_attempts"):
    model.retryer.max_attempts = 1

# ============================================================
# WIKIPEDIA REQUEST & HTML TABLE PARSER CONFIGURATION
# ============================================================

WIKIPEDIA_API_URL = "https://en.wikipedia.org/w/api.php"

WIKIPEDIA_HEADERS = {
    "User-Agent": (
        "GAIA-Agent-Arpad-sys/1.0 "
        "(https://huggingface.co/Arpad-sys)"
    )
}

WIKIPEDIA_MAX_RETRIES = 4
WIKIPEDIA_REQUEST_DELAY = 0.8

_last_wikipedia_request = 0.0


class _WikiHTMLTextExtractor(HTMLParser):
    """Kivonja a szöveget és megőrzi a táblázatokat (|) és listákat (-) a Wikipédia HTML-ből."""

    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []
        self._skip_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in {"style", "script", "sup"}:
            self._skip_depth += 1
        elif tag in {"tr", "p", "div", "h1", "h2", "h3", "h4", "br"}:
            self.parts.append("\n")
        elif tag == "li":
            self.parts.append("\n- ")
        elif tag in {"td", "th"}:
            self.parts.append(" | ")

    def handle_endtag(self, tag: str) -> None:
        if tag in {"style", "script", "sup"} and self._skip_depth > 0:
            self._skip_depth -= 1

    def handle_data(self, data: str) -> None:
        if self._skip_depth == 0:
            self.parts.append(data)

    def get_text(self) -> str:
        raw = unescape("".join(self.parts))
        lines = [" ".join(line.split()) for line in raw.splitlines()]
        cleaned = [line for line in lines if line and line != "|"]
        return "\n".join(cleaned)


# ============================================================
# FILE & GEMINI MULTIMODAL HELPERS
# ============================================================

def _resolve_gaia_file(file_name: str) -> str:
    """Biztonságosan felold egy fájlt kizárólag a gaia_files mappán belül."""
    safe_name = os.path.basename(str(file_name).strip())
    if not safe_name:
        raise ValueError("Érvénytelen fájlnév.")
    candidate_path = os.path.abspath(os.path.join(GAIA_FILES_DIR, safe_name))
    if not candidate_path.startswith(GAIA_FILES_DIR + os.sep):
        raise PermissionError("Hozzáférés megtagadva: a fájl a gaia_files mappán kívülre mutat.")
    if not os.path.isfile(candidate_path):
        raise FileNotFoundError(f"A fájl nem található: {safe_name}")
    with open(candidate_path, "rb") as f:
        head = f.read(64)
    if head.startswith(b'{"detail":"No file path associated'):
        raise RuntimeError(
            f"A csatolt fájl ({safe_name}) jelenleg nem érhető el a szerveren (No file path associated)."
        )
    return candidate_path


def _ask_gemini_with_file(file_path: str, prompt_text: str) -> str:
    """Fájlt (kép vagy hang) küld a Gemini API-nak és visszaadja a szöveges választ."""
    mime_type, _ = mimetypes.guess_type(file_path)
    if not mime_type:
        ext = os.path.splitext(file_path)[1].lower()
        mime_map = {
            ".png": "image/png",
            ".jpg": "image/jpeg",
            ".jpeg": "image/jpeg",
            ".mp3": "audio/mpeg",
            ".wav": "audio/wav",
        }
        mime_type = mime_map.get(ext, "application/octet-stream")

    with open(file_path, "rb") as f:
        encoded_data = base64.b64encode(f.read()).decode("utf-8")

    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{GEMINI_MODEL_NAME}:generateContent"
    )
    headers = {
        "x-goog-api-key": api_key,
        "Content-Type": "application/json",
    }
    payload = {
        "contents": [
            {
                "parts": [
                    {"text": prompt_text},
                    {
                        "inline_data": {
                            "mime_type": mime_type,
                            "data": encoded_data,
                        }
                    },
                ]
            }
        ]
    }
    resp = requests.post(url, headers=headers, json=payload, timeout=60)
    if not resp.ok:
        raise RuntimeError(f"Gemini API hiba ({resp.status_code}): {resp.text}")
    data = resp.json()

    candidates = data.get("candidates", [])
    if not candidates:
        return ""
    parts = candidates[0].get("content", {}).get("parts", [])
    return "\n".join(p.get("text", "") for p in parts if "text" in p).strip()


# ============================================================
# RESILIENT WIKIPEDIA REQUEST HELPER
# ============================================================

def _wikipedia_request(params: dict) -> dict:
    """Send a resilient Wikipedia API request with rate-limit handling."""
    global _last_wikipedia_request

    for attempt in range(WIKIPEDIA_MAX_RETRIES + 1):
        elapsed = time.monotonic() - _last_wikipedia_request
        if elapsed < WIKIPEDIA_REQUEST_DELAY:
            time.sleep(WIKIPEDIA_REQUEST_DELAY - elapsed)

        try:
            response = requests.get(
                WIKIPEDIA_API_URL,
                params=params,
                headers=WIKIPEDIA_HEADERS,
                timeout=30,
            )
            _last_wikipedia_request = time.monotonic()
        except requests.RequestException:
            if attempt >= WIKIPEDIA_MAX_RETRIES:
                raise
            wait_time = min(3 * (2 ** attempt), 20)
            time.sleep(wait_time + random.uniform(0, 0.5))
            continue

        if response.status_code == 429 or response.status_code >= 500:
            if attempt >= WIKIPEDIA_MAX_RETRIES:
                response.raise_for_status()

            retry_after = response.headers.get("Retry-After")
            if retry_after:
                try:
                    wait_time = float(retry_after)
                except ValueError:
                    wait_time = min(3 * (2 ** attempt), 20)
            else:
                wait_time = min(3 * (2 ** attempt), 20)

            time.sleep(wait_time + random.uniform(0, 0.5))
            continue

        response.raise_for_status()
        return response.json()

    raise RuntimeError("Wikipedia API request failed after maximum retries.")


# ============================================================
# TOOLS
# ============================================================

@tool
def normalize_answer(text: str) -> str:
    """Eltávolítja a felesleges szóközöket és sortöréseket egy rövid, tényalapú válaszból.

    Args:
        text: A tisztítandó rövid válaszszöveg.
    """
    return " ".join(str(text).strip().split())


@tool
def search_wikipedia(query: str) -> str:
    """
    Searches English Wikipedia and returns up to five
    candidate article titles and short snippets.

    Args:
        query: Search phrase or article title.
    """
    clean_query = str(query).strip()
    if not clean_query:
        return "Empty search query."

    search_params = {
        "action": "query",
        "list": "search",
        "srsearch": clean_query,
        "srlimit": 5,
        "srprop": "snippet",
        "format": "json",
    }

    try:
        data = _wikipedia_request(search_params)
        hits = data.get("query", {}).get("search", [])
        if not hits:
            return f"No Wikipedia results found for: {clean_query}"

        results = []
        for index, hit in enumerate(hits, start=1):
            title = hit.get("title", "")
            snippet = hit.get("snippet", "")
            snippet = re.sub(r"<[^>]+>", "", snippet)
            snippet = unescape(snippet)
            results.append(f"{index}. Title: {title}\n   Snippet: {snippet}")

        return "\n\n".join(results)

    except requests.RequestException as exc:
        return f"Wikipedia search failed: {exc}"
    except Exception as exc:
        return f"Unexpected Wikipedia search error: {exc}"


@tool
def get_wikipedia_article(title: str) -> str:
    """
    Retrieves the Wikipedia article content (including tables and lists) for a
    specific article title.

    Args:
        title: Exact Wikipedia article title returned by search_wikipedia.
    """
    clean_title = str(title).strip()
    if not clean_title:
        return "Empty Wikipedia article title."

    parse_params = {
        "action": "parse",
        "page": clean_title,
        "prop": "text",
        "redirects": 1,
        "format": "json",
    }

    try:
        data = _wikipedia_request(parse_params)
        if "error" in data:
            return f"Wikipedia article not found: {clean_title}"

        parsed = data.get("parse", {})
        article_title = parsed.get("title", clean_title)
        html_content = parsed.get("text", {}).get("*", "")
        if not html_content:
            return f"No article content available for: {article_title}"

        parser = _WikiHTMLTextExtractor()
        parser.feed(html_content)
        text_content = parser.get_text()

        # Levágjuk a References szakasztól kezdődő felesleges lábjegyzeteket
        ref_idx = text_content.find("\nReferences\n")
        if ref_idx != -1:
            text_content = text_content[:ref_idx]

        return f"=== {article_title} ===\n\n{text_content[:24000]}"

    except requests.RequestException as exc:
        return f"Wikipedia article retrieval failed: {exc}"
    except Exception as exc:
        return f"Unexpected Wikipedia article error: {exc}"


@tool
def web_search(query: str) -> str:
    """Searches the web for general facts, statistics, articles, and non-Wikipedia sources.

    Args:
        query: Search keywords or question phrase.
    """
    clean_query = str(query).strip()
    if not clean_query:
        return "Empty web search query."

    time.sleep(1.0)
    try:
        with DDGS() as ddgs:
            hits = list(ddgs.text(clean_query, max_results=5))
        if not hits:
            return f"No web results found for: {clean_query}"

        formatted = []
        for i, item in enumerate(hits, start=1):
            title = item.get("title", "")
            href = item.get("href", "")
            body = item.get("body", "")
            formatted.append(f"{i}. {title}\n   URL: {href}\n   Snippet: {body}")
        return "\n\n".join(formatted)
    except Exception as exc:
        return f"Web search failed: {exc}"


@tool
def read_py_file(file_name: str) -> str:
    """Beolvassa egy gaia_files mappában lévő .py fájl forráskódját.

    Args:
        file_name: A fájl neve (vagy elérési útja a gaia_files mappában).
    """
    path = _resolve_gaia_file(file_name)
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        return f.read()


@tool
def read_excel_file(file_name: str) -> str:
    """Beolvassa egy gaia_files mappában lévő .xlsx táblázat munkalapjait és sorait.

    Args:
        file_name: A fájl neve (vagy elérési útja a gaia_files mappában).
    """
    import openpyxl

    path = _resolve_gaia_file(file_name)
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    output_lines = []
    for sheet_name in wb.sheetnames:
        output_lines.append(f"=== Sheet: {sheet_name} ===")
        ws = wb[sheet_name]
        for row in ws.iter_rows(values_only=True):
            if any(cell is not None for cell in row):
                output_lines.append(" | ".join("" if cell is None else str(cell) for cell in row))
    wb.close()
    return "\n".join(output_lines)


@tool
def analyze_image_file(file_name: str, instruction: str) -> str:
    """Képfájlt (.png, .jpg) elemez a gaia_files mappából a megadott utasítás alapján.

    Args:
        file_name: A képfájl neve a gaia_files mappában.
        instruction: Mit kell kiolvasni vagy elemezni a képen.
    """
    path = _resolve_gaia_file(file_name)
    return _ask_gemini_with_file(path, instruction)


@tool
def transcribe_audio_file(file_name: str) -> str:
    """Hangfájlt (.mp3, .wav) ír le szöveggé a gaia_files mappából.

    Args:
        file_name: A hangfájl neve a gaia_files mappában.
    """
    path = _resolve_gaia_file(file_name)
    prompt = (
        "Transcribe this audio recording accurately in English. "
        "Include all spoken words, numbers, page numbers, and ingredients clearly."
    )
    return _ask_gemini_with_file(path, prompt)


# ============================================================
# GAIA AGENT CONFIGURATION & SOLVER
# ============================================================

gaia_agent = CodeAgent(
    tools=[
        normalize_answer,
        search_wikipedia,
        get_wikipedia_article,
        web_search,
        read_py_file,
        read_excel_file,
        analyze_image_file,
        transcribe_audio_file,
    ],
    model=model,
    max_steps=6,
    additional_authorized_imports=[],
)


def solve_gaia_question(question: str) -> str:
    prompt = (
        "Answer the following question accurately, briefly, and factually. "
        "Avoid unnecessary explanations. Return only the precise answer.\n\n"
        "IMPORTANT RULES:\n"
        "1. Always write valid Python code inside the <code>...</code> block and return the final answer "
        "using final_answer(...).\n"
        "2. NEVER import os, glob, urllib, requests, pathlib or sys. Never call open(), dir() or globals().\n"
        "3. For factual, Wikipedia, sports, historical, biographical, discography, award, and similar "
        "questions, use Wikipedia tools.\n"
        "4. WIKIPEDIA TWO-STEP WORKFLOW:\n"
        "   a. First call search_wikipedia(query=...) to find candidate articles.\n"
        "   b. Identify the most relevant exact article title from the results.\n"
        "   c. Call get_wikipedia_article(title=...) using that exact title.\n"
        "   d. Base your answer on the retrieved article content (which includes tables and lists).\n"
        "   e. Do not repeatedly search for the same title unnecessarily.\n"
        "   f. If Wikipedia does not contain the answer or the question requires external web sources, "
        "statistics, or articles, call web_search(query=...).\n"
        "5. If the question contains an attached file (gaia_files/...), call the appropriate file tool: "
        "read_py_file, read_excel_file, analyze_image_file, or transcribe_audio_file.\n"
        "6. If a file returns 'No file path associated', do not retry with alternative filenames or attempt "
        "directory listing. Answer using the question and available information.\n"
        "7. Do not invent facts. If the available information is insufficient, provide the most accurate answer "
        "possible.\n\n"
        f"Question: {question}"
    )
    return str(gaia_agent.run(prompt)).strip()