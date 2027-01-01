import json
import sqlite3
from uuid import uuid4
from contextlib import closing

import streamlit as st

import handoff
import narration
import change_queue as queue

st.set_page_config(page_title="5G Optimizer Chat", layout="wide")
st.title("5G Optimizer")
handoff.setup()
queue.setup()
with closing(sqlite3.connect(handoff.DB)) as db, db:
    db.execute("""CREATE TABLE IF NOT EXISTS optimizer_chat (
        id INTEGER PRIMARY KEY, thread INTEGER NOT NULL, question TEXT NOT NULL, answer TEXT NOT NULL)""")

    if "opening_request_id" not in st.session_state:
        st.session_state.opening_request_id = db.execute(
            "SELECT COALESCE(MAX(id), 0) FROM requests"
        ).fetchone()[0]
        st.session_state.waiting_thread = -(uuid4().int % (2**62) + 1)


@st.fragment(run_every="3s")
def refresh_requests():
    handoff.process_next()
    narration.explain_next()
    rows = handoff.requests()
    if rows != st.session_state.get("inbox"):
        st.session_state.inbox = rows
        st.rerun()


refresh_requests()
rows = st.session_state.get("inbox", [])
by_id = {row[0]: row for row in rows}
with st.sidebar:
    choice = st.selectbox("Conversation", ["Incoming requests", "General chat", *by_id],
                          key="conversation_view",
                          format_func=lambda k: f"#{k} · {by_id[k][1]}" if k in by_id else k)
if choice == "Incoming requests":
    job = rows[0][0] if rows and rows[0][0] > st.session_state.opening_request_id else None
else:
    job = choice if choice in by_id else None
thread = job or (0 if choice == "General chat" else st.session_state.waiting_thread)
result = None
with closing(sqlite3.connect(handoff.DB)) as db:
    history = db.execute("SELECT question,answer FROM optimizer_chat WHERE thread=? ORDER BY id",
                         (thread,)).fetchall()
    evidence = db.execute("SELECT evidence FROM requests WHERE id=?", (job,)).fetchone()
if job:
    _, cell, result, _ = by_id[job]
    st.caption(f"Request #{job} · {cell}")
    with st.chat_message("assistant"):
        st.write(result or "I received the request. The recommendation is queued.")
        if result and ("Gemini explanation unavailable (" in result or "Add GEMINI_API_KEY" in result):
            if st.button("Retry Gemini explanation"):
                narration.retry_explanation(job)
                st.rerun()
        if result and result.startswith("Configuration or measurement error:"):
            if st.button("Retry after correcting data"):
                handoff.retry(job)
                st.rerun()
elif choice == "General chat":
    with st.chat_message("assistant"):
        st.write("Ask me about the optimisation rules, or send a cell from the Analyst to discuss its recommendation.")

offer = queue.proposal(job) if job else None
if offer:
    sent = any(c["request_id"] == job for c in queue.changes())
    if sent:
        st.info(f"Request #{job} is in the Implementer.")
    else:
        with st.chat_message("assistant"):
            st.write(f"Would you like me to send the change for **{cell}** to the Implementer? "
                     "Reply **yes** to forward it for approval.")


for question, answer in history:
    with st.chat_message("user"):
        st.write(question)
    with st.chat_message("assistant"):
        st.write(answer)

question = st.chat_input("Ask the Optimizer a question", key=f"input_{thread}")
if question:
    intent = " ".join(question.lower().replace(",", " ").strip(" .!?").split())
    if intent in {"send to implementer", "send to the implementer", "yes send it to implementer",
                  "yes send it to the implementer", "send it to implementer", "send it to the implementer",
                  "okay yes send it to implementer", "okay yes send it to the implementer"} or (offer and intent == "yes"):
        answer = queue.send(job)
        with closing(sqlite3.connect(handoff.DB)) as db, db:
            db.execute("INSERT INTO optimizer_chat(thread,question,answer) VALUES(?,?,?)", (thread, question, answer))
        st.rerun()
    with st.chat_message("user"):
        st.write(question)
    with st.chat_message("assistant"), st.spinner("Checking the evidence…"):
        try:
            context = {"saved_recommendation": result, "submitted_kpis": json.loads(evidence[0]) if evidence else None,
                       "current_rulebook": handoff.RULE_FILE.read_text(encoding="utf-8-sig"),
                       "recent_exchanges": history[-10:], "question": question}
            answer = narration.ask_gemini(json.dumps(context),
                       "Answer the user's latest question as the 5G Optimizer. Use the supplied "
                       "evidence for case-specific claims. Distinguish the stored decision from the "
                       "current rulebook. Identify missing evidence. No network changes have been applied.")
        except Exception as exc:
            st.error(f"Could not get a Gemini reply ({type(exc).__name__}). Check the .env key and quota, then ask again.")
        else:
            with closing(sqlite3.connect(handoff.DB)) as db, db:
                db.execute("INSERT INTO optimizer_chat(thread,question,answer) VALUES(?,?,?)", (thread,question,answer))
            st.write(answer)
