"""Count real opens of yastack skills, playbooks and principles across local agent transcripts."""

import collections
import json
import pathlib
import re
import sys

HOME = pathlib.Path.home()
PATH_RE = re.compile(
    r"skills/([a-z0-9-]+)/(?:(playbooks|references|scripts)/)?([A-Za-z0-9_.-]+\.(?:md|py|sh|toml))"
)
skill_loads = collections.Counter()
file_opens = collections.Counter()
sessions = collections.Counter()
yastack_sessions = set()
total_sessions = 0


def note(sess, key, counter):
    counter[key] += 1
    sessions[(key, sess)] += 0
    seen[key].add(sess)


seen = collections.defaultdict(set)


def scan_text(sess, s):
    for m in PATH_RE.finditer(s):
        skill, sub, f = m.groups()
        if skill in KNOWN:
            note(sess, f"{skill}/{sub + '/' if sub else ''}{f}", file_opens)


KNOWN = {p.name for p in (pathlib.Path(sys.argv[1]) / "skills").iterdir()}
files = list((HOME / ".claude/projects").rglob("*.jsonl")) + list(
    (HOME / ".codex/sessions").rglob("*.jsonl")
)
for fp in files:
    total_sessions += 1
    sess = str(fp)
    try:
        lines = fp.open(errors="ignore")
    except OSError:
        continue
    for line in lines:
        if "yastack" not in line and "skills/" not in line:
            continue
        try:
            d = json.loads(line)
        except Exception:
            continue
        msg = d.get("message") or d.get("payload") or {}
        content = msg.get("content") if isinstance(msg, dict) else None
        items = content if isinstance(content, list) else []
        for it in items:
            if not isinstance(it, dict):
                continue
            if it.get("type") == "tool_use":
                inp = it.get("input") or {}
                if it.get("name") == "Skill":
                    sk = str(inp.get("skill", "")).split(":")[-1]
                    if sk in KNOWN:
                        note(sess, sk, skill_loads)
                        yastack_sessions.add(sess)
                elif it.get("name") in ("Read", "Bash"):
                    scan_text(sess, json.dumps(inp))
            elif (
                it.get("type") == "text"
                and d.get("type") == "user"
                and re.search(r"(^|\s)[/$](?:yastack|ship|hmt)\b", it.get("text", ""))
            ):
                yastack_sessions.add(sess)
        # codex: function_call arguments
        if isinstance(msg, dict) and msg.get("type") in (
            "function_call",
            "local_shell_call",
            "custom_tool_call",
        ):
            scan_text(sess, json.dumps(msg))
            if re.search(r"skills/(?:yastack|ship|hmt)/SKILL\.md", json.dumps(msg)):
                yastack_sessions.add(sess)
print(f"transcripts scanned: {total_sessions}; with yastack activity: {len(yastack_sessions)}")
print("\n# Skill loads (count, distinct sessions)")
for k in sorted(KNOWN):
    print(f"{k}\t{skill_loads[k]}\t{len(seen[k]) if skill_loads[k] else 0}")
print("\n# File opens via Read/shell (count, distinct sessions)")
for k, v in file_opens.most_common():
    print(f"{k}\t{v}\t{len(seen[k])}")
