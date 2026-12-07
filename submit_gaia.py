import os
import re
import time
import requests
from dotenv import load_dotenv

from final_project_gaia import normalize_answer, solve_gaia_question

load_dotenv()

API_URL = "https://agents-course-unit4-scoring.hf.space"
USERNAME = "Arpad-sys"
AGENT_CODE = "https://huggingface.co/spaces/Arpad-sys/gaia-agent/tree/main"


def clean_gaia_answer(raw_answer: str) -> str:
    text = str(raw_answer).strip()
    text = re.sub(r"(?i)^final\s*answer\s*:?\s*", "", text).strip()
    return normalize_answer(text)


def main() -> None:
    questions_resp = requests.get(f"{API_URL}/questions", timeout=20)
    questions_resp.raise_for_status()
    questions = questions_resp.json()

    answers_payload = []
    for idx, item in enumerate(questions, start=1):
        task_id = item.get("task_id")
        question = item.get("question", "")
        file_name = item.get("file_name")

        if not task_id or not question:
            continue

        full_question = question
        if file_name:
            os.makedirs("gaia_files", exist_ok=True)
            local_path = os.path.join("gaia_files", file_name)

            if not os.path.exists(local_path):
                file_resp = requests.get(f"{API_URL}/files/{task_id}", timeout=30)
                if file_resp.status_code == 200:
                    with open(local_path, "wb") as f:
                        f.write(file_resp.content)
                else:
                    print(
                        f"[{idx}/{len(questions)}] Figyelem: a csatolt fájl nem érhető el a szerveren "
                        f"(HTTP {file_resp.status_code}) -> {file_name}"
                    )

            if os.path.exists(local_path):
                full_question = (
                    f"{question}\n\n"
                    f"Kapcsolódó letöltött fájl elérési útja: {local_path}"
                )

        raw_ans = ""
        for retry in range(3):
            try:
                raw_ans = solve_gaia_question(full_question)
                break
            except Exception as exc:
                if any(code in str(exc) for code in ["429", "503", "502", "504", "UNAVAILABLE"]) and retry < 2:
                    print(f"[{idx}/{len(questions)}] Gemini 429 limit – 65 mp várakozás...")
                    time.sleep(65)
                else:
                    raw_ans = ""
                    print(f"[{idx}/{len(questions)}] Hiba: {exc}")
                    break

        cleaned_ans = clean_gaia_answer(raw_ans)
        answers_payload.append({"task_id": task_id, "submitted_answer": cleaned_ans})
        print(f"[{idx}/{len(questions)}] {task_id} -> {cleaned_ans}")
        time.sleep(10)

    payload = {
        "username": USERNAME,
        "agent_code": AGENT_CODE,
        "answers": answers_payload,
    }

    submit_resp = requests.post(f"{API_URL}/submit", json=payload, timeout=60)
    submit_resp.raise_for_status()
    result = submit_resp.json()

    print("\n--- Beküldési eredmény ---")
    print("User:", result.get("username"))
    print("Score:", result.get("score"))
    print("Correct:", result.get("correct_count"), "/", result.get("total_attempted"))
    print("Message:", result.get("message"))


if __name__ == "__main__":
    main()