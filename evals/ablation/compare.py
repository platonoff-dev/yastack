#!/usr/bin/env python3
"""Compare graded batches: is a candidate better, cheaper, or a regression against a reference?

Usage: compare.py [--json] REF CAND [CAND ...]
Each side is WORK[+WORK...][:COND]. COND defaults to A. '+' pools batches of the same revision.
Reads <WORK>/results.json (written by grade.py). Runs excluded by grade.py (leak, infra_error,
judge_error, ...) are dropped and counted.

Each CAND is compared with REF over the tasks both have:
  dS          mean over tasks of (task mean score CAND - REF), with a 90% bootstrap CI
  cost ratio  geometric mean over tasks of (task mean cost CAND / REF), with a 90% bootstrap CI
The bootstrap draws 5000 resamples (seed 0), resampling runs with replacement in each task x side.
Verdict: REGRESS if any task median drops by >= 1.0 or the dS CI low < -0.5. Otherwise BETTER if
the dS CI low > 0, CHEAPER if the cost-ratio CI high < 1.0 (both may apply), else NEUTRAL.
"""

import collections
import json
import math
import pathlib
import random
import re
import statistics
import sys

B, SEED, ALPHA = 5000, 0, 0.10


def load_side(spec):
    m = re.fullmatch(r"(.+?)(?::([A-Z]+))?", spec)
    works, cond = m[1].split("+"), m[2] or "A"
    cells, excluded, revs, labels = collections.defaultdict(list), collections.Counter(), set(), []
    for w in works:
        res = json.loads((pathlib.Path(w) / "results.json").read_text())
        revs.add(res["meta"]["rev_sha"][:10])
        labels.append(res["meta"].get("label") or pathlib.Path(w).name)
        excluded["unfinished"] += sum(f"-{cond}-" in n for n in res.get("unfinished", []))
        for g in res["runs"].values():
            if g["cond"] != cond:
                continue
            if g.get("excluded") or g.get("score") is None:
                excluded[g.get("excluded") or "unscored"] += 1
                continue
            cells[g["task"]].append(
                dict(
                    score=g["score"],
                    cost=g.get("cost") or 0.0,
                    seconds=g.get("seconds") or 0,
                    out_tokens=(g.get("tokens") or {}).get("output", 0),
                )
            )
    return dict(
        spec=spec,
        name="+".join(labels) + ":" + cond,
        cond=cond,
        revs=sorted(revs),
        cells=dict(cells),
        excluded={k: v for k, v in excluded.items() if v},
    )


def task_stats(runs):
    s = [r["score"] for r in runs]
    c = [r["cost"] for r in runs]
    return dict(
        n=len(runs),
        scores=s,
        median=statistics.median(s),
        mean=round(statistics.fmean(s), 3),
        min=min(s),
        max=max(s),
        cost_mean=round(statistics.fmean(c), 4),
        cost_median=round(statistics.median(c), 4),
        cost_min=round(min(c), 4),
        cost_max=round(max(c), 4),
        seconds_median=statistics.median(r["seconds"] for r in runs),
        out_tokens_median=statistics.median(r["out_tokens"] for r in runs),
    )


def stats(ref, cand, tasks):
    ds = statistics.fmean(
        statistics.fmean(r["score"] for r in cand[t]) - statistics.fmean(r["score"] for r in ref[t])
        for t in tasks
    )
    logs = []
    for t in tasks:
        a = statistics.fmean(r["cost"] for r in cand[t])
        b = statistics.fmean(r["cost"] for r in ref[t])
        logs.append(math.log(max(a, 1e-9) / max(b, 1e-9)))
    return ds, math.exp(statistics.fmean(logs))


def ci(xs):
    xs = sorted(xs)
    return xs[int(ALPHA / 2 * len(xs))], xs[min(len(xs) - 1, int((1 - ALPHA / 2) * len(xs)))]


def compare(ref, cand):
    tasks = sorted(set(ref["cells"]) & set(cand["cells"]))
    if not tasks:
        return dict(cand=cand["name"], tasks=[], verdict="NO OVERLAP")
    ds, ratio = stats(ref["cells"], cand["cells"], tasks)
    rng = random.Random(SEED)
    boot_ds, boot_ratio = [], []
    for _ in range(B):
        r = {t: rng.choices(ref["cells"][t], k=len(ref["cells"][t])) for t in tasks}
        c = {t: rng.choices(cand["cells"][t], k=len(cand["cells"][t])) for t in tasks}
        d, q = stats(r, c, tasks)
        boot_ds.append(d)
        boot_ratio.append(q)
    ds_ci, ratio_ci = ci(boot_ds), ci(boot_ratio)
    med = {
        t: statistics.median(x["score"] for x in cand["cells"][t])
        - statistics.median(x["score"] for x in ref["cells"][t])
        for t in tasks
    }
    regress = [t for t, d in med.items() if d <= -1.0]
    if regress or ds_ci[0] < -0.5:
        verdict = ["REGRESS"]
    else:
        verdict = (["BETTER"] if ds_ci[0] > 0 else []) + (["CHEAPER"] if ratio_ci[1] < 1.0 else [])
        verdict = verdict or ["NEUTRAL"]
    return dict(
        cand=cand["name"],
        ref=ref["name"],
        tasks=tasks,
        dS=round(ds, 3),
        dS_ci=[round(x, 3) for x in ds_ci],
        cost_ratio=round(ratio, 3),
        cost_ratio_ci=[round(x, 3) for x in ratio_ci],
        median_delta={t: round(d, 2) for t, d in med.items()},
        median_drops=regress,
        verdict="+".join(verdict),
    )


def fmt(x):
    return f"{x:g}" if isinstance(x, float) else str(x)


def markdown(sides, comps):
    out = []
    tasks = sorted({t for s in sides for t in s["cells"]})
    out.append("## Summary (median score, mean cost)\n")
    out.append("| Task | " + " | ".join(s["name"] for s in sides) + " |")
    out.append("| --- |" + " --- |" * len(sides))
    for t in tasks:
        row = []
        for s in sides:
            st = s["stats"].get(t)
            row.append(f"{fmt(st['median'])} (n={st['n']}) ${st['cost_mean']:.2f}" if st else "-")
        out.append(f"| {t} | " + " | ".join(row) + " |")
    for s in sides:
        out.append(f"\n## {s['name']} (rev {', '.join(s['revs'])})\n")
        ex = ", ".join(f"{k} {v}" for k, v in s["excluded"].items()) or "none"
        out.append(f"Excluded runs: {ex}.\n")
        out.append(
            "| Task | n | Scores | Median | Mean | Min-max | Cost mean | Cost median "
            "| Cost min-max | Median s | Median out tok |"
        )
        out.append("| --- " * 11 + "|")
        for t, st in sorted(s["stats"].items()):
            out.append(
                f"| {t} | {st['n']} | {', '.join(fmt(x) for x in st['scores'])} "
                f"| {fmt(st['median'])} "
                f"| {st['mean']:.2f} | {fmt(st['min'])}-{fmt(st['max'])} | ${st['cost_mean']:.2f} "
                f"| ${st['cost_median']:.2f} | ${st['cost_min']:.2f}-${st['cost_max']:.2f} "
                f"| {fmt(st['seconds_median'])} | {fmt(st['out_tokens_median'])} |"
            )
    if comps:
        out.append(f"\n## Against {sides[0]['name']}\n")
        out.append(
            "| Candidate | Tasks | dS [90% CI] | Cost ratio [90% CI] | Median delta | Verdict |"
        )
        out.append("| --- | --- | --- | --- | --- | --- |")
        for c in comps:
            if not c["tasks"]:
                out.append(f"| {c['cand']} | - | - | - | - | {c['verdict']} |")
                continue
            md = ", ".join(f"{t} {d:+g}" for t, d in c["median_delta"].items())
            out.append(
                f"| {c['cand']} | {len(c['tasks'])} | {c['dS']:+.2f} [{c['dS_ci'][0]:+.2f}, "
                f"{c['dS_ci'][1]:+.2f}] | {c['cost_ratio']:.2f} [{c['cost_ratio_ci'][0]:.2f}, "
                f"{c['cost_ratio_ci'][1]:.2f}] | {md} | **{c['verdict']}** |"
            )
    return "\n".join(out)


def main():
    args = [a for a in sys.argv[1:] if a != "--json"]
    if len(args) < 1 or args[0] in ("-h", "--help"):
        sys.exit(__doc__)
    sides = [load_side(a) for a in args]
    for s in sides:
        s["stats"] = {t: task_stats(r) for t, r in s["cells"].items()}
        if len(s["revs"]) > 1:
            print(f"warning: {s['spec']} pools revisions {s['revs']}", file=sys.stderr)
    comps = [compare(sides[0], c) for c in sides[1:]]
    if "--json" in sys.argv:
        print(
            json.dumps(
                dict(
                    sides=[{k: v for k, v in s.items() if k != "cells"} for s in sides],
                    comparisons=comps,
                ),
                indent=1,
            )
        )
    else:
        print(markdown(sides, comps))


if __name__ == "__main__":
    main()
