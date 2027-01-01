"""Chat commands for the local DL workflow. Other prompts go to the existing Gemini chat."""
import json
import re
from uuid import uuid4

import pandas as pd
import streamlit as st

import handoff
import narration


def reply(prompt, answer):
    st.session_state.messages.extend([
        {"role": "user", "content": prompt, "local_only": True},
        {"role": "assistant", "content": answer, "local_only": True},
    ])
    st.rerun()


def command(prompt, files, system_instruction):
    state = st.session_state
    if "chat_id" not in state:
        state.chat_id = uuid4().hex
    text = prompt.lower().strip().rstrip(".?!")
    if text in {"check dl congestion", "run demo", "which cells have dl congestion"}:
        # Clear a previous result before validating a replacement upload.
        previous = state.pop("snapshot", None)
        try:
            if len(files) > 1:
                raise ValueError("Choose one KPI file.")
            if files:
                f = files[0]
                frame = pd.read_csv(f) if f.name.lower().endswith(".csv") else pd.read_excel(f)
                if len(frame) > 1000:
                    raise ValueError("Maximum 1,000 KPI rows.")
                rows = frame.fillna("").to_dict("records")
                source = f.name
            elif previous and text != "run demo":
                rows = None
                source = "current KPI window"
            else:
                rows = handoff.csv_rows(handoff.DATA / "kpis.csv")
                source = "bundled synthetic data"
            snapshot = previous if rows is None else handoff.analyse(rows)
        except (ValueError, KeyError, TypeError, OSError) as exc:
            reply(prompt, f"Could not analyse the window: {exc}. See data/kpis.csv for the format.")
        state.snapshot = snapshot
        hits = handoff.findings(snapshot)
        details = [f"**{c}**: {snapshot['loads'][c]}% DL PRB" for c in hits]
        rule = ("DL PRB >80% in the supplied snapshot (suspected congestion)."
                if len(snapshot["times"]) < 2 else "DL PRB >80% in all three intervals.")
        screening = (f"DL congestion screening · {source} · {handoff.window_description(snapshot)}. "
                     f"Demo rule: {rule}\n\n" + ("\n\n".join(details) if hits else "No cells met the rule."))
        evidence = json.dumps({"rule": rule, "KPI_window": snapshot, "flagged_cells": hits})
        with st.spinner("Asking Gemini to interpret the KPI evidence…"):
            try:
                interpretation = narration.ask_gemini(
                    evidence,
                    system_instruction + "\nInterpret this validated screening in up to four sentences. "
                    "Compare flagged cells by measured load and suggest which to investigate first, "
                    "giving numerical evidence. If none qualify, say so. One snapshot cannot establish "
                    "persistence. The screening alone does not prove user impact. Apply saved knowledge "
                    "only where supported. Do not invent metrics, neighbours or configuration settings."
                )
                assessment = "**Gemini assessment**\n\n" + interpretation
            except Exception as exc:
                assessment = (f"Gemini assessment unavailable ({type(exc).__name__}). "
                              "Check the API key, quota and connection, then repeat the congestion check.")
        answer = screening + "\n\n" + assessment
        if hits:
            answer += "\n\nType `Send CELL to the optimizer` with a listed cell ID."
        state.messages.extend([
            {"role": "user", "display": prompt, "content": prompt + "\nScreening evidence: " + evidence},
            {"role": "assistant", "content": answer},
        ])
        st.rerun()

    dispatch = re.fullmatch(r"(?:can you )?send (?:cell )?([\w.-]+) to (?:the )?(?:optimizer(?: agent)?|agent (?:2|two|number two))", text)
    lookup = re.fullmatch(r"(?:optimizer result(?: for)?|what did the optimizer recommend for) ([\w.-]+)", text)
    latest = text in {"any update", "any updates", "any update from the optimizer", "optimizer update"}
    if not (dispatch or lookup or latest):
        return
    if files:
        reply(prompt, "First attach the KPI file with “Check DL congestion”, then send the cell.")
    if dispatch:
        snapshot = state.get("snapshot")
        if snapshot is None:
            reply(prompt, "Run “Check DL congestion” first to create a finding with measured evidence.")
        cell = dispatch[1].upper()
        if cell in {"IT", "THIS"}:
            hits = handoff.findings(snapshot)
            if len(hits) != 1:
                reply(prompt, "Specify the cell ID from the congestion results.")
            cell = hits[0]
        try:
            job = handoff.submit(state.chat_id, cell, snapshot)
        except ValueError as exc:
            reply(prompt, str(exc))
        reply(prompt, f"Request #{job} for {cell} is in the Optimizer inbox. "
              f"Type “Optimizer result for {cell}” to check its status.")
    cell = lookup[1].upper() if lookup else None
    rows = handoff.requests(state.chat_id, cell)
    if not rows:
        reply(prompt, "No matching optimizer request in this chat.")
    job, cell, result, _ = rows[0]
    reply(prompt, f"Request #{job} · {cell}\n\n" + (result or "Queued. Open the Optimizer tab to process it."))
