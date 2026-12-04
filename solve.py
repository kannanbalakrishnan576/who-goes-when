"""Schedule the day with Google OR-Tools CP-SAT.

  python solve.py                  everyone in      -> data/plan_solver.csv
  python solve.py --scenario sick  T-221 off sick   -> data/plan_solver_sick.csv

Every solver problem has three parts. Here they are:

  Decisions   which technician does each job, in what order, at what time
  Rules       the six in check.py: once, skills, windows, overlap, shifts, parts
  Goal        urgent jobs first, then as many jobs as possible, then the
              least driving and overtime

Each technician's day is a route: home -> jobs -> home. CP-SAT's circuit
constraint chooses the route, and the timing rules ride on its arcs.

Needs:  pip install ortools   (Apache-2.0, free for commercial use)
"""
import argparse
import time

from ortools.sat.python import cp_model

import wgw

# Goal weights. One urgent job outweighs any amount of driving.
VALUE = {3: 10000, 2: 4000, 1: 1500}
OVERTIME_COST = 3       # per minute, against 1 per minute of driving


def solve(d, seconds=200):
    jobs, techs, travel = d["jobs"], d["techs"], d["travel"]
    m = cp_model.CpModel()

    # Decision: when each job starts, inside its promised window.
    start = {j: m.new_int_var(jobs[j]["open"], jobs[j]["close"], f"start_{j}") for j in jobs}
    assigned = {}           # (job, tech) -> yes/no
    driving_terms, overtime_vars = [], {}

    for t, tech in techs.items():
        cand = [j for j in jobs if wgw.can_do(d, t, j)]           # rule: skills
        arcs = []
        home_used = m.new_bool_var(f"works_{t}")
        arcs.append((0, 0, home_used.Not()))                         # tech stays home all day
        back = m.new_int_var(0, wgw.SHIFT_END + tech["max_ot"], f"home_{t}")   # rule: shifts
        idx = {j: i + 1 for i, j in enumerate(cand)}
        for j in cand:
            x = m.new_bool_var(f"{j}_by_{t}")
            assigned[(j, t)] = x
            arcs.append((idx[j], idx[j], x.Not()))                   # job skipped by this tech
            on_site = wgw.on_site(d, t, j)                           # rule: parts (depot stop)
            # home -> job
            a = m.new_bool_var(f"{t}_home_{j}")
            arcs.append((0, idx[j], a))
            drive = travel[(tech["home"], jobs[j]["zone"])]
            m.add(start[j] >= tech["start"] + drive).only_enforce_if(a)   # rule: shifts
            driving_terms.append(drive * a)
            # job -> home
            b = m.new_bool_var(f"{t}_{j}_home")
            arcs.append((idx[j], 0, b))
            drive = travel[(jobs[j]["zone"], tech["home"])]
            m.add(back >= start[j] + on_site + drive).only_enforce_if(b)
            driving_terms.append(drive * b)
            # job -> job
            for k in cand:
                if k == j:
                    continue
                c = m.new_bool_var(f"{t}_{j}_{k}")
                arcs.append((idx[j], idx[k], c))
                drive = travel[(jobs[j]["zone"], jobs[k]["zone"])]
                m.add(start[k] >= start[j] + on_site + drive).only_enforce_if(c)   # rule: overlap
                driving_terms.append(drive * c)
        m.add_circuit(arcs)
        for j in cand:
            m.add_implication(assigned[(j, t)], home_used)
        ot = m.new_int_var(0, tech["max_ot"], f"overtime_{t}")
        m.add(ot >= back - wgw.SHIFT_END)
        overtime_vars[t] = ot

    done = {}
    for j in jobs:
        xs = [assigned[(j, t)] for t in techs if (j, t) in assigned]
        m.add_at_most_one(xs)                                         # rule: once
        done[j] = sum(xs)

    m.maximize(sum(VALUE[jobs[j]["prio"]] * done[j] for j in jobs)
               - sum(driving_terms) - OVERTIME_COST * sum(overtime_vars.values()))

    s = cp_model.CpSolver()
    # Search is bounded by CP-SAT's deterministic work units rather than wall
    # clock, with interleaved threads, so runs are close to repeatable. Exact
    # plans can still differ between runs on some days; what CP-SAT always
    # reports is how far the plan can be from the best possible (the "gap").
    s.parameters.max_deterministic_time = seconds
    s.parameters.num_workers = 8
    s.parameters.interleave_search = True
    s.parameters.random_seed = 1
    t0 = time.time()
    status = s.solve(m)
    elapsed = time.time() - t0

    plan = []
    for (j, t), x in assigned.items():
        if s.value(x):
            st = s.value(start[j])
            plan.append([t, j, wgw.hhmm(st), wgw.hhmm(st + wgw.on_site(d, t, j))])
    plan.sort(key=lambda r: (r[0], r[2]))
    info = {"status": s.status_name(status), "seconds": round(elapsed, 2),
            "objective": s.objective_value, "bound": s.best_objective_bound}
    return plan, info


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scenario", default="base")
    ap.add_argument("--seconds", type=float, default=200,
                    help="search budget in CP-SAT deterministic time units")
    a = ap.parse_args()
    d = wgw.load(a.scenario)
    plan, info = solve(d, a.seconds)
    name = "plan_solver.csv" if a.scenario == "base" else f"plan_solver_{a.scenario}.csv"
    wgw.write(name, ["tech_id", "job_id", "start", "end"], plan)
    gap = (info["bound"] - info["objective"]) / max(1, abs(info["bound"]))
    print(f"{info['status']} in {info['seconds']} s, {len(plan)} of {len(d['jobs'])} jobs scheduled, "
          f"gap to best possible {gap:.2%}")
    for t in sorted(d["techs"]):
        row = [f"{r[2]} {r[1]}" for r in plan if r[0] == t]
        print(f"  {t}  " + "  ".join(row))
    print(f"wrote data/{name}  (check it: python check.py data/{name}"
          + (f" --scenario {a.scenario})" if a.scenario != "base" else ")"))
    wgw.write(f"solve_info_{a.scenario}.csv", list(info), [list(info.values())])


if __name__ == "__main__":
    main()
