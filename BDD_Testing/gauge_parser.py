"""
gauge_parser.py — Gauge project parser (FR-001).

Two responsibilities, kept in one module so a spec step and the implementation
it maps to are parsed by the same source of truth:

  1. Parse Gauge Markdown specification files (.spec / .md): extract the
     Heading -> Scenario -> Step hierarchy, tag BDD keywords (Given/When/Then/
     And/But) per step, capture <parameters> and any following data table.

  2. Parse step-implementation files: every Python @step("...") decorated
     function (via `ast`: robust to formatting, comments, multiple aliases per
     function) and every Java @Step("...") annotated method (Gauge's Java
     runner), with its step-text pattern and parameter names.

The output objects (SpecFile / Scenario / Step, StepImpl) are the structured
input the NLP preprocessing, feature-extraction and mapping stages consume in
later sprints.

Heading detection mirrors smell_analysis.py (ATX `#`/`##` and setext
`===`/`---`) so the parser and the existing detector agree on scenario
boundaries.
"""

from __future__ import annotations

import ast
import codecs
import os
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

# ---------------- Patterns (aligned with smell_analysis.py) ----------------
ATX_HEAD_RE = re.compile(r'^\s*(#{1,6})\s+(.+?)\s*$')
SETEXT_UNDER_RE = re.compile(r'^\s*(=+|-+)\s*$')
# Only "* " lines are steps; Gauge treats a "- " list item as a comment.
STEP_RE = re.compile(r'^\s*\*\s+(.*)$')
TAGS_RE = re.compile(r'^\s*tags:\s*(.+)$', re.IGNORECASE)
TABLE_ROW_RE = re.compile(r'^\s*\|.*\|\s*$')
TABLE_SEP_RE = re.compile(r'^\s*\|\s*:?-{2,}.*\|\s*$')
PARAM_RE = re.compile(r'<([^<>]+)>')

# Leading BDD keyword on a step (Cucumber-style words teams still write in
# Gauge prose). "And"/"But" continue the previous keyword's intent.
BDD_KEYWORD_RE = re.compile(
    r'^\s*(Given|When|Then|And|But|Assume|Precondition)\b[:\s]*',
    re.IGNORECASE,
)
BDD_KEYWORDS = ("given", "when", "then", "and", "but", "assume", "precondition")


# Gauge identifies a step by its text with every argument replaced by a
# placeholder: `<param>` and quoted literals are holes, so
#   Sign up as <customer> with email <email> and <password>
#   Sign up as <name>     with email <email> and <password>
# are the SAME step, and `Show a message <message> <linkText>` is the step that
# `Show a message "You have been logged out." "Log in"` invokes.
STEP_ARG_RE = re.compile(r'<[^<>]*>|"[^"]*"|\'[^\']*\'')


def gauge_step_signature(text: str, has_table: bool = False) -> str:
    """Normalize a step's text to Gauge's own notion of step identity.

    A data table written directly under a step is passed to it as one more
    argument, so `Statistics generated should have` followed by a table is the
    step implemented as `@Step("Statistics generated should have <table>")`:
    pass has_table=True for such a step."""
    sig = " ".join(STEP_ARG_RE.sub("{}", text or "").split()).strip().lower()
    return f"{sig} {{}}" if has_table else sig


# ---------------- Data model ----------------
@dataclass
class Step:
    text: str                      # full step text as written (keyword included)
    line_no: int                   # 1-based line number in the spec file
    keyword: str = ""              # normalized BDD keyword (lowercase) or ""
    params: List[str] = field(default_factory=list)   # <param> names, in order
    table: Optional[Dict[str, Any]] = None            # {"header": [...], "rows": [[...]]}
    segment: str = ""              # FR-007 semantic label (set by segmentation.py)

    @property
    def text_without_keyword(self) -> str:
        """Step text with any leading BDD keyword stripped (for NLP/mapping)."""
        return BDD_KEYWORD_RE.sub("", self.text).strip()


@dataclass
class Scenario:
    title: str
    line_no: int                   # 1-based line of the heading
    tags: List[str] = field(default_factory=list)
    steps: List[Step] = field(default_factory=list)


@dataclass
class SpecFile:
    path: str
    name: str                      # basename
    heading: str = ""              # H1 / spec title
    heading_line: int = 0
    context_steps: List[Step] = field(default_factory=list)  # steps under the spec title, before scenario 1
    scenarios: List[Scenario] = field(default_factory=list)
    # Path relative to the specs root, forward slashes ("terminologies/x.spec").
    # This is the spec's identifier everywhere (smell_analysis.py keys its rows
    # and test_results.json by it, and the dashboard opens specs by it). The
    # basename is not unique in real projects -- getgauge/gauge-tests has four
    # different validation.spec files -- so keying by `name` merged them.
    rel_path: str = ""

    @property
    def spec_id(self) -> str:
        return self.rel_path or self.name

    @property
    def all_steps(self) -> List[Step]:
        out = list(self.context_steps)
        for sc in self.scenarios:
            out.extend(sc.steps)
        return out


@dataclass
class StepImpl:
    step_text: str                 # the pattern inside @step("...") or a concept heading
    function: str                  # implementing function name (or "(concept)")
    params: List[str] = field(default_factory=list)   # function arg names
    file: str = ""
    line_no: int = 0               # 1-based line of the function def / concept heading
    kind: str = "step"             # "step" (@step impl) or "concept" (.cpt heading)
    source_path: str = ""           # project-relative path to the source file

    @property
    def param_names(self) -> List[str]:
        """`<placeholder>` names embedded in the step-text pattern."""
        return PARAM_RE.findall(self.step_text)


@dataclass
class Concept:
    """A Gauge Concept (.cpt): a reusable higher-level step whose heading is the
    step-text pattern spec authors call, expanding to the listed sub-steps."""
    name: str                      # concept heading = the callable step-text pattern
    line_no: int = 0
    params: List[str] = field(default_factory=list)
    sub_steps: List[str] = field(default_factory=list)
    file: str = ""
    source_path: str = ""           # project-relative path to the .cpt file


# ---------------- File reading ----------------
def read_text(path: str) -> str:
    """Read a text file, sniffing BOM for UTF-8/16/32 before falling back to
    UTF-8 then Latin-1 (same strategy as smell_analysis.read_spec_text)."""
    with open(path, "rb") as f:
        raw = f.read()
    boms = [
        (codecs.BOM_UTF32_LE, "utf-32-le"), (codecs.BOM_UTF32_BE, "utf-32-be"),
        (codecs.BOM_UTF16_LE, "utf-16-le"), (codecs.BOM_UTF16_BE, "utf-16-be"),
        (codecs.BOM_UTF8, "utf-8-sig"),
    ]
    for bom, enc in boms:
        if raw.startswith(bom):
            return raw.decode(enc, errors="replace").lstrip("﻿")
    try:
        return raw.decode("utf-8").lstrip("﻿")
    except UnicodeDecodeError:
        return raw.decode("latin-1")


# ---------------- Spec parsing ----------------
def _find_headings(lines: List[str]) -> List[Tuple[int, int, str]]:
    """Return (line_index, level, title) for every ATX and setext heading,
    sorted by position. Level 1 = spec title, level 2 = scenario."""
    heads: List[Tuple[int, int, str]] = []
    for i, line in enumerate(lines):
        m = ATX_HEAD_RE.match(line)
        if m:
            heads.append((i, len(m.group(1)), m.group(2).strip()))
    for i in range(len(lines) - 1):
        stripped = lines[i].strip()
        under = lines[i + 1].strip()
        # Setext heading: a text line underlined with "=" (spec heading) or "-"
        # (scenario heading), of any length -- Gauge accepts "==" and "--" too.
        # The text line must not itself be markup (step, table row, tags line,
        # ATX heading or another underline).
        if (not stripped or stripped.startswith(("#", "|")) or STEP_RE.match(lines[i])
                or TAGS_RE.match(stripped) or SETEXT_UNDER_RE.match(stripped)):
            continue
        if SETEXT_UNDER_RE.match(under):
            level = 1 if under[0] == "=" else 2
            heads.append((i, level, stripped))
    heads.sort(key=lambda x: x[0])
    return heads


def _parse_params(text: str) -> List[str]:
    return PARAM_RE.findall(text)


def _parse_table(lines: List[str], start: int, end: int) -> Optional[Dict[str, Any]]:
    """Parse the first Markdown table found in lines[start:end]. Returns
    {"header": [...], "rows": [[...], ...]} or None."""
    i = start
    while i < end - 1:
        if TABLE_ROW_RE.match(lines[i]) and TABLE_SEP_RE.match(lines[i + 1]):
            header = [c.strip() for c in lines[i].strip().strip("|").split("|")]
            rows: List[List[str]] = []
            j = i + 2
            while j < end and TABLE_ROW_RE.match(lines[j]) and not TABLE_SEP_RE.match(lines[j]):
                cells = [c.strip() for c in lines[j].strip().strip("|").split("|")]
                rows.append(cells)
                j += 1
            return {"header": header, "rows": rows}
        i += 1
    return None


def _extract_steps(lines: List[str], start: int, end: int) -> List[Step]:
    """Extract `* step` lines in [start, end). Attaches a following data table
    to the step immediately preceding it."""
    steps: List[Step] = []
    for i in range(start, end):
        m = STEP_RE.match(lines[i])
        if not m:
            continue
        text = m.group(1).strip()
        if not text:
            continue
        kw_match = BDD_KEYWORD_RE.match(text)
        keyword = kw_match.group(1).lower() if kw_match else ""
        step = Step(text=text, line_no=i + 1, keyword=keyword, params=_parse_params(text))
        # Attach a data table that immediately follows this step (skip blanks).
        k = i + 1
        while k < end and lines[k].strip() == "":
            k += 1
        if k < end - 1 and TABLE_ROW_RE.match(lines[k]) and TABLE_SEP_RE.match(lines[k + 1]):
            step.table = _parse_table(lines, k, end)
        steps.append(step)
    return steps


def parse_spec_text(name: str, text: str, path: str = "") -> SpecFile:
    """Parse spec content into a SpecFile."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = text.split("\n")
    heads = _find_headings(lines)

    spec = SpecFile(path=path, name=name)
    if not heads:
        # No headings: treat the whole file as an implicit scenario's steps.
        spec.context_steps = _extract_steps(lines, 0, len(lines))
        return spec

    boundaries = [h[0] for h in heads] + [len(lines)]
    first_idx, first_level, first_title = heads[0]
    if first_level == 1:
        # Spec heading ("# Title" / "Title" + "===="): its block's steps are
        # context steps, run before every scenario.
        spec.heading = first_title
        spec.heading_line = first_idx + 1
        spec.context_steps = _extract_steps(lines, first_idx + 1, boundaries[1])
        first_scenario = 1
    else:
        # No spec heading: every heading is a scenario. (The first "## Scenario"
        # used to be taken as the spec title and its steps as context steps.)
        spec.context_steps = _extract_steps(lines, 0, first_idx)
        first_scenario = 0

    for n in range(first_scenario, len(heads)):
        start_idx, _, title = heads[n]
        end_idx = boundaries[n + 1]
        sc = Scenario(title=title, line_no=start_idx + 1)
        # tags: line within the scenario block (after an optional setext underline / blanks)
        j = start_idx + 1
        if j < end_idx and SETEXT_UNDER_RE.match(lines[j].strip()):
            j += 1
        while j < end_idx and lines[j].strip() == "":
            j += 1
        if j < end_idx:
            tm = TAGS_RE.match(lines[j].strip())
            if tm:
                sc.tags = [t.strip() for t in tm.group(1).split(",") if t.strip()]
        sc.steps = _extract_steps(lines, start_idx + 1, end_idx)
        spec.scenarios.append(sc)

    return spec


def parse_spec_file(path: str) -> SpecFile:
    return parse_spec_text(os.path.basename(path), read_text(path), path=path)


# ---------------- Step-implementation parsing ----------------
def _decorator_step_texts(dec: ast.expr) -> List[str]:
    """If `dec` is a @step("...") / @step(["a","b"]) call, return the step-text
    string(s); otherwise []."""
    if not isinstance(dec, ast.Call):
        return []
    func = dec.func
    is_step = (isinstance(func, ast.Name) and func.id == "step") or \
              (isinstance(func, ast.Attribute) and func.attr == "step")
    if not is_step or not dec.args:
        return []
    arg = dec.args[0]
    if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
        return [arg.value]
    if isinstance(arg, (ast.List, ast.Tuple)):
        return [e.value for e in arg.elts
                if isinstance(e, ast.Constant) and isinstance(e.value, str)]
    return []


def parse_step_impl_text(text: str, file: str = "") -> List[StepImpl]:
    """Extract every @step-decorated function's (step_text, function, params)."""
    impls: List[StepImpl] = []
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return impls
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        params = [a.arg for a in node.args.args]
        for dec in node.decorator_list:
            for step_text in _decorator_step_texts(dec):
                impls.append(StepImpl(
                    step_text=step_text,
                    function=node.name,
                    params=params,
                    file=file,
                    line_no=node.lineno,
                ))
    return impls


def parse_step_impl_file(path: str) -> List[StepImpl]:
    impls = parse_step_impl_text(read_text(path), file=os.path.basename(path))
    for impl in impls:
        impl.source_path = os.path.abspath(path)
    return impls


# ---------------- Java step-implementation parsing ----------------
# Gauge's Java runner: `@Step("Sign up as <customer> with email <email>")` or,
# for aliases, `@Step({"Log out", "Sign out"})`, on a method. Java string
# literals may contain escaped quotes (\").
_JAVA_TOKEN_RE = re.compile(r'/\*.*?\*/|//[^\n]*|"""(?:[^\\]|\\.)*?"""'
                            r'|"(?:[^"\\\n]|\\.)*"|\'(?:[^\'\\\n]|\\.)+\'', re.DOTALL)
_JAVA_STRING_RE = re.compile(r'"((?:[^"\\]|\\.)*)"')
_JAVA_STEP_RE = re.compile(r'@(?:com\.thoughtworks\.gauge\.)?Step\s*\(\s*(\{[^}]*\}|"(?:[^"\\]|\\.)*")\s*\)',
                           re.DOTALL)
_JAVA_METHOD_RE = re.compile(r'([A-Za-z_$][\w$]*)\s*\(([^)]*)\)\s*(?:throws\s+[\w.,\s]+)?\{')


def _java_unescape(s: str) -> str:
    return re.sub(r'\\(.)', lambda m: {"n": "\n", "t": "\t"}.get(m.group(1), m.group(1)), s)


def parse_java_step_text(text: str, file: str = "") -> List[StepImpl]:
    """Extract every @Step-annotated Java method's (step_text, method, params).
    Comments are blanked first (keeping line numbers) so a commented-out @Step
    is not loaded. The line number is that of the @Step annotation, which is
    where Gauge's own language server sends "go to definition"."""
    impls: List[StepImpl] = []
    # Blank /* block */ and // line comments, preserving newlines and offsets.
    def _blank(m):
        return re.sub(r'[^\n]', ' ', m.group(0))
    # Strings and comments are scanned together, so "//" in a string is not a
    # comment, and an "@Step(" written inside a string is not an annotation.
    in_string = set()
    def _scan(m):
        if m.group(0).startswith("/"):
            return _blank(m)
        in_string.update(range(m.start() + 1, m.end()))
        return m.group(0)
    code = _JAVA_TOKEN_RE.sub(_scan, text)
    # Keep string contents intact: comments were removed from `code`, but the
    # step texts are read from the original text at the same offsets.
    for m in _JAVA_STEP_RE.finditer(code):
        if m.start() in in_string:
            continue
        arg = text[m.start(1):m.end(1)]
        texts = [_java_unescape(s) for s in _JAVA_STRING_RE.findall(arg)]
        if not texts:
            continue
        meth = _JAVA_METHOD_RE.search(code, m.end())
        name = meth.group(1) if meth else "(unknown)"
        params = []
        if meth:
            for p in meth.group(2).split(","):
                p = re.sub(r'@\w+(\([^)]*\))?', ' ', p).strip()
                if p:
                    params.append(p.split()[-1])
        line_no = text.count("\n", 0, m.start()) + 1
        for t in texts:
            impls.append(StepImpl(step_text=t, function=name, params=params, file=file,
                                  line_no=line_no))
    return impls


def parse_java_step_file(path: str) -> List[StepImpl]:
    impls = parse_java_step_text(read_text(path), file=os.path.basename(path))
    for impl in impls:
        impl.source_path = os.path.abspath(path)
    return impls


# ---------------- Concept (.cpt) parsing ----------------
CONCEPT_HEAD_RE = re.compile(r'^\s*#+\s+(.+?)\s*$')


def parse_concept_text(text: str, file: str = "") -> List[Concept]:
    """Parse a Gauge .cpt file. Each `# heading` line defines a concept whose
    heading is the callable step-text pattern; the following `* ` lines are its
    sub-steps."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = text.split("\n")
    concepts: List[Concept] = []
    cur: Optional[Concept] = None
    for i, line in enumerate(lines):
        m = CONCEPT_HEAD_RE.match(line)
        if m:
            name = m.group(1).strip()
            cur = Concept(name=name, line_no=i + 1, params=PARAM_RE.findall(name), file=file)
            concepts.append(cur)
            continue
        sm = STEP_RE.match(line)
        if sm and cur is not None and sm.group(1).strip():
            cur.sub_steps.append(sm.group(1).strip())
    return concepts


def parse_concept_file(path: str) -> List[Concept]:
    concepts = parse_concept_text(read_text(path), file=os.path.basename(path))
    for concept in concepts:
        concept.source_path = os.path.abspath(path)
    return concepts


def concepts_as_impls(concepts: List[Concept]) -> List[StepImpl]:
    """Represent concepts as mapping targets. A spec step that calls a concept is
    'implemented by' that concept in Gauge, so concepts join the @step impls as
    legitimate spec->implementation mapping targets."""
    return [StepImpl(step_text=c.name, function="(concept)", params=c.params,
                     file=c.file, line_no=c.line_no, kind="concept",
                     source_path=c.source_path) for c in concepts]


# ---------------- Whole-project loading ----------------
@dataclass
class GaugeProject:
    root: str
    specs: List[SpecFile] = field(default_factory=list)
    impls: List[StepImpl] = field(default_factory=list)
    concepts: List[Concept] = field(default_factory=list)

    @property
    def all_spec_steps(self) -> List[Tuple[SpecFile, Scenario, Step]]:
        out: List[Tuple[SpecFile, Scenario, Step]] = []
        for spec in self.specs:
            for step in spec.context_steps:
                out.append((spec, None, step))
            for sc in spec.scenarios:
                for step in sc.steps:
                    out.append((spec, sc, step))
        return out


# Folders never scanned for concepts: VCS/tooling/build output, where a stray
# copy of a .cpt would otherwise be loaded twice.
_IGNORED_DIRS = {".git", ".hg", ".svn", ".venv", "venv", "__pycache__", "node_modules",
                 "build", "dist", "target", "bin", "obj", "reports", "logs"}


def gauge_excluded_dirs(root: str) -> set:
    """Absolute paths listed in `gauge_exclude_dirs` in the project's
    env/<name>/*.properties files - the folders Gauge itself does not search
    for specs and concepts (for this dashboard: the uploads/ folder, which holds
    copies of other people's projects)."""
    out = set()
    env = os.path.join(root, "env")
    if not os.path.isdir(env):
        return out
    for dirpath, _, files in os.walk(env):
        for f in files:
            if not f.endswith(".properties"):
                continue
            try:
                with open(os.path.join(dirpath, f), encoding="utf-8", errors="replace") as fh:
                    for line in fh:
                        key, sep, value = line.partition("=")
                        if sep and key.strip() == "gauge_exclude_dirs":
                            for d in value.split(","):
                                d = d.strip().strip("/\\")
                                if d:
                                    out.add(os.path.normcase(os.path.abspath(os.path.join(root, d))))
            except OSError:
                continue
    return out


def _walk_project(top: str, excluded: Optional[set] = None):
    """os.walk that skips ignored, hidden and Gauge-excluded directories."""
    excluded = excluded or set()
    for dirpath, dirnames, files in os.walk(top):
        dirnames[:] = sorted(d for d in dirnames
                             if d not in _IGNORED_DIRS and not d.startswith(".")
                             and os.path.normcase(os.path.abspath(os.path.join(dirpath, d))) not in excluded)
        yield dirpath, files


def load_project(root: str, specs_subdir: str = "specs",
                 impl_subdir: str = "step_impl") -> GaugeProject:
    """Load every .spec/.md under specs_subdir, every @step impl under
    impl_subdir, and every .cpt concept anywhere in the project.

    specs_subdir / impl_subdir are relative to root, or absolute (a project whose
    spec folder is not <root>/specs, as run_on_project.py auto-detects).
    Concepts are collected from the whole project tree because that is what
    Gauge itself does -- real projects keep them in <root>/concepts, outside
    specs/, and a spec step calling such a concept was reported as orphaned."""
    project = GaugeProject(root=root)

    specs_dir = os.path.join(root, specs_subdir)
    if os.path.isdir(specs_dir):
        for dirpath, _, files in os.walk(specs_dir):
            for f in sorted(files):
                if f.endswith((".spec", ".md")):
                    path = os.path.join(dirpath, f)
                    try:
                        spec = parse_spec_file(path)
                    except OSError:
                        continue
                    spec.rel_path = os.path.relpath(path, specs_dir).replace(os.sep, "/")
                    project.specs.append(spec)

    concept_roots = [root]
    abs_root, abs_specs = os.path.abspath(root), os.path.abspath(specs_dir)
    try:
        specs_inside_root = os.path.commonpath([abs_root, abs_specs]) == abs_root
    except ValueError:          # different drives on Windows
        specs_inside_root = False
    if os.path.isdir(specs_dir) and not specs_inside_root:
        concept_roots.append(specs_dir)
    excluded = gauge_excluded_dirs(root)
    concept_files = []
    for top in concept_roots:
        for dirpath, files in _walk_project(top, excluded):
            concept_files.extend(os.path.join(dirpath, f) for f in sorted(files)
                                 if f.endswith(".cpt"))
    for path in concept_files:
        try:
            concepts = parse_concept_file(path)
        except OSError:
            continue
        for concept in concepts:
            concept.source_path = os.path.relpath(path, root).replace(os.sep, "/")
        project.concepts.extend(concepts)

    impl_dir = os.path.join(root, impl_subdir)
    if os.path.isdir(impl_dir):
        for dirpath, _, files in os.walk(impl_dir):
            for f in sorted(files):
                if f.endswith(".py"):
                    try:
                        path = os.path.join(dirpath, f)
                        impls = parse_step_impl_file(path)
                        for impl in impls:
                            impl.source_path = os.path.relpath(path, root).replace(os.sep, "/")
                        project.impls.extend(impls)
                    except OSError:
                        pass

    # Java step implementations (Gauge's Java runner), wherever they live in the
    # project -- normally src/test/java. Build output folders are skipped.
    for dirpath, files in _walk_project(root, excluded):
        for f in sorted(files):
            if not f.endswith(".java"):
                continue
            path = os.path.join(dirpath, f)
            try:
                with open(path, "rb") as fh:
                    if b"@Step" not in fh.read():
                        continue
                impls = parse_java_step_file(path)
            except OSError:
                continue
            for impl in impls:
                impl.source_path = os.path.relpath(path, root).replace(os.sep, "/")
            project.impls.extend(impls)

    return project


def implementation_language(project: "GaugeProject") -> str:
    """'Python', 'Java', 'Python + Java' or '' -- which step code was found."""
    langs = []
    if any(i.source_path.endswith(".py") for i in project.impls):
        langs.append("Python")
    if any(i.source_path.endswith(".java") for i in project.impls):
        langs.append("Java")
    return " + ".join(langs)


if __name__ == "__main__":
    import sys
    root = sys.argv[1] if len(sys.argv) > 1 else "."
    proj = load_project(root)
    print(f"Parsed {len(proj.specs)} spec file(s), "
          f"{sum(len(s.all_steps) for s in proj.specs)} step(s), "
          f"{len(proj.impls)} @step implementation(s).")
    for impl in proj.impls:
        print(f"  @step({impl.step_text!r}) -> {impl.function}({', '.join(impl.params)}) [{impl.file}]")
