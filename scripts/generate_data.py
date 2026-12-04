"""Generate the synthetic CSVs in data/ for one day's work in one region.

Standard library only. Deterministic (seeded). Nothing here is real data.

The setting continues the trunk-stock demo: the same problem codes, the same
parts, the same Lakes region. trunk-stock forecast WHICH PARTS each job will
need; this repo decides WHO GOES, AND WHEN.

Run:  python scripts/generate_data.py
"""
import csv
import os
import random

random.seed(20261209)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
os.makedirs(DATA, exist_ok=True)

DAY = "2026-11-09"
N_JOBS = 40


def write(name, header, rows):
    with open(os.path.join(DATA, name), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


def hhmm(minutes_after_8):
    m = 8 * 60 + minutes_after_8
    return f"{m // 60:02d}:{m % 60:02d}"


# ------------------------------------------------------------------ problems
# code, name, skill needed, typical minutes on site
PROBLEMS = {
    "P01": ("No cooling", "refrigerant", 90),
    "P02": ("No heat", "gas", 75),
    "P03": ("Blower not running", "electrical", 60),
    "P04": ("Water at indoor unit", "general", 45),
}
write("problem_codes.csv", ["problem_code", "name", "skill", "typical_minutes"],
      [[k, *v] for k, v in PROBLEMS.items()])

# Likely part per problem: trunk-stock's TimesFM forecast for Lakes, week of
# 9 Nov 2026 (data/forecast.csv, run=production, p50). Used as weights.
LIKELY = {
    "P01": {"CAP-45-5": .520, "FM-1/4HP": .089, "HSK-01": .088, "R410-25": .084, "CON-30A": .071},
    "P02": {"IGN-HSI": .338, "CB-50A": .257, "FS-01": .149, "PS-0.55": .089, "IND-MTR": .048, "GV-24V": .042},
    "P03": {"CB-50A": .420, "BM-1/2HP": .189, "CAP-10": .165, "ECM-MOD": .097, "BLR-RLY": .035},
    "P04": {"CP-120": .404, "FLT-SW": .165, "EVAP-PAN": .143, "DRN-KIT": .139},
}
PART_NAMES = {
    "CAP-45-5": "Dual run capacitor 45/5 uF", "CON-30A": "Contactor 30A 24V",
    "FM-1/4HP": "Condenser fan motor 1/4 hp", "HSK-01": "Compressor hard-start kit",
    "R410-25": "Refrigerant R-410A 25 lb", "IGN-HSI": "Hot surface igniter",
    "FS-01": "Flame sensor", "IND-MTR": "Inducer motor assembly",
    "PS-0.55": "Pressure switch 0.55 in. wc", "CB-50A": "Furnace control board",
    "GV-24V": "Gas valve 24V", "BM-1/2HP": "Blower motor 1/2 hp PSC",
    "CAP-10": "Blower capacitor 10 uF", "ECM-MOD": "ECM motor module",
    "BLR-RLY": "Fan relay 24V", "CP-120": "Condensate pump 120V",
    "FLT-SW": "Float safety switch", "EVAP-PAN": "Secondary drain pan",
    "DRN-KIT": "Drain line and trap kit",
}
write("parts.csv", ["part_id", "name"], [[k, v] for k, v in PART_NAMES.items()])

# ------------------------------------------------------------------ zones
ZONES = ["North", "South", "East", "West", "Central"]
# Driving minutes. Central is the depot and sits between the rest.
COORD = {"North": (0, 2), "South": (0, -2), "East": (2, 0), "West": (-2, 0), "Central": (0, 0)}
travel = []
for a in ZONES:
    for b in ZONES:
        if a == b:
            m = 12          # across town inside a zone
        else:
            (x1, y1), (x2, y2) = COORD[a], COORD[b]
            m = round(10 + 8 * ((x1 - x2) ** 2 + (y1 - y2) ** 2) ** 0.5)
        travel.append([a, b, m])
write("travel_minutes.csv", ["from_zone", "to_zone", "minutes"], travel)

# ------------------------------------------------------------------ technicians
# id, skills, home zone. Everyone handles "general" (P04) jobs.
TECHS = [
    ("T-201", "gas;electrical", "North"),
    ("T-205", "gas", "East"),
    ("T-212", "refrigerant", "West"),
    ("T-218", "refrigerant;electrical", "South"),
    ("T-221", "gas;refrigerant", "Central"),
    ("T-233", "electrical", "North"),
    ("T-240", "gas", "South"),
    ("T-247", "refrigerant;gas", "West"),
]
write("technicians.csv",
      ["tech_id", "skills", "home_zone", "shift_start", "shift_end", "max_overtime_min"],
      [[t, s, z, "08:00", "17:00", 60] for t, s, z in TECHS])

# Van stock: the trunk-stock top-3 for each problem code the tech is skilled
# for, plus the general kit. Anything else means a depot stop.
TOP3 = {
    "P01": ["CAP-45-5", "FM-1/4HP", "HSK-01"],
    "P02": ["IGN-HSI", "CB-50A", "FS-01"],
    "P03": ["CB-50A", "BM-1/2HP", "CAP-10"],
    "P04": ["CP-120", "FLT-SW"],
}
SKILL_CODE = {"refrigerant": "P01", "gas": "P02", "electrical": "P03"}
stock = []
for t, skills, _z in TECHS:
    parts = set(TOP3["P04"])
    for sk in skills.split(";"):
        parts.update(TOP3[SKILL_CODE[sk]])
    stock += [[t, p] for p in sorted(parts)]
write("van_stock.csv", ["tech_id", "part_id"], stock)

# ------------------------------------------------------------------ jobs
WINDOWS = {"AM": (0, 240), "PM": (240, 540), "Any": (0, 480)}   # arrival window
mix = ["P02"] * 13 + ["P01"] * 9 + ["P03"] * 9 + ["P04"] * 9
random.shuffle(mix)
jobs = []
for i, code in enumerate(mix[:N_JOBS], start=1):
    name, skill, typical = PROBLEMS[code]
    duration = max(30, typical + random.choice([-15, 0, 0, 15, 30]))
    window = random.choices(["AM", "PM", "Any"], [0.4, 0.4, 0.2])[0]
    o, c = WINDOWS[window]
    # Priority: 3 = urgent (no heat in November), 2 = standard, 1 = can wait.
    if code == "P02":
        prio = random.choices([3, 2], [0.7, 0.3])[0]
    else:
        prio = random.choices([2, 1], [0.7, 0.3])[0]
    parts, w = zip(*LIKELY[code].items())
    part = random.choices(parts, w)[0]
    jobs.append([f"J{i:02d}", code, name, skill, random.choice(ZONES), duration,
                 window, hhmm(o), hhmm(c), prio, part])
write("jobs.csv", ["job_id", "problem_code", "problem", "skill", "zone", "duration_min",
                   "window", "window_open", "window_close", "priority", "likely_part"], jobs)

# ------------------------------------------------------------------ scenario
write("scenarios.csv", ["scenario", "description", "unavailable_tech"],
      [["base", "Everyone in", ""],
       ["sick", "T-221 calls in sick at 07:30", "T-221"]])

print(f"{len(TECHS)} technicians, {len(jobs)} jobs on {DAY}")
