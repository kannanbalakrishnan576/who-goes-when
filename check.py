"""Check any plan against every rule. Independent of how the plan was made.

  python check.py data/plan_solver.csv
  python check.py data/plan_llm.csv
  python check.py data/plan_solver_sick.csv --scenario sick

A plan is a CSV: tech_id, job_id, start, end (HH:MM). The checker trusts
nothing in it: it recomputes travel, skills, windows, shifts and parts from
data/ and lists every rule the plan breaks. It also writes
data/check_<plan>.json, which the page reads.

The rules
  1 once      each job is done at most once
  2 skills    the technician holds the skill the job needs
  3 windows   the technician arrives inside the window promised to the customer
  4 overlap   one job at a time, with driving time between jobs
  5 shifts    leave home at 08:00 at the earliest; home by 18:00 (17:00 + 60 min overtime)
  6 parts     if the van lacks the likely part, the visit includes a 35-minute depot stop
"""
import argparse
import json
import os
from collections import defaultdict

import wgw

RULES = ["once", "skills", "windows", "overlap", "shifts", "parts"]


def check(d, plan):
    v = {r: [] for r in RULES}
    seen = defaultdict(list)
    by_tech = defaultdict(list)
    for p in plan:
        seen[p["job"]].append(p["tech"])
        by_tech[p["tech"]].append(p)

    for job, techs in seen.items():
        if job not in d["jobs"]:
            v["once"].append(f"{job} is not a job on the list")
        elif len(techs) > 1:
            v["once"].append(f"{job} is booked {len(techs)} times ({', '.join(techs)})")

    driving = overtime = 0
    for tech, visits in by_tech.items():
        if tech not in d["techs"]:
            v["shifts"].append(f"{tech} is not working today")
            continue
        t = d["techs"][tech]
        visits.sort(key=lambda p: p["start"])
        for p in visits:
            j = d["jobs"].get(p["job"])
            if not j:
                continue
            if not wgw.can_do(d, tech, p["job"]):
                v["skills"].append(f"{p['job']} needs {j['skill']}; {tech} doesn't have it")
            if not (j["open"] <= p["start"] <= j["close"]):
                v["windows"].append(f"{p['job']} starts {wgw.hhmm(p['start'])}, "
                                    f"promised {wgw.hhmm(j['open'])}-{wgw.hhmm(j['close'])}")
            need = wgw.on_site(d, tech, p["job"])
            if p["end"] - p["start"] < need:
                why = " (includes a depot stop)" if need > j["dur"] else ""
                rule = "parts" if need > j["dur"] and p["end"] - p["start"] >= j["dur"] else "overlap"
                if rule == "parts":
                    v["parts"].append(f"{p['job']} with {tech}: van lacks {j['part']}, "
                                      f"needs {need} min{why}, plan allows {p['end'] - p['start']}")
                else:
                    v["overlap"].append(f"{p['job']} with {tech}: needs {need} min on site, "
                                        f"plan allows {p['end'] - p['start']}")
        # driving and sequencing
        zone = t["home"]
        clock = t["start"]
        for i, p in enumerate(visits):
            j = d["jobs"].get(p["job"])
            if not j:
                continue
            drive = d["travel"][(zone, j["zone"])]
            driving += drive
            if p["start"] < clock + drive:
                if i == 0:
                    v["shifts"].append(f"{tech} can't reach {p['job']} by {wgw.hhmm(p['start'])}: "
                                       f"leaves home 08:00, {drive} min drive")
                else:
                    prev = visits[i - 1]["job"]
                    v["overlap"].append(f"{tech}: {p['job']} at {wgw.hhmm(p['start'])} "
                                        f"clashes with {prev}, which ends {wgw.hhmm(clock)} "
                                        f"plus {drive} min drive")
            clock = max(clock, p["end"])
            zone = j["zone"]
        back = clock + d["travel"][(zone, t["home"])]
        driving += d["travel"][(zone, t["home"])]
        overtime += max(0, back - t["end"])
        if back > t["end"] + t["max_ot"]:
            v["shifts"].append(f"{tech} gets home {wgw.hhmm(back)}, after 18:00")

    done = [j for j in seen if j in d["jobs"]]
    deferred = [j for j in d["jobs"] if j not in seen]
    stats = {
        "jobs_done": len(done),
        "urgent_done": sum(1 for j in done if d["jobs"][j]["prio"] == 3),
        "urgent_total": sum(1 for j in d["jobs"].values() if j["prio"] == 3),
        "deferred": sorted(deferred),
        "driving_min": driving,
        "overtime_min": overtime,
        "violations": sum(len(x) for x in v.values()),
    }
    return v, stats


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("plan")
    ap.add_argument("--scenario", default="base")
    a = ap.parse_args()
    d = wgw.load(a.scenario)
    v, stats = check(d, wgw.read_plan(a.plan))
    for r in RULES:
        mark = "✓" if not v[r] else "✗"
        print(f"{mark} {r}")
        for msg in v[r][:6]:
            print(f"    {msg}")
        if len(v[r]) > 6:
            print(f"    ... and {len(v[r]) - 6} more")
    print(f"\n{stats['jobs_done']} jobs done ({stats['urgent_done']} of {stats['urgent_total']} urgent), "
          f"{len(stats['deferred'])} deferred, driving {stats['driving_min']} min, "
          f"overtime {stats['overtime_min']} min, {stats['violations']} rule violations")
    name = os.path.splitext(os.path.basename(a.plan))[0]
    with open(os.path.join(wgw.DATA, f"check_{name}.json"), "w") as f:
        json.dump({"plan": name, "scenario": a.scenario, "rules": v, "stats": stats}, f, indent=1)


if __name__ == "__main__":
    main()
