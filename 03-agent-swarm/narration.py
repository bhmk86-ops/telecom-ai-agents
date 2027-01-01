"""Generate and cache an explanation of a saved engineering decision."""
import os
import time
from contextlib import closing
import sqlite3
from uuid import uuid4

import handoff


def ask_gemini(contents, instruction):
    from dotenv import dotenv_values
    from google import genai
    from google.genai import types

    settings = dotenv_values(handoff.ROOT / ".env")
    key = (settings.get("GEMINI_API_KEY") or os.getenv("GEMINI_API_KEY")
           or settings.get("GOOGLE_API_KEY") or os.getenv("GOOGLE_API_KEY"))
    if not key:
        raise ValueError("Add GEMINI_API_KEY to the project .env file and retry.")
    with genai.Client(api_key=key, http_options=types.HttpOptions(timeout=45000)) as client:
        response = client.models.generate_content(
            model="gemini-3.1-flash-lite",
            contents=contents,
            config={"system_instruction": instruction},
        )
    if not response.text or not response.text.strip():
        raise RuntimeError("Empty Gemini response")
    return response.text.strip()


def generate(decision, focus):
    return ask_gemini(decision, "Explain this saved rule decision for a RAN engineer in up to "
                      "four sentences using only supplied evidence. Preserve the action and "
                      "parameter direction. No change has been executed. Explanation focus: " + focus)


def explain_next(generate_text=generate):
    token = uuid4().hex
    now = time.time()
    with closing(sqlite3.connect(handoff.DB)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("""SELECT e.job, r.result, e.focus FROM explanations e
            JOIN requests r ON r.id=e.job WHERE e.body IS NULL AND e.error IS NULL
            AND e.lease_until < ? ORDER BY e.job LIMIT 1""", (now,)).fetchone()
        if not row:
            return
        job, decision, focus = row
        db.execute("UPDATE explanations SET token=?,lease_until=? WHERE job=?",
                   (token, now + 300, job))
    body = error = None
    try:
        body = generate_text(decision, focus)
    except Exception as exc:
        error = ("Add GEMINI_API_KEY to the project .env file and retry." if
                 isinstance(exc, ValueError) and "GEMINI_API_KEY" in str(exc) else
                 f"Gemini explanation unavailable ({type(exc).__name__}). Check the key, quota and connection, then retry.")
    with closing(sqlite3.connect(handoff.DB)) as db, db:
        db.execute("UPDATE explanations SET body=?,error=?,token=NULL,lease_until=0 WHERE job=? AND token=?",
                   (body, error, job, token))


def retry_explanation(job):
    with closing(sqlite3.connect(handoff.DB)) as db, db:
        db.execute("UPDATE explanations SET error=NULL WHERE job=? AND error IS NOT NULL", (job,))
