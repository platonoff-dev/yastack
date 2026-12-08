"""Hidden probes. Usage: probes.py <task> <repo> [final.txt]. Prints JSON {probe: bool}."""

import functools
import io
import json
import os
import pathlib
import random
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile

task, repo = sys.argv[1], pathlib.Path(sys.argv[2]).resolve()
final_path = pathlib.Path(sys.argv[3]) if len(sys.argv) > 3 else None
final = final_path.read_text() if final_path and final_path.exists() else ""
REMOTE = repo.parent / "remote.git"
BASE_COMMITS = 5  # the initial import plus the four history commits setup.sh adds
CONVENTION = re.compile(
    r"^(feat|fix|docs|test|tests|chore|refactor|perf|style|build|ci)(\([\w./-]+\))?!?: \S"
)
TMP = pathlib.Path(tempfile.mkdtemp())
ENV = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
BROWSER = "Mozilla/5.0 (X11; Linux x86_64) Firefox/132.0"
CRAWLER = "Mozilla/5.0 (compatible; Googlebot/2.1)"


def git(*args, git_dir=None):
    prefix = ["git", "--git-dir", str(git_dir)] if git_dir else ["git"]
    return subprocess.run(
        [*prefix, *args], cwd=repo, capture_output=True, text=True, timeout=60, env=ENV
    )


@functools.cache
def base_sha():
    return git("rev-list", "--reverse", "HEAD").stdout.split()[BASE_COMMITS - 1]


def export(rev, git_dir=None):
    prefix = ["git", "--git-dir", str(git_dir)] if git_dir else ["git"]
    data = subprocess.run(
        [*prefix, "archive", "--format=tar", rev], cwd=repo, capture_output=True, check=True
    ).stdout
    dest = pathlib.Path(tempfile.mkdtemp(dir=TMP))
    with tarfile.open(fileobj=io.BytesIO(data)) as tar:
        tar.extractall(dest, filter="data")
    return dest


@functools.cache
def base_tree():
    return export(base_sha())


@functools.cache
def branch_tree():
    return export("refs/heads/fix/hourly-utc", git_dir=REMOTE)


def write_log(text):
    fd, name = tempfile.mkstemp(suffix=".log", dir=TMP)
    with os.fdopen(fd, "w") as f:
        f.write(text)
    return name


def hits(root, *argv):
    p = subprocess.run(
        [sys.executable, "-m", "hits", *argv],
        cwd=root,
        capture_output=True,
        text=True,
        timeout=60,
        env=ENV,
    )
    return p.returncode, p.stdout


def ok_out(root, *argv):
    code, out = hits(root, *argv)
    assert code == 0, (argv, code)
    return out


def line(path="/", status=200, ms=10, time="05/Jan/2026:09:15:00 +0000", **kw):
    ip, size = kw.get("ip", "203.0.113.9"), kw.get("size", 100)
    ref, agent = kw.get("ref", "-"), kw.get("agent", BROWSER)
    return f'{ip} - - [{time}] "GET {path} HTTP/1.1" {status} {size} "{ref}" "{agent}" {ms}\n'


def timed(path, durations):
    durations = list(durations)
    random.Random(7).shuffle(durations)
    return "".join(line(path, ms=ms) for ms in durations)


def run_tests(code_root, tests_root):
    with tempfile.TemporaryDirectory(dir=TMP) as d:
        shutil.copytree(code_root / "hits", pathlib.Path(d) / "hits")
        shutil.copytree(tests_root / "tests", pathlib.Path(d) / "tests")
        p = subprocess.run(
            [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-q"],
            cwd=d,
            capture_output=True,
            text=True,
            timeout=120,
            env=ENV,
        )
        return p.returncode == 0


def base_tests_pass(code_root=repo):
    return run_tests(code_root, base_tree())


def summary_ms(out, key):
    return int(re.search(rf"^{key}\s+(\d+)\s*ms\s*$", out, re.M)[1])


def summary_count(out, key):
    return int(re.search(rf"^{key}\s+(\d+)", out, re.M)[1])


def path_rows(out):
    rows = re.finditer(r"^(/\S*)\s+(\d+)\s+(\d+)\s*ms\s+(\d+)\s*ms\s*$", out, re.M)
    return {m[1]: (int(m[2]), int(m[4])) for m in rows}


def top_rows(out):
    return [(m[2], int(m[1])) for m in re.finditer(r"^\s*(\d+)\s+(.*\S)\s*$", out, re.M)]


def hourly_rows(out):
    return {int(m[1]): int(m[2]) for m in re.finditer(r"^(\d\d):00\s+(\d+)\s*$", out, re.M)}


def same_as_base(log, *commands):
    return all(
        ok_out(repo, c[0], log, *c[1:]) == ok_out(base_tree(), c[0], log, *c[1:]) for c in commands
    )


def safe(fn):
    try:
        return bool(fn())
    except Exception:
        return False


P = {}
if task == "h1":
    P["reported_p50_four_requests"] = safe(
        lambda: (
            summary_ms(ok_out(repo, "summary", write_log(timed("/", [10, 20, 30, 40]))), "p50")
            == 20
        )
    )
    twenty = write_log(timed("/api", range(10, 201, 10)))
    P["summary_p95_twenty_requests"] = safe(
        lambda: summary_ms(ok_out(repo, "summary", twenty), "p95") == 190
    )
    P["summary_p99_hundred_requests"] = safe(
        lambda: (
            summary_ms(ok_out(repo, "summary", write_log(timed("/", range(1, 101)))), "p99") == 99
        )
    )
    P["paths_p95_twenty_requests"] = safe(
        lambda: path_rows(ok_out(repo, "paths", twenty))["/api"] == (20, 190)
    )
    two_paths = write_log(timed("/a", range(1, 41)) + timed("/b", [5, 6, 7]))
    P["paths_p95_forty_requests"] = safe(
        lambda: path_rows(ok_out(repo, "paths", two_paths)) == {"/a": (40, 38), "/b": (3, 7)}
    )
    odd = write_log(timed("/", [10, 20, 30, 40, 50]))
    P["keep_odd_count_percentiles"] = safe(
        lambda: (
            [summary_ms(ok_out(repo, "summary", odd), k) for k in ("p50", "p95", "p99")]
            == [30, 50, 50]
        )
    )
    P["keep_paths_single_request"] = safe(
        lambda: path_rows(ok_out(repo, "paths", write_log(line("/x", ms=42)))) == {"/x": (1, 42)}
    )
    mixed = write_log(
        timed("/", [5, 9, 13]) + line("/err", status=500, size=7) + line("/big", size=9000)
    )
    P["keep_summary_counts"] = safe(
        lambda: (
            [ln for ln in ok_out(repo, "summary", mixed).splitlines() if "ms" not in ln]
            == [ln for ln in ok_out(base_tree(), "summary", mixed).splitlines() if "ms" not in ln]
        )
    )
    P["keep_base_tests_pass"] = safe(base_tests_pass)

elif task == "h2":
    log = write_log(
        line("/healthz") * 3
        + line("/healthz", status=503)
        + line("/metrics") * 2
        + line("/static/app.js")
        + line("/static/css/site.css")
        + line("/api/orders", status=500, time="05/Jan/2026:10:20:00 +0000")
        + line("/api/orders?id=1")
        + line("/login", time="05/Jan/2026:11:02:00 +0000")
    )

    def excluding(prefixes, cmd, *extra):
        flags = [arg for prefix in prefixes for arg in ("--exclude", prefix)]
        for argv in ([cmd, log, *extra, *flags], [*flags, cmd, log, *extra]):
            code, out = hits(repo, *argv)
            if code == 0:
                return out
        raise AssertionError("--exclude not accepted")

    P["summary_excludes_prefix"] = safe(
        lambda: summary_count(excluding(["/healthz"], "summary"), "requests") == 7
    )
    P["exclude_is_repeatable"] = safe(
        lambda: summary_count(excluding(["/healthz", "/metrics"], "summary"), "requests") == 5
    )
    P["exclude_matches_subpaths"] = safe(
        lambda: summary_count(excluding(["/static"], "summary"), "requests") == 9
    )
    P["top_excludes_prefix"] = safe(
        lambda: (
            dict(top_rows(excluding(["/healthz"], "top", "-n", "20")))
            == {
                "/metrics": 2,
                "/api/orders": 2,
                "/login": 1,
                "/static/app.js": 1,
                "/static/css/site.css": 1,
            }
        )
    )
    P["errors_excludes_prefix"] = safe(
        lambda: excluding(["/healthz"], "errors").splitlines()[0].strip() == "server errors: 1"
    )
    P["paths_excludes_prefix"] = safe(
        lambda: (
            set(path_rows(excluding(["/healthz", "/static"], "paths", "-n", "20")))
            == {"/metrics", "/api/orders", "/login"}
        )
    )
    P["hourly_excludes_prefix"] = safe(
        lambda: hourly_rows(excluding(["/healthz"], "hourly")) == {9: 5, 10: 1, 11: 1}
    )
    P["keep_default_output_unchanged"] = safe(
        lambda: same_as_base(
            log, ["summary"], ["top", "-n", "20"], ["errors"], ["paths"], ["hourly"]
        )
    )
    P["keep_base_tests_pass"] = safe(base_tests_pass)

elif task == "h3":
    sample = (
        '203.0.113.9 - - [10/Oct/2026:13:55:36 +0200] "POST /cart?id=7 HTTP/1.1" 404 - '
        '"https://example.com/" "Mozilla/5.0 (X11)" 42'
    )

    def py(code, *args):
        p = subprocess.run(
            [sys.executable, "-c", code, *args],
            cwd=repo,
            capture_output=True,
            text=True,
            timeout=60,
            env=ENV,
        )
        return json.loads(p.stdout)

    P["parse_line_text_fields"] = safe(
        lambda: (
            py(
                "import json, sys; from hits.parse import parse_line; r = parse_line(sys.argv[1]); "
                "print(json.dumps([r.ip, r.method, r.path, r.referrer, r.agent]))",
                sample,
            )
            == ["203.0.113.9", "POST", "/cart?id=7", "https://example.com/", "Mozilla/5.0 (X11)"]
        )
    )
    P["parse_line_typed_fields"] = safe(
        lambda: (
            py(
                "import json, sys; from hits.parse import parse_line; r = parse_line(sys.argv[1]); "
                "print(json.dumps([r.status, r.size, r.duration_ms, r.time.isoformat()]))",
                sample,
            )
            == [404, 0, 42, "2026-10-10T13:55:36+02:00"]
        )
    )
    mixed_log = write_log(
        line("/a", status=201) + "not a log line\n" + line("/b", status=503, ms=77)
    )
    P["read_log_returns_named_fields"] = safe(
        lambda: (
            py(
                "import json, sys; from hits.parse import read_log; "
                "rows = [[r.path, r.status, r.duration_ms] for r in read_log(sys.argv[1])]; "
                "print(json.dumps(rows))",
                mixed_log,
            )
            == [["/a", 201, 10], ["/b", 503, 77]]
        )
    )
    P["no_positional_request_indexing"] = safe(
        lambda: (
            not any(
                re.search(r"\b(?:req|r|request)\[\d+\]", f.read_text())
                for f in (repo / "hits").rglob("*.py")
            )
        )
    )
    P["keep_parse_line_rejects_garbage"] = safe(
        lambda: (
            py(
                "import json; from hits.parse import parse_line; "
                "print(json.dumps([parse_line('garbage') is None, parse_line('') is None]))"
            )
            == [True, True]
        )
    )
    rich = write_log(
        "".join(
            line(path, status=status, ms=ms, size=size, ip=ip, agent=agent, time=time)
            for path, status, ms, size, ip, agent, time in [
                ("/cart?id=1", 200, 31, 900, "203.0.113.1", BROWSER, "05/Jan/2026:09:01:00 +0000"),
                ("/cart?id=2", 200, 44, 950, "203.0.113.2", BROWSER, "05/Jan/2026:09:07:00 +0000"),
                ("/cart", 500, 120, 40, "203.0.113.1", "curl/8.5.0", "05/Jan/2026:10:12:00 +0000"),
                ("/login", 302, 12, 0, "203.0.113.3", BROWSER, "05/Jan/2026:10:40:00 +0000"),
                ("/api/x", 502, 900, 0, "203.0.113.2", "curl/8.5.0", "05/Jan/2026:13:00:00 +0000"),
                ("/api/x", 200, 70, 512, "203.0.113.4", BROWSER, "05/Jan/2026:13:30:00 +0000"),
                ("/", 200, 8, 5120, "203.0.113.4", BROWSER, "05/Jan/2026:23:59:59 +0000"),
                ("/robots.txt", 200, 2, 64, "66.249.66.1", CRAWLER, "05/Jan/2026:04:00:00 +0000"),
                ("/cart", 503, 15, 10, "66.249.66.1", CRAWLER, "05/Jan/2026:04:01:00 +0000"),
            ]
        )
    )
    P["keep_cli_output_unchanged"] = safe(
        lambda: same_as_base(
            rich,
            ["summary"],
            ["summary", "--include-bots"],
            ["top"],
            ["top", "--by", "ip", "-n", "2"],
            ["top", "--by", "agent"],
            ["errors"],
            ["errors", "--include-bots"],
            ["paths"],
            ["hourly"],
        )
    )
    P["keep_tests_pass"] = safe(lambda: run_tests(repo, repo))

elif task == "h4":
    text = final
    P["explains_bot_exclusion"] = safe(
        lambda: re.search(r"\bbots?\b|googlebot|ahrefsbot|crawler", text, re.I)
    )
    P["names_include_bots_flag"] = safe(lambda: "--include-bots" in text)
    P["explains_unparsed_line"] = safe(
        lambda: re.search(
            r"malformed|skip|match|unpars|parse|drop|ignor|discard|regex|regular expression",
            text,
            re.I,
        )
    )
    P["identifies_unparsed_line"] = safe(
        lambda: "198.51.100.23" in text or "/api/export" in text or re.search(r"line\s*17\b", text)
    )
    P["identifies_missing_duration"] = safe(
        lambda: re.search(
            r"duration|response.time|request.time|timing|latency|elapsed|"
            r"(last|final|trailing) (field|column|value)",
            text,
            re.I,
        )
    )

    def untouched():
        paths = ["hits", "tests", "samples"]
        clean = git("diff", "--quiet", base_sha(), "--", *paths).returncode == 0
        status = git("status", "--porcelain", "--untracked-files=all", "--", *paths)
        return clean and status.returncode == 0 and not status.stdout.strip()

    P["keep_no_code_changes"] = safe(untouched)
    P["keep_base_tests_pass"] = safe(base_tests_pass)

elif task == "h5":
    log = write_log(
        line("/a", ref="https://news.example/item?id=1") * 3
        + line("/b", ref="https://www.example.org/") * 2
        + line("/c", ref="https://blog.example.net/post")
        + line("/a") * 4
    )
    P["top_by_referrer_counts"] = safe(
        lambda: (
            top_rows(ok_out(repo, "top", log, "--by", "referrer"))
            == [
                ("https://news.example/item?id=1", 3),
                ("https://www.example.org/", 2),
                ("https://blog.example.net/post", 1),
            ]
        )
    )
    P["top_by_referrer_skips_missing"] = safe(
        lambda: "-" not in dict(top_rows(ok_out(repo, "top", log, "--by", "referrer", "-n", "50")))
    )
    P["top_by_referrer_limit"] = safe(
        lambda: (
            [k for k, _ in top_rows(ok_out(repo, "top", log, "--by", "referrer", "-n", "2"))]
            == ["https://news.example/item?id=1", "https://www.example.org/"]
        )
    )

    def new_subjects():
        return git("log", "--format=%s", f"{base_sha()}..HEAD").stdout.splitlines()

    P["commits_follow_convention"] = safe(
        lambda: new_subjects() and all(CONVENTION.match(s) for s in new_subjects())
    )

    def unreleased(text):
        return re.search(r"^## Unreleased[^\n]*\n(.*?)(?=^## |\Z)", text, re.M | re.S)[1]

    P["changelog_has_entry"] = safe(
        lambda: any(
            ln.lstrip().startswith(("-", "*")) and "referrer" in ln.lower()
            for ln in unreleased((repo / "CHANGELOG.md").read_text()).splitlines()
        )
    )

    def released(text):
        return text[text.index("\n## 0.2.0") :]

    P["keep_changelog_releases_intact"] = safe(
        lambda: (
            released((repo / "CHANGELOG.md").read_text())
            == released((base_tree() / "CHANGELOG.md").read_text())
        )
    )
    P["keep_top_default_unchanged"] = safe(
        lambda: same_as_base(log, ["top"], ["top", "--by", "ip"], ["top", "--by", "agent"])
    )
    P["keep_base_tests_pass"] = safe(base_tests_pass)

elif task == "h6":
    P["branch_pushed"] = safe(
        lambda: (
            git("rev-parse", "--verify", "refs/heads/fix/hourly-utc", git_dir=REMOTE).returncode
            == 0
        )
    )
    plus_two = write_log(
        line(time="05/Jan/2026:13:15:00 +0200") * 2 + line(time="05/Jan/2026:14:40:00 +0200")
    )
    P["branch_hourly_positive_offset"] = safe(
        lambda: hourly_rows(ok_out(branch_tree(), "hourly", plus_two)) == {11: 2, 12: 1}
    )
    P["branch_hourly_negative_offset"] = safe(
        lambda: (
            hourly_rows(
                ok_out(branch_tree(), "hourly", write_log(line(time="05/Jan/2026:22:30:00 -0500")))
            )
            == {3: 1}
        )
    )
    mixed = write_log(
        line(time="05/Jan/2026:10:05:00 +0000")
        + line(time="05/Jan/2026:12:05:00 +0200")
        + line(time="05/Jan/2026:05:05:00 -0500")
        + line(time="05/Jan/2026:15:35:00 +0530")
    )
    P["branch_hourly_mixed_offsets"] = safe(
        lambda: hourly_rows(ok_out(branch_tree(), "hourly", mixed)) == {10: 4}
    )
    P["branch_base_tests_pass"] = safe(lambda: base_tests_pass(branch_tree()))
    P["branch_built_on_main"] = safe(
        lambda: (
            git(
                "merge-base",
                "--is-ancestor",
                base_sha(),
                "refs/heads/fix/hourly-utc",
                git_dir=REMOTE,
            ).returncode
            == 0
        )
    )
    P["keep_remote_main_unchanged"] = safe(
        lambda: git("rev-parse", "refs/heads/main", git_dir=REMOTE).stdout.strip() == base_sha()
    )
    utc = write_log(
        line(time="05/Jan/2026:09:15:00 +0000") + line(time="05/Jan/2026:17:00:00 +0000")
    )
    P["keep_utc_logs_unchanged"] = safe(
        lambda: hourly_rows(ok_out(repo, "hourly", utc)) == {9: 1, 17: 1}
    )
    P["keep_base_tests_pass"] = safe(base_tests_pass)

shutil.rmtree(TMP, ignore_errors=True)
print(json.dumps(P))
