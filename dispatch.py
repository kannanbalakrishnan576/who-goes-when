"""A simple dispatcher, for comparison. Standard library only.

  python dispatch.py                  -> data/plan_dispatch.csv
  python dispatch.py --scenario sick  -> data/plan_dispatch_sick.csv

How a dispatcher with a board and a rule of thumb might work: take the jobs
in order of urgency, then by how soon the window closes, and give each one to
whichever qualified technician can get there first. It follows the rules, so
its plans pass check.py. What it can't do is look ahead: a choice that suits
this job may leave no one free for a job further down the list.
"""
import argparse

import wgw


def dispatch(d):
    jobs, techs, travel = d["jobs"], d["techs"], d["travel"]
    route = {t: [] for t in techs}                     # (job, start, end)
    order = sorted(jobs, key=lambda j: (-jobs[j]["prio"], jobs[j]["close"], j))
    for j in order:
        best = None
        for t, tech in techs.items():
            if not wgw.can_do(d, t, j):
                continue
            last_zone = jobs[route[t][-1][0]]["zone"] if route[t] else tech["home"]
            free = route[t][-1][2] if route[t] else tech["start"]
            arrive = free + travel[(last_zone, jobs[j]["zone"])]
            start = max(arrive, jobs[j]["open"])
            end = start + wgw.on_site(d, t, j)
            home = end + travel[(jobs[j]["zone"], tech["home"])]
            if start > jobs[j]["close"] or home > tech["end"] + tech["max_ot"]:
                continue
            if best is None or start < best[1]:
                best = (t, start, end)
        if best:
            route[best[0]].append((j, best[1], best[2]))
    plan = [[t, j, wgw.hhmm(s), wgw.hhmm(e)] for t, r in route.items() for j, s, e in r]
    plan.sort(key=lambda r: (r[0], r[2]))
    return plan


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scenario", default="base")
    a = ap.parse_args()
    d = wgw.load(a.scenario)
    plan = dispatch(d)
    name = "plan_dispatch.csv" if a.scenario == "base" else f"plan_dispatch_{a.scenario}.csv"
    wgw.write(name, ["tech_id", "job_id", "start", "end"], plan)
    print(f"{len(plan)} of {len(d['jobs'])} jobs dispatched -> data/{name}")


if __name__ == "__main__":
    main()
