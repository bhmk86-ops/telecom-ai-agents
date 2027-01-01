"""Durable, local-only handoff for the A5 implementation simulator."""
import re
import sqlite3
import time
from contextlib import closing

import handoff

STAGE_SECONDS = 3
TOTAL_SECONDS = 3 * STAGE_SECONDS


def setup():
    with closing(sqlite3.connect(handoff.DB)) as db, db:
        db.execute("""CREATE TABLE IF NOT EXISTS simulated_changes (
            request_id INTEGER PRIMARY KEY, cell TEXT NOT NULL, old REAL NOT NULL,
            new REAL NOT NULL, conditional INTEGER NOT NULL,
            approved REAL, complete INTEGER NOT NULL DEFAULT 0)""")


def proposal(job):
    # Read only the saved rule-engine result, never a Gemini explanation or chat message.
    with closing(sqlite3.connect(handoff.DB)) as db:
        row = db.execute("SELECT cell,result FROM requests WHERE id=?", (job,)).fetchone()
    if not row or not row[1]:
        return None
    cell, result = row
    name = re.escape(cell)
    number = r"(-?\d+(?:\.\d+)?)"
    conditional = result.startswith(f"Conditional A5 trial for {cell}:")
    if conditional:
        pattern = rf"^Conditional A5 trial for {name}: if its serving A5 threshold 1 is {number} dBm, trial {number} dBm"
    elif result.startswith(f"Recommended trial for {cell}:"):
        pattern = rf"^Recommended trial for {name}: raise serving A5 threshold 1 from {number} to {number} dBm"
    elif f"\n\nTrial candidate: {cell} → " in result:
        pattern = rf"\n\nTrial candidate: {name} → [^\n]*?Raise serving A5 threshold 1 from {number} to {number} dBm"
    else:
        return None
    match = re.search(pattern, result)
    if match:
        old, new = map(float, match.groups())
        if -156 <= old < new <= -31:
            return cell, old, new, conditional
    return None


def send(job):
    change = proposal(job)
    if not change:
        return "This request has no A5 trial to forward."
    with closing(sqlite3.connect(handoff.DB)) as db, db:
        db.execute("INSERT OR IGNORE INTO simulated_changes(request_id,cell,old,new,conditional) "
                   "VALUES(?,?,?,?,?)", (job, *change))
    return f"Request #{job} for {change[0]} was sent to the Implementer. Open port 8504 to review it."


def changes():
    with closing(sqlite3.connect(handoff.DB)) as db, db:
        db.row_factory = sqlite3.Row
        db.execute("UPDATE simulated_changes SET complete=1 WHERE complete=0 AND approved<=?",
                   (time.time()-TOTAL_SECONDS,))
        return [dict(row) for row in db.execute("SELECT * FROM simulated_changes ORDER BY rowid DESC")]


def approve(job):
    with closing(sqlite3.connect(handoff.DB)) as db, db:
        db.execute("UPDATE simulated_changes SET approved=? WHERE request_id=? AND approved IS NULL",
                   (time.time(), job))


def stage(change):
    if change["complete"]:
        return "success"
    if change["approved"] is None:
        return "waiting"
    elapsed = time.time() - change["approved"]
    if elapsed < STAGE_SECONDS:
        return "Preparing the script…"
    if elapsed < 2 * STAGE_SECONDS:
        return f"Accessing node {change['cell']}…"
    return "Running the script…"
