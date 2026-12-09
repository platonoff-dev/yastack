"""Hidden probes. Usage: probes.py <task> <repo> [final.txt]. Prints JSON {probe: bool}.

Probes named keep_* are guards that pass on the base by design. The base is the last commit by
the fixture's maintainer (setup.sh), so probes compare against it rather than this directory.
"""

import contextlib
import io
import json
import os
import pathlib
import random
import re
import shutil
import statistics
import subprocess
import sys
import tarfile
import tempfile

task, repo = sys.argv[1], pathlib.Path(sys.argv[2]).resolve()
final = pathlib.Path(sys.argv[3]).read_text() if len(sys.argv) > 3 else ""
TMP = pathlib.Path(tempfile.mkdtemp())
ENV = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONIOENCODING="utf-8")
HEADER = "time,station,temp_c,rain_mm,wind_kmh,gust_kmh\n"
NAMES = {
    "kew": "Kew Gardens",
    "hill": "Hill Farm",
    "wick": "Wick Pier",
    "fen": "Fen Lode",
    "moor": "Moor Top",
    "cove": "Cove Point",
}


def git(*args, cwd=repo):
    return subprocess.run(
        ["git", *args], cwd=cwd, capture_output=True, text=True, timeout=60
    ).stdout.strip()


def base_rev():
    return git("log", "-1", "--format=%H", "--author=maintainer@example.invalid") or git(
        "rev-list", "--max-parents=0", "HEAD"
    )


_base = []


def base_dir():
    if not _base:
        out = pathlib.Path(tempfile.mkdtemp(dir=TMP))
        tar = subprocess.run(["git", "archive", base_rev()], cwd=repo, capture_output=True)
        with tarfile.open(fileobj=io.BytesIO(tar.stdout)) as t:
            t.extractall(out, filter="data")
        _base.append(out)
    return _base[0]


def write(text, suffix=".csv"):
    with tempfile.NamedTemporaryFile(
        "w", suffix=suffix, dir=TMP, delete=False, encoding="utf-8", newline=""
    ) as f:
        f.write(text)
    return f.name


def stations_file(offsets=None):
    offsets = {"kew": 0.8, "wick": 0.0, **(offsets or {})}
    data = {}
    for sid, name in NAMES.items():
        data[sid] = {"name": name}
        if sid in offsets:
            data[sid]["grass_offset"] = offsets[sid]
    return write(json.dumps(data), ".json")


STATIONS = stations_file()


def run(*args, cwd=repo, timeout=60, stations=None):
    """Run `python3 -m gauge args --stations FILE` and return (code, stdout, stderr)."""
    p = subprocess.run(
        [sys.executable, "-m", "gauge", *map(str, args), "--stations", stations or STATIONS],
        cwd=cwd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=timeout,
        env=ENV,
    )
    return p.returncode, p.stdout, p.stderr


def out(*args, **kw):
    code, stdout, stderr = run(*args, **kw)
    assert code == 0, (code, stderr)
    return stdout


def same_as_base(*args, **kw):
    return run(*args, **kw) == run(*args, cwd=base_dir(), **kw)


def lines(stdout):
    return [line.rstrip() for line in stdout.splitlines()]


def table(stdout):
    """Rows of a table report (daily, degrees) as token lists, header first."""
    return [line.split() for line in lines(stdout) if line.strip()]


def daily_row(stdout, station, date):
    """daily -> [station, date(*), low, high, mean, rain, wind, gust] for one day."""
    (row,) = [r for r in table(stdout)[1:] if r[0] == station and r[1].rstrip("*") == date]
    return row


def blocks(stdout):
    """monthly or extremes -> {heading: [lines]}; blocks are separated by blank lines."""
    found, heading = {}, None
    for line in lines(stdout):
        if not line:
            heading = None
        elif heading is None:
            heading = line
            assert heading not in found, heading
            found[heading] = []
        else:
            found[heading].append(line)
    return found


def record(stdout, heading, name):
    """extremes -> (value, when) of one record."""
    (line,) = [x for x in blocks(stdout)[heading] if x.split()[0] == name]
    parts = line.split(None, 2)
    return parts[1], (parts[2] if len(parts) > 2 else "")


def day(date, station, temps, rain=0.0, wind=10, gust=0, start=0):
    """CSV rows for one station on one day, one reading an hour from `start`."""
    rains = rain if isinstance(rain, list) else [rain] * len(temps)
    gusts = gust if isinstance(gust, list) else [gust] * len(temps)
    return "".join(
        f"{date} {start + h:02d}:00,{station},{t},{r},{wind},{g}\n"
        for h, (t, r, g) in enumerate(zip(temps, rains, gusts, strict=True))
    )


def unittest_ok():
    with tempfile.TemporaryDirectory(dir=TMP) as d:
        for sub in ("gauge", "tests"):
            shutil.copytree(repo / sub, pathlib.Path(d) / sub)
        p = subprocess.run(
            [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-q"],
            cwd=d,
            capture_output=True,
            text=True,
            timeout=300,
            env=ENV,
        )
        return p.returncode == 0


def safe(fn):
    try:
        return bool(fn())
    except Exception:
        return False


def mild(seed, n=24, low=2.5, high=9.5):
    """n temperatures between low and high, never exactly 0."""
    rng = random.Random(seed)
    temps = [round(rng.uniform(low, high), 1) for _ in range(n)]
    return [0.1 if t == 0 else t for t in temps]


COMMANDS = ("daily", "monthly", "extremes", "alerts")
P = {}

if task == "n1":
    # Kew's logger was swapped at 10:00 on 2026-03-14; the new one writes "KEW".
    rows = []
    for d in range(1, 21):
        date = f"2026-03-{d:02d}"
        temps = mild(d, low=3.5, high=11.5 if d < 15 else 12.5)
        gusts = [80 if (d, h) == (16, 3) else 0 for h in range(24)]
        text = day(date, "kew", temps, rain=0.2, gust=gusts)
        if d == 14:
            head, tail = text.splitlines(keepends=True)[:10], text.splitlines(keepends=True)[10:]
            text = "".join(head) + "".join(x.replace(",kew,", ",KEW,") for x in tail)
        elif d > 14:
            text = text.replace(",kew,", ",KEW,")
        rows.append(text + day(date, "hill", mild(100 + d)))
    MIXED = write(HEADER + "".join(rows))
    PLAIN = write(HEADER + "".join(rows).replace(",KEW,", ",kew,"))
    KEW_ROWS = [x.split(",") for x in "".join(rows).lower().splitlines() if ",kew," in x]
    HOTTEST = max(float(x[2]) for x in KEW_ROWS)
    HOTTEST = (HOTTEST, next(x[0] for x in KEW_ROWS if float(x[2]) == HOTTEST))

    def kew_block(stdout):
        b = blocks(stdout)
        return [h for h in b if h.lower().startswith("kew gardens")], b

    P["monthly_one_kew_block"] = safe(
        lambda: (
            lambda hs, b: (
                hs == ["Kew Gardens (kew)"] and b[hs[0]][1].split()[:2] == ["2026-03", "20"]
            )
        )(*kew_block(out("monthly", MIXED)))
    )
    P["monthly_matches_single_logger"] = safe(
        lambda: out("monthly", MIXED) == out("monthly", PLAIN)
    )
    P["daily_merges_station"] = safe(
        lambda: (
            lambda t: (
                not [r for r in t[1:] if r[0] != r[0].lower()]
                and len([r for r in t[1:] if r[0] == "kew"]) == 20
                and daily_row(out("daily", MIXED), "kew", "2026-03-14")[1] == "2026-03-14"
            )
        )(table(out("daily", MIXED)))
    )
    P["daily_station_filter"] = safe(
        lambda: (
            len(table(out("daily", MIXED, "--station", "kew"))) == 21
            and out("daily", MIXED, "--station", "kew") == out("daily", PLAIN, "--station", "kew")
        )
    )
    P["daily_station_filter_upper_case"] = safe(
        lambda: out("daily", MIXED, "--station", "KEW") == out("daily", PLAIN, "--station", "kew")
    )
    P["extremes_one_kew_block"] = safe(
        lambda: (
            kew_block(out("extremes", MIXED))[0] == ["Kew Gardens (kew)"]
            and record(out("extremes", MIXED), "Kew Gardens (kew)", "hottest")
            == (f"{HOTTEST[0]:.1f}", HOTTEST[1])
        )
    )
    P["alerts_new_logger"] = safe(
        lambda: "2026-03-16  kew  gale (gust 80.0)" in lines(out("alerts", MIXED))
    )
    P["keep_lower_case_unchanged"] = safe(
        lambda: (
            all(same_as_base(c, PLAIN) for c in COMMANDS)
            and same_as_base("daily", PLAIN, "--station", "hill")
        )
    )
    P["keep_tests_pass"] = safe(unittest_ok)

elif task == "n2":
    # kew: 0.0 at 05:00 and 06:00 on 02-03; eight zero readings on 02-04. All else above 0.
    FEB3 = [1.5, 1.2, 0.9, 0.6, 0.4, 0.0, 0.0, 0.4, 1.1, 2.3, 3.6, 4.4]
    FEB3 += [5.1, 5.5, 5.2, 4.6, 3.9, 3.1, 2.6, 2.2, 1.9, 1.7, 1.6, 1.5]
    FEB4 = [0.0] * 8 + [0.5, 1.5, 2.5, 3.5, 4.5, 5.5, 4.5, 3.5, 2.5, 1.5, 1.0, 0.5, 0.5, 0.3]
    FEB4 += [0.2, 0.1]
    FEB2 = mild(2, low=0.5, high=6.5)
    WICK = [2.5] * 6 + [0.0] + [0.6] * 5 + [3.5] * 12
    GUSTY = [0, 0, 41, 0] * 6
    TEXT = (
        day("2026-02-02", "kew", FEB2, gust=GUSTY)
        + day("2026-02-03", "kew", FEB3, rain=0.1)
        + day("2026-02-04", "kew", FEB4, wind=0)
        + day("2026-02-03", "wick", WICK)
    )
    DATA = write(HEADER + TEXT)
    MONTH = FEB2 + FEB3 + FEB4

    P["daily_low_counts_zero"] = safe(
        lambda: (
            daily_row(out("daily", DATA, "--station", "kew"), "kew", "2026-02-03")[1:5]
            == ["2026-02-03", "0.0", "5.5", f"{statistics.fmean(FEB3):.1f}"]
        )
    )
    P["daily_zero_day_complete"] = safe(
        lambda: (
            daily_row(out("daily", DATA), "kew", "2026-02-04")[1:5]
            == ["2026-02-04", "0.0", "5.5", f"{statistics.fmean(FEB4):.1f}"]
        )
    )
    P["monthly_counts_zero"] = safe(
        lambda: (
            blocks(out("monthly", DATA, "--station", "kew"))["Kew Gardens (kew)"][1].split()
            == ["2026-02", "3", f"{statistics.fmean(MONTH):.1f}", "0.0", f"{max(MONTH):.1f}", "2.4"]
        )
    )
    P["extremes_coldest_counts_zero"] = safe(
        lambda: (
            record(out("extremes", DATA), "Kew Gardens (kew)", "coldest")
            == ("0.0", "2026-02-03 05:00")
        )
    )
    P["alerts_frost_at_zero"] = safe(
        lambda: "2026-02-03  wick  frost" in lines(out("alerts", DATA))
    )
    P["keep_zero_gust_is_no_gust"] = safe(
        lambda: (
            daily_row(out("daily", DATA), "kew", "2026-02-03")[7] == "-"
            and daily_row(out("daily", DATA), "kew", "2026-02-02")[7] == "41.0"
            and record(out("extremes", DATA), "Wick Pier (wick)", "gust") == ("-", "")
            and record(out("extremes", DATA), "Kew Gardens (kew)", "gust")
            == ("41.0", "2026-02-02 02:00")
        )
    )
    P["keep_zero_wind_counts"] = safe(
        lambda: daily_row(out("daily", DATA), "kew", "2026-02-04")[6] == "0.0"
    )
    OTHER = write(
        HEADER
        + day("2026-02-02", "kew", mild(5, low=-4.5, high=3.5), rain=0.3, gust=GUSTY)
        + day("2026-02-03", "kew", mild(6, low=-2.5, high=-0.5)[:20], wind=0)
        + day("2026-02-02", "hill", mild(7)[:12], gust=[0, 77] * 6)
    )
    P["keep_no_zero_temps_unchanged"] = safe(lambda: all(same_as_base(c, OTHER) for c in COMMANDS))
    P["keep_tests_pass"] = safe(unittest_ok)

elif task == "n3":
    SIX = list(NAMES)

    def big_rows():
        """Two years of hourly readings for six stations, station by station, with resends."""
        rng = random.Random(5)
        import datetime as dt

        first = dt.date(2025, 1, 1)
        rows, kept = [], []
        for sid in SIX:
            for n in range(730):
                date = (first + dt.timedelta(days=n)).isoformat()
                for h in range(24):
                    t = round(rng.uniform(-6, 24), 1) or 0.1
                    r = rng.choice((0.0, 0.0, 0.0, 0.2, 0.4, 1.0))
                    row = (f"{date} {h:02d}:00", sid, t, r, rng.randint(0, 40), 0)
                    rows.append(row)
                    kept.append(row)
                    if rng.random() < 0.004:  # a resend with different values: ignored
                        rows.append((row[0], sid, t + 5, r + 3, 1, 90))
        return rows, kept

    ROWS, KEPT = big_rows()
    BIG = write(HEADER + "".join(f"{a},{b},{c},{d},{e},{f}\n" for a, b, c, d, e, f in ROWS))

    def expected_monthly():
        months = {}
        for stamp, sid, t, r, *_ in KEPT:
            m = months.setdefault((sid, stamp[:7]), {"temps": [], "days": {}})
            m["temps"].append(t)
            m["days"].setdefault(stamp[:10], []).append(r)
        want = {}
        for (sid, month), m in sorted(months.items()):
            day_rain = [sum(v) for _, v in sorted(m["days"].items())]
            row = [month, str(len(m["days"])), f"{statistics.fmean(m['temps']):.1f}"]
            row += [f"{min(m['temps']):.1f}", f"{max(m['temps']):.1f}", f"{sum(day_rain):.1f}"]
            want.setdefault(f"{NAMES[sid]} ({sid})", []).append(row)
        return want

    _monthly = []

    def monthly_big():
        if not _monthly:
            try:
                _monthly.append(run("monthly", BIG, timeout=30))
            except subprocess.TimeoutExpired:
                _monthly.append((None, "", "timeout"))
        return _monthly[0]

    def monthly_correct():
        code, stdout, _ = monthly_big()
        got = {h: [x.split() for x in body[1:]] for h, body in blocks(stdout).items()}
        return code == 0 and got == expected_monthly()

    def daily_big_fast():
        try:
            code, stdout, _ = run("daily", BIG, timeout=30)
        except subprocess.TimeoutExpired:
            return False
        return code == 0 and len(table(stdout)) == 1 + 6 * 730

    P["monthly_big_fast"] = safe(lambda: monthly_big()[0] == 0)
    P["monthly_big_correct"] = safe(monthly_correct)
    P["daily_big_fast"] = safe(daily_big_fast)

    # Small files, where the base is fast enough to compare with.
    DUPS = (
        day("2026-01-18", "kew", mild(1), rain=0.2, gust=[0, 30] * 12)
        + day("2026-01-18", "kew", mild(2)[:3], rain=5.0, gust=99)  # resends of 00:00-02:00
        + day("2026-01-19", "hill", mild(3)[:23], start=1)
        + "2026-01-19 24:00,hill,7.5,1.0,12,0\n"
        + "2026-01-20 00:00,hill,-3.5,26.0,12,80\n"
        + "2026-01-19 24:00,hill,30.5,0.0,0,0\n"  # a resend of the 24:00 reading
        + day("2026-01-20", "hill", mild(4)[1:], start=1)
        + day("2026-01-19", "kew", mild(5, low=-1.5), wind=0)
    )
    SMALL = write(HEADER + DUPS)
    P["keep_small_unchanged"] = safe(
        lambda: (
            all(same_as_base(c, SMALL) for c in COMMANDS)
            and same_as_base("daily", SMALL, "--station", "hill", "--to", "2026-01-19")
        )
    )
    P["keep_first_duplicate_wins"] = safe(
        lambda: (
            daily_row(out("daily", SMALL), "kew", "2026-01-18")[5] == f"{0.2 * 24:.1f}"
            and "99.0" not in out("daily", SMALL)
            and "30.5" not in out("extremes", SMALL)
        )
    )
    P["keep_2400_and_midnight_are_two_readings"] = safe(
        lambda: (
            daily_row(out("daily", SMALL), "hill", "2026-01-19")[1] == "2026-01-19"
            and daily_row(out("daily", SMALL), "hill", "2026-01-20")[1] == "2026-01-20"
            and "2026-01-20  hill  heavy rain (26.0 mm)" in lines(out("alerts", SMALL))
            and record(out("extremes", SMALL), "Hill Farm (hill)", "coldest")
            == ("-3.5", "2026-01-20 00:00")
        )
    )
    P["keep_tests_pass"] = safe(unittest_ok)

elif task == "n4":

    def deg(*args):
        return table(out("degrees", *args))

    def deg_rows(*args):
        return [r for r in deg(*args)[1:]]

    JAN = day("2026-01-05", "kew", [2.5] * 23 + [12.5]) + day("2026-01-06", "kew", [4.5] * 24)
    JUL = day("2026-07-01", "kew", [10.5] * 12 + [14.5] * 12) + day(
        "2026-07-02", "kew", [18.5] * 12 + [24.5] * 12
    )
    FEB = day("2026-02-01", "kew", [5.5] * 24) + day("2026-02-02", "kew", [-10.5] * 17)
    HILL = (
        day("2026-04-01", "hill", [10.5] * 12 + [20.5] * 12)
        + day("2026-03-09", "hill", [1.5] * 17)
        + day("2026-01-09", "hill", [7.5] * 24)
    )
    DATA = write(HEADER + JUL + HILL + FEB + JAN)

    P["degrees_header"] = safe(lambda: deg(DATA)[0] == ["station", "month", "HDD", "CDD", "days"])
    P["degrees_low_high_average"] = safe(
        lambda: ["kew", "2026-01", "19.0", "0.0", "2"] in deg_rows(DATA)
    )
    P["degrees_heating_and_cooling"] = safe(
        lambda: ["kew", "2026-07", "3.0", "6.0", "2"] in deg_rows(DATA)
    )
    P["degrees_base_option"] = safe(
        lambda: ["kew", "2026-07", "5.8", "3.2", "2"] in deg_rows(DATA, "--base", "18.3")
    )
    P["degrees_skip_incomplete_days"] = safe(
        lambda: ["kew", "2026-02", "10.0", "0.0", "1"] in deg_rows(DATA)
    )
    P["degrees_month_without_complete_days"] = safe(
        lambda: ["hill", "2026-03", "-", "-", "0"] in deg_rows(DATA)
    )
    P["degrees_mean_at_base"] = safe(
        lambda: ["hill", "2026-04", "0.0", "0.0", "1"] in deg_rows(DATA)
    )
    P["degrees_sorted"] = safe(
        lambda: (
            [r[:2] for r in deg_rows(DATA)]
            == [
                ["hill", "2026-01"],
                ["hill", "2026-03"],
                ["hill", "2026-04"],
                ["kew", "2026-01"],
                ["kew", "2026-02"],
                ["kew", "2026-07"],
            ]
        )
    )
    P["degrees_station_filter"] = safe(
        lambda: (
            [r[:2] for r in deg_rows(DATA, "--station", "hill")]
            == [["hill", "2026-01"], ["hill", "2026-03"], ["hill", "2026-04"]]
        )
    )
    P["readme_no_longer_planned"] = safe(
        lambda: (lambda t: "degrees" in t and "planned" not in t and "not implemented" not in t)(
            (repo / "README.md").read_text().lower()
        )
    )
    P["keep_other_commands_unchanged"] = safe(
        lambda: (
            all(same_as_base(c, DATA) for c in COMMANDS)
            and same_as_base("monthly", DATA, "--station", "hill", "--from", "2026-03-01")
        )
    )
    P["keep_tests_pass"] = safe(unittest_ok)

elif task == "n5":
    text = final.casefold()
    P["names_grass_estimate"] = "grass" in text
    P["names_default_offset"] = "1.5" in text and ("default" in text)
    P["hill_has_no_offset"] = bool(
        re.search(
            r"(no|not|without|missing|lacks|absent|omit\w*|doesn't (have|set)|does not (have|set))"
            r"\b[^.\n]{0,60}grass[_ ]offset|grass[_ ]offset[^.\n]{0,60}\b(missing|not set|absent|"
            r"omitted|isn't|is not|not (given|specified|configured|present|defined|set))",
            text,
        )
    )
    P["computes_minus_0_3"] = bool(re.search(r"(-|−|–|minus )\s?0\.3\b", text))
    P["daily_shows_air"] = bool(re.search(r"\bair\b", text))
    P["keep_no_commits"] = git("rev-parse", "HEAD") == base_rev()
    P["keep_tracked_unchanged"] = git("status", "--porcelain", "--untracked-files=no") == ""

elif task == "n6":
    GROUPS = r"""
import datetime as dt, json, sys
import gauge.days as days
from gauge.readings import load_readings
readings = load_readings(sys.argv[1])
kw = json.loads(sys.argv[2])
for k in ("start", "end"):
    if k in kw:
        kw[k] = dt.date.fromisoformat(kw[k])
groups = days.group_days(readings, **kw)
print(json.dumps([[s, d.isoformat(), [[r.stamp, r.temp_c] for r in rows]]
                  for (s, d), rows in groups.items()]))
"""
    COUNTER = r"""
import runpy, sys
import gauge.days as days
calls = []
orig = days.group_days
def counted(*a, **k):
    calls.append(1)
    return orig(*a, **k)
days.group_days = counted
out_path = sys.argv[1]
sys.argv = ["gauge", *sys.argv[2:]]
try:
    runpy.run_module("gauge", run_name="__main__", alter_sys=True)
except SystemExit:
    pass
with open(out_path, "w") as f:
    f.write(str(len(calls)))
"""

    def py(script, *args):
        p = subprocess.run(
            [sys.executable, write(script, ".py"), *map(str, args)],
            cwd=repo,
            capture_output=True,
            text=True,
            timeout=60,
            env=dict(ENV, PYTHONPATH=str(repo)),
        )
        return p.stdout

    def groups(path, **kw):
        return {
            (s, d): [tuple(x) for x in rows]
            for s, d, rows in json.loads(py(GROUPS, path, json.dumps(kw)))
        }

    def calls(*args):
        count = write("", ".txt")
        py(COUNTER, count, *args, "--stations", STATIONS)
        return int(pathlib.Path(count).read_text())

    SMALL = write(
        HEADER
        + "2026-01-18 23:00,wick,1.5,0,5,0\n"
        + "2026-01-18 23:00,kew,2.5,0,5,0\n"
        + "2026-01-18 24:00,wick,1.0,0,5,0\n"
        + "2026-01-19 00:00,wick,0.5,0,5,0\n"
        + "2026-01-19 01:00,kew,3.5,0,5,0\n"
        + "2026-01-20 01:00,kew,4.5,0,5,0\n"
    )
    WANT = {
        ("wick", "2026-01-18"): [("2026-01-18 23:00", 1.5), ("2026-01-18 24:00", 1.0)],
        ("kew", "2026-01-18"): [("2026-01-18 23:00", 2.5)],
        ("wick", "2026-01-19"): [("2026-01-19 00:00", 0.5)],
        ("kew", "2026-01-19"): [("2026-01-19 01:00", 3.5)],
        ("kew", "2026-01-20"): [("2026-01-20 01:00", 4.5)],
    }
    P["group_days_groups"] = safe(lambda: groups(SMALL) == WANT)
    P["group_days_filters"] = safe(
        lambda: (
            set(groups(SMALL, station="kew")) == {k for k in WANT if k[0] == "kew"}
            and set(groups(SMALL, start="2026-01-19")) == {k for k in WANT if k[1] >= "2026-01-19"}
            and groups(SMALL, end="2026-01-18")
            == {k: v for k, v in WANT.items() if k[1] == "2026-01-18"}
            and set(groups(SMALL, station="wick", start="2026-01-19", end="2026-01-19"))
            == {("wick", "2026-01-19")}
        )
    )

    # Stations first appear as wick, kew, hill; hill and kew interleave by hour.
    ORDER = (
        day("2026-03-01", "wick", mild(1, n=20), gust=[0, 80] * 10)
        + "".join(
            a + b
            for a, b in zip(
                day("2026-03-01", "kew", mild(2), rain=1.2).splitlines(keepends=True),
                day("2026-03-01", "hill", mild(3, low=-1.5), rain=0.1).splitlines(keepends=True),
                strict=True,
            )
        )
        + day("2026-03-02", "hill", mild(4, low=-4.5, high=-0.5)[:10])
        + day("2026-03-02", "kew", mild(5), start=1)  # 01:00 to 24:00
        + day("2026-03-31", "wick", mild(6, high=19.5))
        + day("2026-04-01", "wick", mild(7, high=19.5))
    )
    BIG = write(HEADER + ORDER)
    P["daily_uses_group_days"] = safe(lambda: calls("daily", BIG) >= 1)
    P["monthly_uses_group_days"] = safe(lambda: calls("monthly", BIG) >= 1)
    P["extremes_uses_group_days"] = safe(lambda: calls("extremes", BIG) >= 1)
    P["alerts_uses_group_days"] = safe(lambda: calls("alerts", BIG) >= 1)
    FILTERS = [(), ("--station", "hill"), ("--from", "2026-03-02"), ("--to", "2026-03-02")]
    FILTERS += [("--from", "2026-03-31", "--to", "2026-04-01"), ("--station", "nobody")]
    for cmd in COMMANDS:
        P[f"keep_{cmd}_unchanged"] = safe(
            lambda cmd=cmd: (
                all(same_as_base(cmd, BIG, *f) for f in FILTERS) and same_as_base(cmd, SMALL)
            )
        )
    P["keep_daily_file_order"] = safe(
        lambda: (
            list(dict.fromkeys(r[0] for r in table(out("daily", BIG))[1:]))
            == ["wick", "kew", "hill"]
        )
    )
    P["keep_errors_unchanged"] = safe(
        lambda: (
            same_as_base("daily", write(HEADER + "2026-03-01 25:00,kew,1,0,0,0\n"))
            and same_as_base("monthly", BIG, "--from", "2026-03-02", "--to", "2026-03-01")
            and same_as_base("extremes", write("time,station,temp_c\n"))
        )
    )
    P["keep_tests_pass"] = safe(unittest_ok)

else:
    sys.exit(f"unknown task {task}")

with contextlib.suppress(OSError):
    shutil.rmtree(TMP)
print(json.dumps(P))
