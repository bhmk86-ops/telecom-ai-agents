"""Local analyst and optimizer tools for the DL offload demonstration."""
import configparser
import csv
import json
import math
import sqlite3
from contextlib import closing
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DB = ROOT / "knowledge1.db"
DATA = ROOT / "data"
SOURCE_LIMIT = 80
RULE_FILE = ROOT / "optimizer_rules.txt"


def read_policy():
    config = configparser.ConfigParser(interpolation=None)
    with RULE_FILE.open(encoding="utf-8-sig") as stream:
        config.read_file(stream)
    rule = config["DL congestion"]
    fields = {"max_target_prb_pct", "serving_threshold1_current_dbm",
              "serving_threshold1_trial_dbm", "trial_note", "hold_note", "explanation_focus"}
    if set(rule) != fields or not all(rule[k].strip() for k in fields):
        raise ValueError("Check the required fields in [DL congestion] in optimizer_rules.txt.")
    before = number(rule["serving_threshold1_current_dbm"], -156, -31)
    after = number(rule["serving_threshold1_trial_dbm"], -156, -31)
    if after <= before:
        raise ValueError("The earlier-reporting trial requires a higher serving threshold 1.")
    return rule, number(rule["max_target_prb_pct"], 0, 100), before, after


def csv_rows(path):
    with path.open(newline="", encoding="utf-8-sig") as stream:
        return list(csv.DictReader(stream))


def number(value, low, high):
    value = float(value)
    if not math.isfinite(value) or not low <= value <= high:
        raise ValueError("Value outside the supported range")
    return value


def timestamp(raw):
    value = str(raw).strip()
    for fmt in ("%Y-%m-%d %H:%M", "%d/%m/%Y %H:%M", "%Y-%m-%d %H:%M:%S", "%d/%m/%Y %H:%M:%S"):
        try:
            return datetime.strptime(value, fmt)
        except ValueError:
            continue
    raise ValueError(f"Unrecognised interval_start {value!r}. Use YYYY-MM-DD HH:MM or D/M/YYYY H:MM.")


def analyse(rows):
    cells = {}
    for row in rows:
        cell = str(row["cell_id"]).strip().upper()
        if not cell:
            raise ValueError("Empty cell ID")
        raw = str(row.get("interval_start", "")).strip()
        stamp = timestamp(raw) if raw else None
        values = cells.setdefault(cell, {})
        if stamp in values:
            raise ValueError(f"Repeated sample for {cell}. Multiple samples need distinct interval starts.")
        values[stamp] = number(row["dl_prb_pct"], 0, 100)
    stamps = {t for values in cells.values() for t in values}
    if not stamps:
        raise ValueError("The upload contains no KPI rows.")
    if None in stamps and len(stamps) > 1:
        raise ValueError("Use a timestamp for every row or omit it for every row.")
    times = sorted(stamps)
    if len(times) not in (1, 3):
        raise ValueError("Supply one snapshot per cell or three consecutive 15-minute samples per cell.")
    if len(times) == 3 and (any(t.minute % 15 or t.second for t in times) or
                            any(b-a != timedelta(minutes=15) for a,b in zip(times,times[1:]))):
        raise ValueError("Use three consecutive quarter-hour interval starts.")
    if any(set(values) != stamps for values in cells.values()):
        raise ValueError("Include the same interval starts for each cell.")
    return {
        "times": [t.strftime("%Y-%m-%d %H:%M:%S" if t.second else "%Y-%m-%d %H:%M") for t in times if t],
        "loads": {cell: [values[t] for t in times] for cell, values in cells.items()},
    }


def window_description(snapshot):
    times = snapshot["times"]
    if not times:
        return "one snapshot per cell (time unspecified)"
    if len(times) == 1:
        return f"one snapshot per cell at {times[0]}"
    return f"three intervals from {times[0]} through {times[-1]}"


def findings(snapshot):
    return [cell for cell, values in snapshot["loads"].items() if min(values) > SOURCE_LIMIT]


def setup():
    with closing(sqlite3.connect(DB)) as db, db:
        db.execute("""CREATE TABLE IF NOT EXISTS requests (
            id INTEGER PRIMARY KEY, chat TEXT NOT NULL, cell TEXT NOT NULL,
            evidence TEXT NOT NULL, result TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(chat, cell, evidence))""")
        db.execute("""CREATE TABLE IF NOT EXISTS explanations (
            job INTEGER PRIMARY KEY, focus TEXT NOT NULL, body TEXT, error TEXT,
            token TEXT, lease_until REAL DEFAULT 0)""")


def submit(chat, cell, snapshot):
    if cell not in findings(snapshot):
        raise ValueError("This cell has no DL congestion finding in the current window.")
    evidence = json.dumps(snapshot, sort_keys=True)
    with closing(sqlite3.connect(DB)) as db, db:
        db.execute("INSERT OR IGNORE INTO requests(chat,cell,evidence) VALUES(?,?,?)",
                   (chat, cell, evidence))
        return db.execute("SELECT id FROM requests WHERE chat=? AND cell=? AND evidence=?",
                          (chat, cell, evidence)).fetchone()[0]


def requests(chat=None, cell=None):
    sql = """SELECT r.id, r.cell,
        CASE WHEN e.body IS NOT NULL THEN r.result || char(10,10) || 'Gemini explanation' || char(10) || e.body
             WHEN e.error IS NOT NULL THEN r.result || char(10,10) || e.error
             WHEN e.job IS NOT NULL THEN r.result || char(10,10) || 'Gemini explanation pending.'
             ELSE r.result END, r.created
        FROM requests r LEFT JOIN explanations e ON e.job=r.id"""
    args = []
    if chat is not None:
        sql += " WHERE chat=?"
        args.append(chat)
        if cell is not None:
            sql += " AND cell=?"
            args.append(cell)
    with closing(sqlite3.connect(DB)) as db:
        return db.execute(sql + " ORDER BY id DESC", args).fetchall()


def recommend(cell, snapshot):
    rule, ceiling, before, after = read_policy()
    relations = [r for r in csv_rows(DATA / "relations.csv") if r["source"] == cell]
    source_values = ", ".join(f"{v:g}%" for v in snapshot["loads"][cell])
    source_evidence = (f"{cell} DL PRB: {source_values} ({window_description(snapshot)}). "
                       f"The Analyst flags source load above {SOURCE_LIMIT:g}%.")
    if not relations:
        decision = (f"Conditional A5 trial for {cell}: if its serving A5 threshold 1 is "
                    f"{before:g} dBm, trial {after:g} dBm (+{after-before:g} dB) on an eligible "
                    "inter-layer relation. Both parameter values come from optimizer_rules.txt.")
        context = (f"No source row for {cell} in data/relations.csv. Its current setting, "
                   f"target cell and target layer are unknown. The {ceiling:g}% ceiling is for "
                   "a target neighbour when one is identified.")
        focus = ("Explain the conditional trial as written. The baseline is assumed from the rulebook. "
                 "Do not name a neighbour or band. Keep the source threshold and target ceiling distinct.")
        return "\n\n".join([decision, source_evidence, context]), focus
    measurements = csv_rows(DATA / "neighbour_measurements.csv") if snapshot["times"] else []
    lines = [f"{source_evidence} Target-neighbour DL PRB ceiling: {ceiling:g}%."]
    eligible = []
    seen = set()
    for r in relations:
        target = r["target"]
        if target in seen:
            raise ValueError(f"Duplicate relation for {cell} to {target}")
        seen.add(target)
        target_load = snapshot["loads"].get(target)
        if not target_load or max(target_load) > ceiling:
            lines.append(f"{target}: missing matched load or peak DL PRB exceeds {ceiling}% "
                         f"(samples: {target_load}).")
            continue
        if (target == cell or r["source_layer"] == r["target_layer"] or
                r["enabled"] != "1" or r["event"] != "A5" or r["metric"] != "RSRP"):
            lines.append(f"{target}: requires an enabled inter-layer A5 RSRP relation.")
            continue
        if number(r["threshold1_dbm"], -156, -31) != before:
            lines.append(f"{target}: serving threshold 1 differs from the trial baseline.")
            continue
        threshold2 = number(r["threshold2_dbm"], -156, -31)
        # Demo relations assume zero offsets. Include the configured hysteresis.
        hysteresis = number(r["hysteresis_db"], 0, 30)
        if not snapshot["times"]:
            eligible.append((max(target_load), target, r["target_layer"], None, threshold2))
            continue
        observations = [m for m in measurements if m["source"] == cell and m["target"] == target
                        and m["interval_start"] in snapshot["times"]]
        if sorted(m["interval_start"] for m in observations) != snapshot["times"]:
            lines.append(f"{target}: incomplete or duplicate matched neighbour measurements.")
            continue
        worst = min(number(m["neighbour_rsrp_dbm"], -156, -31) for m in observations)
        if worst - hysteresis <= threshold2:
            lines.append(f"{target}: weakest observed neighbour RSRP {worst:g} dBm fails the target condition.")
            continue
        eligible.append((max(target_load), target, r["target_layer"], worst, threshold2))
    if eligible:
        peak, target, layer, worst, threshold2 = min(eligible)
        if worst is None:
            decision = (
                f"Recommended trial for {cell}: raise serving A5 threshold 1 from {before:g} "
                f"to {after:g} dBm (+{after-before:g} dB). Retain neighbour threshold 2 at {threshold2:g} dBm."
            )
            evidence = (
                f"KPI snapshot: {cell} DL PRB {min(snapshot['loads'][cell]):g}% exceeds the Analyst's "
                f"{SOURCE_LIMIT:g}% source threshold. Of the eligible configured neighbours, {target} has "
                f"the lowest DL PRB at {peak:g}%, within the Optimizer's {ceiling:g}% target ceiling. "
                "This is a single observation. Persistence and time-matched coverage are unverified."
            )
            provenance = (
                f"Configuration (data/relations.csv): {cell} → {target}, target layer {layer}, "
                f"serving threshold 1 {before:g} dBm and neighbour threshold 2 {threshold2:g} dBm. "
                f"Trial setting (optimizer_rules.txt): {after:g} dBm. {rule['trial_note']}"
            )
            return "\n\n".join([decision, evidence, provenance, *lines[1:]]), (
                rule["explanation_focus"] + " Explain the stated trial recommendation. The source "
                "and target use different PRB thresholds. Attribute neighbour and layer to the "
                "configuration file. Time-matched RSRP is unknown."
            )
        lines.append(f"Trial candidate: {cell} → {target} ({layer}). Lowest eligible peak target "
                     f"load: {peak:g}%. Weakest matched neighbour RSRP: {worst:g} dBm. "
                     f"Raise serving A5 threshold 1 from {before:g} to {after:g} dBm (+{after-before:g} dB); "
                     f"retain neighbour threshold 2 at {threshold2:g} dBm. This can allow earlier "
                     f"measurement reporting. {rule['trial_note']}")
    else:
        lines.append(rule["hold_note"] + " No eligible target in this window.")
    return "\n\n".join(lines), rule["explanation_focus"]


def process_next():
    # One short local transaction. A crash rolls it back and leaves the job queued.
    with closing(sqlite3.connect(DB, timeout=8)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT id,cell,evidence FROM requests WHERE result IS NULL "
                         "ORDER BY id LIMIT 1").fetchone()
        if row:
            try:
                result, focus = recommend(row[1], json.loads(row[2]))
                db.execute("INSERT INTO explanations(job,focus) VALUES(?,?)", (row[0], focus))
            except (OSError, KeyError, ValueError, TypeError, csv.Error, configparser.Error) as exc:
                result = f"Configuration or measurement error: {exc}. Correct the data and retry."
            db.execute("UPDATE requests SET result=? WHERE id=?", (result, row[0]))


def retry(job):
    with closing(sqlite3.connect(DB)) as db, db:
        db.execute("UPDATE requests SET result=NULL WHERE id=? AND result LIKE "
                   "'Configuration or measurement error:%'", (job,))
