#!/usr/bin/env python3
"""Validate yastack invariants. See AGENTS.md#invariants."""

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILLS = ROOT / "skills"
INTERNAL_SKILLS = [ROOT / ".agents" / "skills", ROOT / ".claude" / "skills"]
PLUGIN = "yastack"
ENTRY = "ship"
# Skills only the user runs explicitly. They disable model/implicit invocation; no route names them.
USER_ONLY = {"ambition-audit"}
# Skills the user starts by name. A user-only flag would also block "use ship" in the middle of a
# message and in a brief for another agent, so the description carries the limit instead.
ENTRY_POINTS = {ENTRY, "hmt"}
NAMED_ONLY = re.compile(r"^Explicit-only: load it only when\b.*\bnames it\b.*\bnever load it\b")
# Codex 0.176+ lists skills by name alone, so it matches an entry point to any idea or task and
# never sees the description's limit. A policy file stops that, and "use hmt" in a message still
# loads it.
CODEX_GUARDED = USER_ONLY | ENTRY_POINTS
# The one route into an entry point: a finished discussion turns into the work.
ENTRY_ROUTES = {("hmt", ENTRY)}
PRINCIPLES = "principles"
LINK = re.compile(r"\]\(([^)#\s]+)(?:#[^)]*)?\)")
FENCE = re.compile(r"^```.*?^```", re.M | re.S)
ITEM = re.compile(r"^- \*\*[^*]+\*\* \(`([a-z0-9-]+)`\)\.", re.M)
PRINCIPLE_ITEM = re.compile(r"^- \[[^\]]+\]\(([a-z0-9-]+)\.md\)\.", re.M)
SKILL_NAME = re.compile(r"`([a-z0-9-]+)`")
UP_PATH = re.compile(r"(?<![\w./])(?:\.\./)+[^\s)`'\"]+")
PRINCIPLE_REF = re.compile(r"((?:`[a-z0-9-]+`(?:,? and |,? or |, ))*`[a-z0-9-]+`) principles?\b")
TODOLIST = re.compile(r"\btodo[ -]?lists?\b", re.I)
IMPLICIT_FALSE = re.compile(
    r"^policy\s*:\s*\n(?:[ \t]+[^\n]*\n)*?[ \t]+allow_implicit_invocation\s*:\s*false\s*$",
    re.M,
)
READ_PLAYBOOK = re.compile(r"\bopen and read\b", re.I)
SKILL_REF = re.compile(r"`([a-z0-9-]+)` skill\b")
# Skills a step may name that ship with a harness, not with yastack.
EXTERNAL_SKILLS = {"code-review"}
MAX_DESCRIPTION = 450
LONG_DASH = "\u2014"
# Names that only one of the agents knows. Say the capability instead.
HARNESS_ISMS = re.compile(r"subagent_type|TodoWrite|~/\.cursor|\.mdc\b|\byastack:[a-z]")
# Another agent runs as a T3 Code delegate. A headless CLI run is invisible in the thread.
HEADLESS = re.compile(r"\b(?:claude (?:-p|--print)|codex (?:exec|review)|agy -)")

errors = []


def frontmatter(path):
    text = path.read_text()
    if not text.startswith("---\n"):
        return None
    end = text.find("\n---\n", 4)
    if end == -1:
        return None
    fields = {}
    for line in text[4:end].splitlines():
        if line and not line[0].isspace() and ":" in line:
            key, value = line.split(":", 1)
            fields[key.strip()] = value.strip().strip("\"'")
    return fields


def section(text, heading):
    match = re.search(rf"^## {heading}\n(.*?)(?=^## |\Z)", text, re.M | re.S)
    if not match:
        errors.append(f"skills/{ENTRY}/SKILL.md: missing '## {heading}' section")
        return set()
    return set(ITEM.findall(match.group(1)))


def rel(path):
    return path.relative_to(ROOT)


def check_manifests():
    manifests = [
        ROOT / ".claude-plugin" / "plugin.json",
        ROOT / ".antigravity-plugin" / "plugin.json",
        ROOT / ".codex-plugin" / "plugin.json",
    ]
    for path in manifests:
        if not path.is_file():
            errors.append(f"{rel(path)}: missing plugin manifest")
            continue
        try:
            data = json.loads(path.read_text())
        except json.JSONDecodeError as exc:
            errors.append(f"{rel(path)}: invalid JSON ({exc})")
            continue
        if data.get("name") != PLUGIN:
            errors.append(f"{rel(path)}: name is {data.get('name')!r}, expected {PLUGIN!r}")
        if path.parent.name == ".claude-plugin" and "version" in data:
            errors.append(f"{rel(path)}: drop 'version' so every commit is a version")
        if path.parent.name == ".codex-plugin" and data.get("skills") != "./skills/":
            errors.append(f"{rel(path)}: skills must be './skills/'")

    marketplaces = [
        ROOT / ".claude-plugin" / "marketplace.json",
        ROOT / ".agents" / "plugins" / "marketplace.json",
    ]
    for path in marketplaces:
        if not path.is_file():
            errors.append(f"{rel(path)}: missing marketplace manifest")
            continue
        try:
            data = json.loads(path.read_text())
        except json.JSONDecodeError as exc:
            errors.append(f"{rel(path)}: invalid JSON ({exc})")
            continue
        names = [p.get("name") for p in data.get("plugins") or [] if isinstance(p, dict)]
        if PLUGIN not in names:
            errors.append(f"{rel(path)}: does not list plugin {PLUGIN!r}")


check_manifests()

skill_dirs = sorted(p for p in SKILLS.iterdir() if p.is_dir())

for skill in skill_dirs:
    md = skill / "SKILL.md"
    if not md.is_file():
        errors.append(f"{rel(skill)}: no SKILL.md")
        continue
    fm = frontmatter(md)
    if fm is None:
        errors.append(f"{rel(md)}: missing or malformed frontmatter")
        continue
    if fm.get("name") != skill.name:
        errors.append(f"{rel(md)}: name is {fm.get('name')!r}, expected {skill.name!r}")
    if not fm.get("description"):
        errors.append(f"{rel(md)}: empty description")
    elif len(fm["description"]) > MAX_DESCRIPTION:
        errors.append(
            f"{rel(md)}: description is {len(fm['description'])} chars, max {MAX_DESCRIPTION};"
            " it sits in every session's skill list"
        )
    if skill.name in ENTRY_POINTS and not (
        NAMED_ONLY.search(fm.get("description", ""))
        and all(f"{sigil}{skill.name}" in fm["description"] for sigil in "/$")
    ):
        errors.append(
            f"{rel(md)}: an entry point's description starts 'Explicit-only: load it only when ..."
            f" names it', gives /{skill.name} and ${skill.name}, and says 'never load it' without"
            " the name"
        )
    # Only USER_ONLY skills disable model invocation in the frontmatter that Claude and Antigravity
    # read. Codex reads agents/openai.yaml instead.
    user_only = skill.name in USER_ONLY
    if (fm.get("disable-model-invocation") == "true") != user_only:
        want = "'disable-model-invocation: true'" if user_only else "no 'disable-model-invocation'"
        errors.append(f"{rel(md)}: needs {want}")
    openai_yaml = skill / "agents" / "openai.yaml"
    has_openai_guard = openai_yaml.is_file() and bool(
        IMPLICIT_FALSE.search(openai_yaml.read_text())
    )
    codex_guarded = skill.name in CODEX_GUARDED
    if has_openai_guard != codex_guarded:
        if codex_guarded:
            errors.append(
                f"{rel(openai_yaml)}: needs 'allow_implicit_invocation: false'"
                " so Codex does not load it on its own"
            )
        else:
            errors.append(
                f"{rel(openai_yaml)}: only CODEX_GUARDED skills disable implicit invocation"
            )

# A path resolves only against the loaded skill's base directory, so links and paths stay inside
# one skill. Reach a skill through the harness's skill loader, a principle through the principles
# skill, and a playbook only from the ship entry point.
internal_docs = [doc for root in INTERNAL_SKILLS if root.is_dir() for doc in root.rglob("*.md")]
for doc in sorted([*SKILLS.rglob("*.md"), *internal_docs]):
    text = doc.read_text()
    home = next(p for p in doc.parents if (p / "SKILL.md").is_file()).resolve()
    # A reference inside a code block is example text, not a link.
    links = LINK.findall(FENCE.sub("", text))
    targets = [t for t in links if "://" not in t and not t.startswith("mailto:")]
    for target in dict.fromkeys([*targets, *UP_PATH.findall(text)]):
        dest = (doc.parent / target.split("#")[0]).resolve()
        if not dest.is_relative_to(home):
            fix = "name the skill"
            if PRINCIPLES in dest.parts:
                fix = "name the principle"
            elif "playbooks" in dest.parts:
                fix = "put the rule in this skill"
            errors.append(f"{rel(doc)}: {target} leaves {home.name}/; {fix} instead")
        elif target in targets and not dest.exists():
            errors.append(f"{rel(doc)}: broken link {target}")
    if doc.is_relative_to(SKILLS) and home.name != ENTRY and "playbooks/" in text:
        errors.append(f"{rel(doc)}: refers to a playbook; only {ENTRY} can locate one")

# A bare link to a playbook gets skimmed, not opened. Its line tells the agent to open and read it.
for doc in sorted((SKILLS / ENTRY).rglob("*.md")):
    for n, line in enumerate(doc.read_text().splitlines(), 1):
        for target in LINK.findall(line):
            dest = (doc.parent / target).resolve()
            if "playbooks" in dest.parts and not READ_PLAYBOOK.search(line):
                errors.append(f"{rel(doc)}:{n}: link to playbook {target} without 'open and read'")

# Outside the index, a principle is "the `<name>` principle". Its skill loads the principles skill,
# because a name alone gets cited, not read.
principle_names = {p.stem for p in (SKILLS / PRINCIPLES).glob("*.md")} - {"SKILL"}
for skill in skill_dirs:
    if skill.name == PRINCIPLES:
        continue
    named = False
    for doc in sorted(skill.rglob("*.md")):
        text = doc.read_text()
        refs = {n for group in PRINCIPLE_REF.findall(text) for n in SKILL_NAME.findall(group)}
        for name in sorted(refs - principle_names - {p.name for p in skill_dirs}):
            errors.append(f"{rel(doc)}: names missing principle {name!r}")
        for name in sorted(set(SKILL_NAME.findall(text)) & principle_names - refs):
            errors.append(f"{rel(doc)}: write `{name}` as 'the `{name}` principle'")
        named |= bool(refs & principle_names)
    text = "".join(d.read_text() for d in skill.rglob("*.md"))
    if named and f"`{PRINCIPLES}` skill" not in text:
        errors.append(f"skills/{skill.name}: names a principle but never the `principles` skill")

# Product text follows the reply rules it teaches, names only skills that exist, and stays
# harness-agnostic.
skill_names = {p.name for p in skill_dirs}
for path in sorted(SKILLS.rglob("*.md")):
    for n, line in enumerate(path.read_text().splitlines(), 1):
        if LONG_DASH in line:
            errors.append(f"{rel(path)}:{n}: long dash; use a period, a colon list, or 'label.'")
        for name in SKILL_REF.findall(line):
            if name not in skill_names | EXTERNAL_SKILLS:
                errors.append(f"{rel(path)}:{n}: names missing skill {name!r}")
            elif name in USER_ONLY and not path.is_relative_to(SKILLS / name):
                errors.append(f"{rel(path)}:{n}: routes to user-only skill {name!r}")
            elif name in ENTRY_POINTS:
                home = path.relative_to(SKILLS).parts[0]
                if home != name and (home, name) not in ENTRY_ROUTES:
                    errors.append(f"{rel(path)}:{n}: routes to entry point {name!r}")
        if HARNESS_ISMS.search(line):
            errors.append(f"{rel(path)}:{n}: harness-specific name; describe the capability")
        if HEADLESS.search(line):
            errors.append(f"{rel(path)}:{n}: headless agent run; delegate with `t3-orchestrate`")

for path in sorted((SKILLS / PRINCIPLES).glob("*.md")):
    body = re.sub(r"\A(?:<!--.*?-->\s*)*", "", path.read_text(), flags=re.S)
    if path.name != "SKILL.md" and not body.startswith("# "):
        errors.append(f"{rel(path)}: a principle starts with '# Title' and has no frontmatter")

# "Open a todolist" names no tool. Use the router's checklist rule.
for path in sorted(SKILLS.rglob("*.md")):
    for n, line in enumerate(path.read_text().splitlines(), 1):
        if TODOLIST.search(line):
            errors.append(f"{rel(path)}:{n}: says 'todolist'; use the router's checklist rule")

entry_md = SKILLS / ENTRY / "SKILL.md"
if entry_md.is_file():
    text = entry_md.read_text()
    names = {p.name for p in skill_dirs} - USER_ONLY - ENTRY_POINTS
    playbook_dir = SKILLS / ENTRY / "playbooks"
    playbooks = {p.stem for p in playbook_dir.glob("*.md")} if playbook_dir.is_dir() else set()

    # The index is required only while playbooks exist; the entry point may hold every task kind.
    listed = section(text, "Playbooks") if playbooks or "\n## Playbooks\n" in text else set()
    for name in sorted(playbooks - listed):
        errors.append(f"playbook {name}: not under '## Playbooks' in the entry point")
    for name in sorted(listed - playbooks):
        errors.append(f"skills/{ENTRY}/SKILL.md: '## Playbooks' lists missing playbook {name!r}")

    index = SKILLS / PRINCIPLES / "SKILL.md"
    if index.is_file():
        present = {p.stem for p in index.parent.glob("*.md")} - {"SKILL"}
        listed = set(PRINCIPLE_ITEM.findall(index.read_text()))
        for title, name in re.findall(
            r"^- \[([^\]]+)\]\(([a-z0-9-]+)\.md\)\.", index.read_text(), re.M
        ):
            path = index.parent / f"{name}.md"
            heading = re.search(r"^# (.+)$", path.read_text(), re.M) if path.is_file() else None
            if heading and heading.group(1).strip() != title:
                errors.append(
                    f"skills/{PRINCIPLES}/{name}.md: '# {heading.group(1)}' != index '{title}'"
                )
        for name in sorted(present - listed):
            errors.append(
                f"skills/{PRINCIPLES}/{name}.md: not listed as '- [Title]({name}.md).' in the index"
            )
        for name in sorted(listed - present):
            errors.append(f"skills/{PRINCIPLES}/SKILL.md: lists missing principle {name!r}")

    seen = set()
    todo = [entry_md]
    todo += [playbook_dir / f"{n}.md" for n in playbooks]
    while todo:
        doc = todo.pop().resolve()
        if doc in seen or not doc.is_file():
            continue
        seen.add(doc)
        text = doc.read_text()
        for target in LINK.findall(text):
            if "://" not in target and target.endswith(".md"):
                todo.append(doc.parent / target)
        for name in SKILL_NAME.findall(text):
            if name in names | {PRINCIPLES}:
                todo.append(SKILLS / name / "SKILL.md")
    reached = {d.relative_to(SKILLS).parts[0] for d in seen if d.is_relative_to(SKILLS)}
    for name in sorted(names - reached):
        errors.append(f"skills/{name}: unreachable, nothing names it from the entry point")
else:
    errors.append(f"skills/{ENTRY}/SKILL.md: entry point missing")

for error in errors:
    print(error)
if errors:
    sys.exit(1)
print(f"ok: {len(skill_dirs)} skill(s)")
