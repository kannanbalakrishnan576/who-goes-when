"""Shared loading for who-goes-when. Standard library only.

Times are minutes after 08:00 on the day: 0 is 08:00, 540 is 17:00.
"""
import csv
import os

ROOT = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(ROOT, "data")

DEPOT_STOP_MIN = 35     # extra minutes when the van lacks the likely part
SHIFT_END = 540         # 17:00


def mins(hhmm):
    h, m = map(int, hhmm.split(":"))
    return (h - 8) * 60 + m


def hhmm(m):
    m += 8 * 60
    return f"{m // 60:02d}:{m % 60:02d}"


def read(name):
    with open(os.path.join(DATA, name), newline="") as f:
        return list(csv.DictReader(f))


def write(name, header, rows):
    with open(os.path.join(DATA, name), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


def load(scenario="base"):
    techs = {t["tech_id"]: {
        "skills": set(t["skills"].split(";")),
        "home": t["home_zone"],
        "start": mins(t["shift_start"]),
        "end": mins(t["shift_end"]),
        "max_ot": int(t["max_overtime_min"]),
    } for t in read("technicians.csv")}
    for s in read("scenarios.csv"):
        if s["scenario"] == scenario and s["unavailable_tech"]:
            techs.pop(s["unavailable_tech"], None)
    jobs = {j["job_id"]: {
        "code": j["problem_code"], "problem": j["problem"], "skill": j["skill"],
        "zone": j["zone"], "dur": int(j["duration_min"]), "window": j["window"],
        "open": mins(j["window_open"]), "close": mins(j["window_close"]),
        "prio": int(j["priority"]), "part": j["likely_part"],
    } for j in read("jobs.csv")}
    travel = {(r["from_zone"], r["to_zone"]): int(r["minutes"]) for r in read("travel_minutes.csv")}
    stock = {}
    for r in read("van_stock.csv"):
        stock.setdefault(r["tech_id"], set()).add(r["part_id"])
    return dict(techs=techs, jobs=jobs, travel=travel, stock=stock)


def can_do(d, tech, job):
    """Skill rule: the job's skill, or 'general', which everyone can do."""
    need = d["jobs"][job]["skill"]
    return need == "general" or need in d["techs"][tech]["skills"]


def on_site(d, tech, job):
    """Minutes the job takes for this tech, including a depot stop if needed."""
    j = d["jobs"][job]
    return j["dur"] + (0 if j["part"] in d["stock"].get(tech, ()) else DEPOT_STOP_MIN)


def read_plan(path):
    """A plan is a CSV with tech_id, job_id, start, end (HH:MM)."""
    with open(path, newline="") as f:
        return [{"tech": r["tech_id"].strip(), "job": r["job_id"].strip(),
                 "start": mins(r["start"].strip()), "end": mins(r["end"].strip())}
                for r in csv.DictReader(f)]
