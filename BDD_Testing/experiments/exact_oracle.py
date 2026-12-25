"""Exact-smell oracle: decides, from the spec files alone, where each EXACT smell is present.

Written from the smell definitions (the tool's documented catalogue text and the thresholds of
report Table 5.3) and from Gauge's spec syntax -- NOT from the tool's code (nothing is imported
from the tool). Each smell is compared at its natural unit:
  step  -> (file, step line)          scenario -> (file, scenario title)
  spec  -> (file,)                    table    -> (file, first line of the table)
  row   -> (file, row line)

Operational definitions (the oracle):
  Long Step Name               step text, quoted values counted as empty, > 120 characters
  Long Scenario                scenario with > 200 words in its steps
  Long Scenario (Step Count)   scenario with >= 10 steps
  Overly Large Specification   spec file with > 40 steps
  Large Data Table             table with > 15 data rows
  Empty Data Table             table with a header and no data rows
  Malformed Table              table without its |---| separator row, or a table line not starting with |
  Inconsistent Columns         row whose number of cells differs from the header
  Empty Table Cell             data row with an empty cell
  Inconsistent Data Type       a column whose data cells mix numbers and text, or a 'name' column holding a number
  Excessive Parameters         step with > 5 parameters ("quoted values" + <params>)
  Missing Parameter            empty <> , or a <name> outside quotes that is not a column of the spec's data table
  Invalid Placeholder          nested or unbalanced < > outside quotes (e.g. <<x>>, <a)
  Empty Step Definitions       a step marker * with no text
  Empty Scenario               a scenario heading with no steps under it
  Empty Tags / Duplicate Tags  a Tags: line with an empty entry / with the same tag twice
  Invalid Gauge Syntax         a heading with no title, or a step with an unterminated "quoted value"
  Duplicate Step (Within Scenario)  a step whose exact text repeats an earlier step of the same scenario
  Duplicate Step (Cross-File)  (a) a block of 3+ consecutive steps whose Gauge step patterns (argument values ignored) appear
                                   in the same order in another spec file (copy-paste, possibly with new values)
                               (b) a step whose wording (its Gauge pattern, argument values ignored) differs from a
                                   step in another spec file only in case, punctuation or spacing ("reworded slightly";
                                   a one-word difference is a sensitivity check, ONE_WORD=1)
  Steps with Formatting Issues two or more consecutive spaces, or a tab, inside the step text (outside quotes)
  Magic Value (Email)          an e-mail address in the step wording outside quotes
  Steps with SQL Queries       raw SQL in the step (SELECT ... FROM, INSERT INTO, UPDATE .. SET, DELETE FROM, DROP TABLE)
  Steps with Mixed Languages   a non-ASCII letter anywhere in the step text
  Hard-Coded Data (Numeric)    a number > 10 in the step wording outside quotes and <params>
  External Resource Dependency a non-localhost URL, or a file path (with a file extension), in the step text
  Unmaintainable Steps         locator syntax in the step: xpath / //tag, css= id= name=, By.x, [n] index, nth-child, #id
  Deprecated Steps             the words deprecated / legacy / obsolete in the step
  Repetitive Steps             3+ consecutive steps (in a scenario, or the context/teardown) with the same Gauge pattern but different values
                               (one finding per run, on its first step)
  Redundant Preconditions      a spec whose every scenario (2+) starts with the same 2+ steps (same text and same data table), or a scenario
                               with 2+ Given/Assume/Precondition steps
  Duplicate Step (Cross-File) is reported once per copied block, on the block's first step.
"""
import csv, json, os, re, sys
from collections import defaultdict

STEP = re.compile(r"^\s*\*(\s+(.*\S))?\s*$")
ROW = re.compile(r"^\s*\|")
QUOTED = re.compile(r'"(?:[^"\\]|\\.)*"')
DYN = re.compile(r"<([^<>]*)>")
NUM = re.compile(r"^-?\d+(?:[.,]\d+)?%?$")


def cells(line):
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|") and not s.endswith("\\|"):
        s = s[:-1]
    return [c.strip() for c in re.split(r"(?<!\\)\|", s)]


def is_sep(line):
    return bool(re.fullmatch(r"\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?", line.strip()))


def parse(path):
    lines = open(path, encoding="utf-8", errors="replace").read().splitlines()
    spec = dict(steps=[], scenarios=[], tables=[], data_table=None, tags=[], empty_steps=[], bad_headings=[])
    cur, prev_kind, in_code, i = None, None, False, 0
    while i < len(lines):
        ln = lines[i]; s = ln.strip()
        nxt = lines[i + 1].strip() if i + 1 < len(lines) else ""
        if s.startswith("```"):
            in_code = not in_code; i += 1; continue
        if in_code:
            i += 1; continue
        if re.fullmatch(r"#{1,2}\s*", s):
            spec["bad_headings"].append(i + 1); i += 1; continue
        if re.match(r"^#(?!#)\s*\S", s) or (s and not ROW.match(ln) and not STEP.match(ln) and re.fullmatch(r"=+", nxt)):
            cur = None; prev_kind = "heading"; i += 2 if re.fullmatch(r"=+", nxt) else 1; continue
        if re.match(r"^##(?!#)\s*\S", s) or (s and not ROW.match(ln) and not STEP.match(ln) and re.fullmatch(r"-{2,}", nxt)):
            cur = dict(title=re.sub(r"^##\s*", "", s).strip(), line=i + 1, steps=[]); spec["scenarios"].append(cur)
            prev_kind = "heading"; i += 2 if re.fullmatch(r"-{2,}", nxt) else 1; continue
        if re.fullmatch(r"_{3,}", s):
            cur = None; prev_kind = None; i += 1; continue
        if re.match(r"(?i)^tags\s*:", s):
            spec["tags"].append((i + 1, s.split(":", 1)[1])); i += 1; continue
        m = STEP.match(ln)
        if m and not s.startswith("**"):
            if not m.group(2):
                spec["empty_steps"].append(i + 1); i += 1; continue
            st = dict(line=i + 1, text=m.group(2), scenario=cur)
            spec["steps"].append(st)
            if cur is not None:
                cur["steps"].append(st)
            prev_kind = "step"; i += 1; continue
        if ROW.match(ln):
            start = i; rows = []
            while i < len(lines) and ROW.match(lines[i]):
                rows.append((i + 1, lines[i])); i += 1
            owner = "step" if prev_kind == "step" else ("spec" if not spec["scenarios"] and cur is None else "other")
            t = dict(start=start + 1, end=i, rows=rows, owner=owner)
            if owner == "step" and spec["steps"]:
                spec["steps"][-1]["table"] = tuple(" ".join(r.split()) for _, r in rows)
            spec["tables"].append(t)
            if owner == "spec" and spec["data_table"] is None:
                spec["data_table"] = t
            continue
        if s:
            prev_kind = "text"
        i += 1
    return spec


def outside_quotes(t):
    return QUOTED.sub('""', t)


def norm_reworded(t):
    t = QUOTED.sub("{}", t)
    t = DYN.sub("{}", t)
    t = re.sub(r"[^\w{}]+", " ", t.lower())
    return " ".join(t.split())


LOCAL = re.compile(r"^(localhost|127\.0\.0\.1|0\.0\.0\.0)(:\d+)?$")
URL = re.compile(r"\b(?:https?|ftp|file)://([^\s\"<>/]+)[^\s\"<>]*|\bwww\.[\w.-]+\.\w+")
PATH = re.compile(r"(?:(?<![\w/])(?:\.{1,2}/|~/|/)?(?:[\w.-]+/)+[\w.-]+\.[A-Za-z][\w]{0,4}\b|\b[A-Za-z]:\\[^\s\"]+)")
LOCATOR = re.compile(r"(?i)xpath|(?<![:\w])//[a-z]+|\bcss\s*=|\bBy\.\w+|\[\d+\]|nth-child|nth-of-type|(?<![\w&])#[A-Za-z][\w-]*")
SQL = re.compile(r"(?is)\bselect\b.+\bfrom\b|\binsert\s+into\b|\bupdate\s+\w+\s+set\b|\bdelete\s+from\b|\bdrop\s+table\b")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")


def oracle(specs_dir):
    found = defaultdict(set)
    files = {}
    for dp, _, fn in os.walk(specs_dir):
        for f in sorted(fn):
            if f.endswith(".spec"):
                p = os.path.join(dp, f)
                files[os.path.relpath(p, specs_dir).replace(os.sep, "/")] = parse(p)
    for rel, sp in files.items():
        header = set()
        if sp["data_table"]:
            header = {c.lower() for c in cells(sp["data_table"]["rows"][0][1]) if c}
        for ln in sp["empty_steps"]:
            found["Empty Step Definitions"].add((rel, ln))
        for ln in sp["bad_headings"]:
            found["Invalid Gauge Syntax"].add((rel, ln))
        for ln, tags in sp["tags"]:
            parts = [x.strip() for x in tags.split(",")]
            if any(x == "" for x in parts):
                found["Empty Tags"].add((rel, ln))
            low = [x.lower() for x in parts if x]
            if len(low) != len(set(low)):
                found["Duplicate Tags"].add((rel, ln))
        for st in sp["steps"]:
            t, key = st["text"], (rel, st["line"])
            out = outside_quotes(t)
            if len(QUOTED.sub('""', t)) > 120:
                found["Long Step Name"].add(key)
            if len(QUOTED.findall(t)) + len(DYN.findall(out)) > 5:
                found["Excessive Parameters"].add(key)
            bad = "<>" in t.replace(" ", "")
            for name in DYN.findall(out):
                n = name.strip().lower()
                if not n or ":" in n:
                    continue
                if n not in header:
                    bad = True
            if bad:
                found["Missing Parameter"].add(key)
            if out.count("<") != out.count(">") or re.search(r"<[^<>]*<|>[^<>]*>(?=[^<]*>)", out) or "<<" in out or ">>" in out:
                found["Invalid Placeholder"].add(key)
            if len(re.findall(r'(?<!\\)"', t)) % 2 == 1:
                found["Invalid Gauge Syntax"].add(key)
            if re.search(r"\S {2,}\S|\t", out):
                found["Steps with Formatting Issues"].add(key)
            if EMAIL.search(out):
                found["Magic Value (Email)"].add(key)
            if SQL.search(t):
                found["Steps with SQL Queries"].add(key)
            if any(ch.isalpha() and ord(ch) > 127 for ch in t):
                found["Steps with Mixed Languages"].add(key)
            plain = DYN.sub(" ", out)
            for m in re.finditer(r"(?<![\w.\-/:])(\d+(?:\.\d+)?)(?![\w.\-/])", plain):
                if float(m.group(1)) > 10:
                    found["Hard-Coded Data (Numeric)"].add(key)
                    break
            ext = any(not LOCAL.match(m.group(1) or "") for m in URL.finditer(t) if m.group(0).startswith(("http", "ftp", "file", "www"))) \
                or bool(PATH.search(URL.sub(" ", t)))
            if ext:
                found["External Resource Dependency"].add(key)
            if LOCATOR.search(t):
                found["Unmaintainable Steps"].add(key)
            if re.search(r"(?i)\b(deprecated|legacy|obsolete)\b", t):
                found["Deprecated Steps"].add(key)
        for sc in sp["scenarios"]:
            skey = (rel, sc["title"])
            if not sc["steps"]:
                found["Empty Scenario"].add(skey)
            if len(sc["steps"]) >= 10:
                found["Long Scenario (Step Count)"].add(skey)
            if sum(len(x["text"].split()) for x in sc["steps"]) > 200:
                found["Long Scenario"].add(skey)
            seen = set()
            for x in sc["steps"]:
                if x["text"] in seen:
                    found["Duplicate Step (Within Scenario)"].add((rel, x["line"]))
                seen.add(x["text"])
        pat_ = lambda t: " ".join(DYN.sub("{}", QUOTED.sub("{}", t)).split())
        groups, cur_g = [], None
        for x in sp["steps"]:
            if not groups or x["scenario"] is not cur_g:
                groups.append([]); cur_g = x["scenario"]
            groups[-1].append(x)
        for st in groups:
            k = 0
            while k < len(st):
                j = k
                while j + 1 < len(st) and pat_(st[j + 1]["text"]) == pat_(st[k]["text"]):
                    j += 1
                run = st[k:j + 1]
                if len(run) >= 3 and len({(x["text"], x.get("table")) for x in run}) > 1:
                    found["Repetitive Steps"].add((rel, run[0]["line"]))
                k = j + 1
        for sc in sp["scenarios"]:
            st = sc["steps"]
            if sum(1 for x in st if re.match(r"(?i)^(given|assume|precondition)\b", x["text"])) >= 2:
                found["Redundant Preconditions"].add((rel, sc["title"]))
        scs = [sc for sc in sp["scenarios"] if sc["steps"]]
        if len(scs) >= 2:
            n = 0
            while all(len(sc["steps"]) > n for sc in scs) and len({(sc["steps"][n]["text"], sc["steps"][n].get("table")) for sc in scs}) == 1:
                n += 1
            if n >= 2:
                found["Redundant Preconditions"].add((rel,))
        if len(sp["steps"]) > 40:
            found["Overly Large Specification"].add((rel,))
        for t in sp["tables"]:
            rows = t["rows"]; tkey = (rel, t["start"])
            head = cells(rows[0][1])
            has_sep = len(rows) > 1 and is_sep(rows[1][1])
            data = [r for r in rows[1:] if not is_sep(r[1])]
            if not has_sep:
                found["Malformed Table"].add(tkey)
            if len(data) > 15:
                found["Large Data Table"].add(tkey)
            if not data:
                found["Empty Data Table"].add(tkey)
            for ln, r in rows[1:]:
                if not is_sep(r) and len(cells(r)) != len(head):
                    found["Inconsistent Columns"].add((rel, ln))
            for ln, r in data:
                if any(c == "" for c in cells(r)):
                    found["Empty Table Cell"].add((rel, ln))
            mixed = False
            for c in range(len(head)):
                vals = [cells(r)[c] for _, r in data if c < len(cells(r)) and cells(r)[c] != ""]
                nums = [bool(NUM.match(v)) for v in vals]
                if len(vals) >= 2 and any(nums) and not all(nums):
                    mixed = True
                if "name" in head[c].lower() and any(nums):
                    mixed = True
            if mixed:
                found["Inconsistent Data Type"].add(tkey)
    # Duplicate Step (Cross-File)
    pat = lambda t: " ".join(DYN.sub("{}", QUOTED.sub("{}", t)).split())   # Gauge step pattern
    seq = {rel: [[(x["line"], pat(x["text"])) for x in sc["steps"]] for sc in sp["scenarios"]] + [[(x["line"], pat(x["text"])) for x in sp["steps"] if x["scenario"] is None]]
           for rel, sp in files.items()}
    blocks = defaultdict(set)   # tuple of 3 texts -> files
    for rel, scs in seq.items():
        for s in scs:
            for k in range(len(s) - 2):
                blocks[tuple(x[1] for x in s[k:k + 3])].add(rel)
    for rel, scs in seq.items():
        for s in scs:
            cov = [False] * len(s)
            for k in range(len(s) - 2):
                if blocks[tuple(x[1] for x in s[k:k + 3])] - {rel}:
                    for q in range(k, k + 3):
                        cov[q] = True
            p = 0
            while p < len(s):                      # one finding per copied block, on its first step
                if not cov[p]:
                    p += 1; continue
                found["Duplicate Step (Cross-File)"].add((rel, s[p][0]))
                while p < len(s) and cov[p]:
                    p += 1
    byform = defaultdict(lambda: defaultdict(set))   # normalised wording -> Gauge step pattern -> {(file,line)}
    for rel, sp in files.items():
        for x in sp["steps"]:
            pattern = " ".join(DYN.sub("{}", QUOTED.sub("{}", x["text"])).split())
            byform[norm_reworded(x["text"])][pattern].add((rel, x["line"]))
    # reworded slightly, part 2 (sensitivity check only, off in the main run): patterns differing by exactly one word
    ONE_WORD = os.environ.get('ONE_WORD') == '1'
    def one_word(a, b):
        a, b = a.split(), b.split()
        if min(len(a), len(b)) < 4 or abs(len(a) - len(b)) > 1:
            return False
        if len(a) == len(b):
            return sum(x != y for x, y in zip(a, b)) == 1
        if len(a) > len(b):
            a, b = b, a
        return any(b[:k] + b[k + 1:] == a for k in range(len(b)))
    allsteps = [(rel, x["line"], pat(x["text"]).lower()) for rel, sp in files.items() for x in sp["steps"]]
    pats = defaultdict(set)
    for rel, ln, p in allsteps:
        pats[p].add((rel, ln))
    plist = list(pats)
    for i, p in enumerate(plist):
        for q in plist[i + 1:]:
            if ONE_WORD and one_word(p, q):
                fp_, fq = {f for f, _ in pats[p]}, {f for f, _ in pats[q]}
                if fp_ | fq and (fp_ - fq or fq - fp_ or len(fp_ | fq) > 1):
                    for loc in pats[p]:
                        if any(f != loc[0] for f in fq):
                            found["Duplicate Step (Cross-File)"].add(loc)
                    for loc in pats[q]:
                        if any(f != loc[0] for f in fp_):
                            found["Duplicate Step (Cross-File)"].add(loc)
    in_block = set()
    for rel, scs in seq.items():
        for s in scs:
            for k in range(len(s) - 2):
                if blocks[tuple(x[1] for x in s[k:k + 3])] - {rel}:
                    in_block |= {(rel, ln) for ln, _ in s[k:k + 3]}
    for form, raws in byform.items():
        if len(raws) < 2:
            continue
        for raw, locs in raws.items():
            for other, olocs in raws.items():
                if other == raw:
                    continue
                if {f for f, _ in olocs} - {f for f, _ in locs} or len({f for f, _ in olocs | locs}) >= 2:
                    for loc in locs:
                        if any(f != loc[0] for f, _ in olocs) and loc not in in_block:
                            found["Duplicate Step (Cross-File)"].add(loc)
    return found, files


UNIT = {"Long Scenario": "scenario", "Long Scenario (Step Count)": "scenario", "Empty Scenario": "scenario",
        "Overly Large Specification": "spec",
        "Large Data Table": "table", "Empty Data Table": "table", "Malformed Table": "table", "Inconsistent Data Type": "table",
        "Inconsistent Columns": "row", "Empty Table Cell": "row", "Empty Tags": "row", "Duplicate Tags": "row"}
EXACT = ["Long Step Name", "Long Scenario", "Long Scenario (Step Count)", "Overly Large Specification", "Large Data Table",
         "Excessive Parameters", "Empty Table Cell", "Inconsistent Columns", "Empty Data Table", "Malformed Table",
         "Inconsistent Data Type", "Missing Parameter", "Invalid Placeholder", "Duplicate Step (Within Scenario)",
         "Duplicate Step (Cross-File)", "Duplicate Tags", "Empty Tags", "Empty Scenario", "Empty Step Definitions",
         "Invalid Gauge Syntax", "Steps with Formatting Issues", "Magic Value (Email)", "Steps with SQL Queries",
         "Steps with Mixed Languages", "Hard-Coded Data (Numeric)", "External Resource Dependency", "Unmaintainable Steps",
         "Deprecated Steps", "Repetitive Steps", "Redundant Preconditions"]


def tool_keys(csv_path, smell, files):
    out = set()
    for r in csv.DictReader(open(csv_path, encoding="utf-8-sig")):
        if r["smell"] != smell:
            continue
        f = r["file"].replace("\\", "/")
        ln = int(r["line"]) if r["line"] else 0
        u = UNIT.get(smell, "step")
        if smell == "Redundant Preconditions":
            out.add((f,) if r["matched_text"].startswith("The first") else (f, r["scenario"].strip()))
            continue
        if u == "scenario":
            out.add((f, r["scenario"].strip()))
        elif u == "spec":
            out.add((f,))
        elif u == "table":
            tabs = [t for t in files.get(f, {}).get("tables", []) if t["start"] - 1 <= ln <= t["end"]]
            out.add((f, tabs[0]["start"]) if tabs else (f, ln))
        else:
            out.add((f, ln))
    return out


if __name__ == "__main__":
    projects = json.loads(sys.argv[1])
    res = {}
    for name, sdir, csvp in projects:
        found, files = oracle(sdir)
        for rule in EXACT:
            o = found[rule]
            t = tool_keys(csvp, rule, files)
            r = res.setdefault(rule, dict(tp=0, fp=0, fn=0, fp_items=[], fn_items=[]))
            r["tp"] += len(o & t)
            r["fp_items"] += [[name] + list(k) for k in sorted(t - o, key=str)]
            r["fn_items"] += [[name] + list(k) for k in sorted(o - t, key=str)]
    for r in res.values():
        r["fp"], r["fn"] = len(r["fp_items"]), len(r["fn_items"])
    json.dump(res, open(sys.argv[2], "w"), indent=1, default=str)
    for k, v in res.items():
        print(f"{k:34} TP {v['tp']:4} FP {v['fp']:4} FN {v['fn']:4}")