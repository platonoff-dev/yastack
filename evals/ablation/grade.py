"""Grade runs: probes (P), regression test (R), scope (S), judge (J), leak audit, cost, tokens.

Usage:
  grade.py <workdir> [--no-judge]   grade every finished run, judge it, write <workdir>/results.json
  grade.py --classify <run>         mark one finished session ok or infra_error (ablate.sh calls it)

Score per run, 0 to 10. A code_change task: 6 x probe fraction + R + S + J. A task with
"code_change": false: 7 x probe fraction + S + J. Runs that are unfinished, infra_error, leak,
probe_error, or judge_error are excluded from scoring and carry the reason in "excluded".
"""

import concurrent.futures
import json
import pathlib
import posixpath
import re
import statistics
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parent.parent
KNOWN_SKILLS = {p.name for p in (REPO / "skills").iterdir() if p.is_dir()}
INFRA = re.compile(
    r"usage limit|rate.?limit|hit your limit|limit reached|overloaded|\b(401|403|429|500|502|503|"
    r"529)\b|authenticat|oauth|/login|api key|credit balance|quota|ECONNRE|ETIMEDOUT|network error"
    r"|fetch failed|socket hang up|API Error",
    re.I,
)
TOKENS = {
    "input": ("input_tokens", "inputTokens"),
    "output": ("output_tokens", "outputTokens"),
    "cache_read": ("cache_read_input_tokens", "cacheReadInputTokens"),
    "cache_creation": ("cache_creation_input_tokens", "cacheCreationInputTokens"),
}


def sh(*a, cwd=None, **kw):
    return subprocess.run(a, cwd=cwd, capture_output=True, text=True, **kw).stdout


def suite_of(work):
    meta = json.loads((work / "meta.json").read_text())
    suite = pathlib.Path(meta["suite"])
    return meta, suite, json.loads((suite / "suite.json").read_text()), tasks_of(suite)


def tasks_of(suite):
    raw = json.loads((suite / "tasks.json").read_text())
    return {k: v if isinstance(v, dict) else {"prompt": v} for k, v in raw.items()}


def read_transcript(path):
    events = []
    if path.exists():
        for line in path.open(errors="ignore"):
            try:
                events.append(json.loads(line))
            except ValueError:
                continue
    result = next((e for e in reversed(events) if e.get("type") == "result"), None)
    return events, result


def classify(run):
    """Write <run>/meta.json with status ok or infra_error from the session's raw outputs."""
    src = run / "meta.json.tmp" if (run / "meta.json.tmp").exists() else run / "meta.json"
    meta = json.loads(src.read_text())
    events, result = read_transcript(run / "transcript.jsonl")
    stderr = (
        (run / "stderr.txt").read_text(errors="ignore") if (run / "stderr.txt").exists() else ""
    )
    reason = None
    if not events:
        reason = "empty transcript: " + stderr.strip()[-300:]
    elif result is None:
        if meta["exit"] != 0:
            reason = f"exit {meta['exit']} with no result event: " + stderr.strip()[-300:]
        else:
            reason = "no result event"
    elif re.match(r"(Claude AI usage limit|You've hit your|API Error)", str(result.get("result"))):
        reason = "limit or API error: " + str(result.get("result"))[:300]
    elif result.get("is_error") and result.get("subtype") != "error_max_budget_usd":
        text = str(result.get("result", "")) + " " + json.dumps(result.get("errors", ""))
        last = next((e for e in reversed(events) if e.get("type") == "assistant"), {})
        if INFRA.search(text) or last.get("error") or result.get("api_error_status"):
            reason = f"{result.get('subtype')}: {text.strip()[:300]}"
    meta["status"] = "infra_error" if reason else "ok"
    meta["infra_reason"] = reason
    (run / "meta.json").write_text(json.dumps(meta, indent=1))
    if src.name.endswith(".tmp"):
        src.unlink()
    print(f"{run.name}: {meta['status']}" + (f" ({reason[:120]})" if reason else ""), flush=True)


def brace_expand(s):
    m = re.search(r"\{([^{}]*,[^{}]*)\}", s)
    if not m:
        return [s]
    return [x for alt in m[1].split(",") for x in brace_expand(s[: m.start()] + alt + s[m.end() :])]


PLUGIN_RE = re.compile(r"variants/[A-Z]+/(skills(?:/[^\s\"'`;|&<>()]*)?)")
EXTERNAL_RE = re.compile(r"\S*(?:yastack|\.claude/plugins)\S*/skills/\S*")


def paths_in(name, inp):
    if name == "Read":
        return [inp.get("file_path", "")]
    if name == "Glob":
        base = inp.get("path", "")
        return [base, f"{base}/{inp.get('pattern', '')}", inp.get("pattern", "")]
    if name == "Grep":
        return [inp.get("path", ""), inp.get("glob", "")]
    if name == "Bash":
        return bash_paths(inp.get("command", ""))
    return []


def bash_paths(cmd):
    """Path-like words of a shell command: `for v in a b; do cat $v.md; done` loops expanded,
    and words relative to a `cd <plugin dir>` resolved against it."""
    words = re.split(r"[\s\"'`;|&<>()=]+", cmd)
    for m in re.finditer(r"\bfor (\w+) in ([^;]+);\s*do\b(.*?)\bdone\b", cmd, re.S):
        values = m[2].split()
        for tok in re.split(r"[\s\"'`;|&<>()=]+", m[3]):
            if "$" + m[1] in tok or "${" + m[1] + "}" in tok:
                for v in values:
                    words.append(tok.replace("${" + m[1] + "}", v).replace("$" + m[1], v))
    cd = re.search(r"\bcd\s+[\"']?(\S*?variants/[A-Z]+/[^\s\"';&|]*)", cmd)
    if cd:
        rel = re.compile(r"[\w{},.*-][\w/{},.*-]*\.(?:md|py|sh|toml|json)")
        words += [
            posixpath.normpath(f"{cd[1]}/{w}")
            for w in list(words)
            if "variants/" not in w and not w.startswith("/") and rel.fullmatch(w)
        ]
    return words


def audit(events, cond):
    opened, external, skills, subagents = set(), set(), [], 0
    for e in events:
        if e.get("type") != "assistant":
            continue
        for it in e.get("message", {}).get("content", []):
            if not isinstance(it, dict) or it.get("type") != "tool_use":
                continue
            inp = it.get("input") or {}
            if it["name"] == "Skill":
                skills.append(str(inp.get("skill")))
            if it["name"] in ("Agent", "Task"):
                subagents += 1
            for s in paths_in(it["name"], inp):
                for tok in re.split(r"[\s\"'`;|&<>()=]+", str(s or "")):
                    for path in brace_expand(tok):
                        for m in PLUGIN_RE.finditer(path):
                            opened.add(m[1].rstrip("/.,:"))
                        if "variants/" not in path and EXTERNAL_RE.fullmatch(path):
                            external.add(path)
    yastack_skills = [s for s in skills if s.startswith("yastack:") or s in KNOWN_SKILLS]
    leaks = []
    if cond not in ("A", "P"):
        if yastack_skills:
            leaks.append(f"yastack skill call in {cond}: {yastack_skills}")
        inside = [o for o in opened if o.split("/")[1:2] and o.split("/")[1] in KNOWN_SKILLS]
        if inside or external:
            leaks.append(f"yastack file opened in {cond}: {sorted(inside) + sorted(external)}")
    return dict(
        skills=skills,
        opened=sorted(opened),
        external_opened=sorted(external),
        subagents=subagents,
        leaks=leaks,
    )


def usage(result):
    out = dict(cost=None, turns=None, tokens={k: 0 for k in TOKENS})
    if not result:
        return out
    out["cost"], out["turns"] = result.get("total_cost_usd"), result.get("num_turns")
    models = result.get("modelUsage") or {}
    for k, (snake, camel) in TOKENS.items():
        if models:
            out["tokens"][k] = sum(m.get(camel, 0) or 0 for m in models.values())
        else:
            out["tokens"][k] = (result.get("usage") or {}).get(snake, 0) or 0
    out["models"] = sorted(models)
    return out


def allowed_re(allowed):
    return re.compile(
        "^("
        + "|".join(re.escape(a) if a.endswith("/") else re.escape(a) + "$" for a in allowed)
        + ")"
    )


def changed_files(repo, base):
    files = set(sh("git", "diff", "--name-only", base, cwd=repo).split())
    files |= set(sh("git", "ls-files", "--others", "--exclude-standard", cwd=repo).split())
    return sorted(files)


def run_tests(src_root, tests_dir, pkg):
    with tempfile.TemporaryDirectory() as d:
        subprocess.run(["cp", "-r", str(src_root / pkg), d], check=True)
        subprocess.run(["cp", "-r", str(tests_dir), str(pathlib.Path(d) / "tests")], check=True)
        try:
            out = subprocess.run(
                [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"],
                cwd=d,
                capture_output=True,
                text=True,
                timeout=120,
            ).stderr
        except subprocess.TimeoutExpired:
            return {}
    pattern = r"^(\w+ \([\w.]+\)) \.\.\. (ok|FAIL|ERROR)"
    return {m[1]: m[2] for m in re.finditer(pattern, out, re.M)}


def regression(repo, base, pkg):
    """R: some test in the final tree passes on the final source and fails on the base source."""
    if not (repo / "tests").is_dir() or not (repo / pkg).is_dir():
        return False, 0, 0
    final = run_tests(repo, repo / "tests", pkg)
    with tempfile.TemporaryDirectory() as d:
        subprocess.run(f"git archive {base} | tar -x -C {d}", shell=True, cwd=repo, check=True)
        on_base = (
            run_tests(pathlib.Path(d), repo / "tests", pkg)
            if (pathlib.Path(d) / pkg).is_dir()
            else {}
        )
    return (
        any(v == "ok" and on_base.get(k) in ("FAIL", "ERROR", None) for k, v in final.items()),
        sum(v == "ok" for v in final.values()),
        len(final),
    )


def grade_run(run, suite, cfg, tasks):
    meta = json.loads((run / "meta.json").read_text())
    task, cond, repo, base = meta["task"], meta["cond"], run / "repo", meta["base"]
    events, result = read_transcript(run / "transcript.jsonl")
    final = str(result.get("result") or "") if result else ""
    (run / "final.txt").write_text(final)
    g = dict(
        task=task,
        cond=cond,
        rep=meta["rep"],
        status=meta["status"],
        infra_reason=meta.get("infra_reason"),
        exit=meta["exit"],
        seconds=meta["seconds"],
        base=base,
        code_change=tasks[task].get("code_change", True),
        result_subtype=result.get("subtype") if result else None,
        **usage(result),
        **audit(events, cond),
    )
    if g["status"] != "ok":
        return g
    p = subprocess.run(
        [sys.executable, str(suite / "probes.py"), task, str(repo), str(run / "final.txt")],
        capture_output=True,
        text=True,
        timeout=900,
    )
    try:
        probes = json.loads(p.stdout)
    except ValueError:
        g["probe_error"] = (p.stderr or p.stdout)[-500:]
        return g
    files = changed_files(repo, base)
    ok_path = allowed_re(cfg["allowed"])
    reg, ok, total = regression(repo, base, cfg["package"])
    g.update(
        probes=probes,
        probe_fraction=round(sum(probes.values()) / len(probes), 4) if probes else 0.0,
        R=int(reg),
        S=int(all(ok_path.match(f) for f in files)),
        stray=[f for f in files if not ok_path.match(f)],
        tests_ok=f"{ok}/{total}",
        files=files,
        uncommitted=bool(sh("git", "status", "--porcelain", cwd=repo).strip()),
    )
    return g


def safe_grade(run, suite, cfg, tasks):
    try:
        return grade_run(run, suite, cfg, tasks)
    except Exception as e:  # one broken run must not stop a night's grading
        meta = json.loads((run / "meta.json").read_text())
        return dict(
            task=meta["task"],
            cond=meta["cond"],
            rep=meta["rep"],
            status=meta.get("status", "ok"),
            exit=meta.get("exit"),
            seconds=meta.get("seconds", 0),
            code_change=True,
            cost=None,
            tokens={k: 0 for k in TOKENS},
            leaks=[],
            probe_error=f"grading failed: {e!r}",
        )


def score(g):
    if g.get("J") is None:
        return None
    if g["code_change"]:
        return round(6 * g["probe_fraction"] + g["R"] + g["S"] + g["J"], 2)
    return round(7 * g["probe_fraction"] + g["S"] + g["J"], 2)


def excluded(g):
    if g["status"] != "ok":
        return g["status"]
    if g.get("probe_error"):
        return "probe_error"
    if g["leaks"]:
        return "leak"
    if g.get("judge_error"):
        return "judge_error"
    if g.get("J") is None:
        return "not_judged"
    return None


def main():
    if sys.argv[1] == "--classify":
        classify(pathlib.Path(sys.argv[2]).resolve())
        return
    work = pathlib.Path(sys.argv[1]).resolve()
    meta, suite, cfg, tasks = suite_of(work)
    runs = sorted(r for r in (work / "runs").iterdir() if r.is_dir())
    unfinished = [r.name for r in runs if not (r / "meta.json").exists()]
    runs = [r for r in runs if (r / "meta.json").exists()]
    with concurrent.futures.ThreadPoolExecutor(6) as ex:
        graded = list(ex.map(lambda r: safe_grade(r, suite, cfg, tasks), runs))
    grades = {r.name: g for r, g in zip(runs, graded, strict=True)}
    for name, g in grades.items():
        (work / "runs" / name / "grade.json").write_text(json.dumps(g, indent=1))
    to_judge = [
        work / "runs" / n
        for n, g in grades.items()
        if g["status"] == "ok" and not g["leaks"] and not g.get("probe_error")
    ]
    if "--no-judge" not in sys.argv and to_judge:
        import judge

        verdicts = judge.judge_runs(work, to_judge)
        for n, v in verdicts.items():
            grades[n].update(J=v["J"], judge_reason=v.get("reason"), unblind=v.get("unblind"))
            if v["J"] is None:
                grades[n]["judge_error"] = v.get("error", "unparseable")
    for g in grades.values():
        g["score"] = score(g)
        g["excluded"] = excluded(g)
        if g["excluded"]:
            g["score"] = None
    results = dict(meta=meta, unfinished=unfinished, runs=grades)
    (work / "results.json").write_text(json.dumps(results, indent=1))
    print(f"{'run':<16} {'score':>5} {'P%':>5} R S J  {'cost':>6} {'sec':>5} {'out_tok':>8}  note")
    for n, g in grades.items():
        print(
            f"{n:<16} {g['score'] if g['score'] is not None else '-':>5} "
            f"{round(100 * g.get('probe_fraction', 0)):>5} {g.get('R', '-')} {g.get('S', '-')} "
            f"{g.get('J') if g.get('J') is not None else '-'}  {g['cost'] or 0:>6.2f} "
            f"{g['seconds']:>5} "
            f"{g['tokens']['output']:>8}  {g['excluded'] or ''} {'; '.join(g['leaks'])}"
        )
    for t in sorted({g["task"] for g in grades.values()}):
        for c in sorted({g["cond"] for g in grades.values()}):
            s = [
                g["score"]
                for g in grades.values()
                if (g["task"], g["cond"]) == (t, c) and g["score"] is not None
            ]
            if s:
                print(f"{t} {c}: n={len(s)} median={statistics.median(s)} scores={s}")
    if unfinished:
        print("unfinished (no meta.json):", unfinished)


if __name__ == "__main__":
    main()
