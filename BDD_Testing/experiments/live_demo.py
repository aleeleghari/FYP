#!/usr/bin/env python
"""
Live evaluation demo - run the tool in front of an examiner and score it.

Every number is computed on the spot: the detector is run NOW on the real spec
files, and its output is compared with reference labels that were fixed before
the demo (their SHA-256 fingerprints are checked against the ones recorded with
`freeze`, so anyone can see they were not edited afterwards).

Reference labels
  LLM reference    experiments/annotation/study_llm_test/  (held-out round)
                   243 steps (158 gauge-tests, 85 example specs), two blind LLM
                   annotators (Claude Opus, Claude Sonnet) + a blind LLM
                   adjudicator for disagreements. The study files also hold
                   157 taiko steps; taiko was removed from the project, so
                   those steps are left out (REMOVED_REPOS).
  Professor        experiments/annotation/study_expert/  75 gauge-tests steps.

Only the 25 step-level JUDGEMENT smells are scored (JUDGEMENT_SMELLS); any
other smell in the labels or in the tool's output is ignored. These are the
numbers of Chapter 5 of the report.
  Human reference  experiments/annotation/study_human/      (optional)
                   a random subset of the SAME held-out steps, labelled by two
                   people working alone, disagreements resolved together.
                   Create the blank workbooks with `human-packet`.

Commands (run from the BDD_Testing folder, with the project's Python):
  python experiments/live_demo.py                  score the tool now (default)
  python experiments/live_demo.py score --per-type also show every smell type
  python experiments/live_demo.py score --mapping  also score step-to-code mapping (slower)
  python experiments/live_demo.py spot -n 5        examiner checks 5 random steps by hand
  python experiments/live_demo.py spot -n 5 --blind   examiner labels first, then sees answers
  python experiments/live_demo.py expert --disagreements   tool vs the professor, step by step
  python experiments/live_demo.py show T0042       everything about one step
  python experiments/live_demo.py try "Click the login button and check the page"
  python experiments/live_demo.py human-packet -n 100   blank workbooks for the human study
  python experiments/live_demo.py freeze           record fingerprints of the reference labels
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import random
import subprocess
import sys
import textwrap
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ANN = os.path.join(HERE, "annotation")
if ANN not in sys.path:
    sys.path.insert(0, ANN)

from common import CODE_OF, CODES, ROOT, STEP_SMELLS, parse_codes   # noqa: E402

LLM_STUDY = os.path.join(ANN, "study_llm_test")
HUMAN_STUDY = os.environ.get("LIVE_DEMO_HUMAN_STUDY") or os.path.join(ANN, "study_human")
EXPERT_STUDY = os.path.join(ANN, "study_expert")
RESULTS = os.path.join(HERE, "results")
FINGERPRINTS = os.path.join(RESULTS, "reference_fingerprints.json")
OWN_PREFIX = "BDD_Testing"
REAL_PREFIX = "gauge-tests"
# Projects that were removed from the evaluation; their steps are dropped on load.
REMOVED_REPOS = ("taiko",)

# The 25 step-level judgement smells (the professor's dropdown list). Only these
# are scored: a label or a tool finding of any other smell is ignored.
JUDGEMENT_SMELLS = [
    "Hard-Coded Data", "Hard-Coded Named Entity", "Ambiguous Step", "Ambiguous Step (Table Row)",
    "Steps with Ambiguous Keywords", "Conditional Steps", "Multiple Actions per Step",
    "Hard-to-Understand Steps", "Unnecessary Negations", "Misleading Step Definitions",
    "Non-descriptive Step Names", "Verbose Step Definitions", "Unclear Setup Steps", "Untestable Steps",
    "Unclear Assertions", "Incorrect Assertions", "Steps with UI Assertions", "UI Element Dependency",
    "Insufficient Waits", "Steps with External Data Sources", "Steps with External Dependencies",
    "Steps with Side Effects", "Complicated Step Definitions", "Steps with Overly Complex Logic",
    "Steps with Complex Loops",
]
_J = set(JUDGEMENT_SMELLS)


def _removed(repo):
    return str(repo).lower().startswith(REMOVED_REPOS)

# ------------------------------------------------------------------ output
if os.name == "nt":
    os.system("")                       # enable ANSI colours in the Windows console
try:
    sys.stdout.reconfigure(encoding="utf-8")
except (AttributeError, ValueError):
    pass
_COLOR = sys.stdout.isatty() and not os.environ.get("NO_COLOR")


def _c(code, s):
    return f"\033[{code}m{s}\033[0m" if _COLOR else str(s)


B = lambda s: _c("1", s)          # bold
G = lambda s: _c("32", s)         # green
R = lambda s: _c("31", s)         # red
Y = lambda s: _c("33", s)         # yellow
D = lambda s: _c("2", s)          # dim


def rule(title=""):
    line = "─" * 78
    print("\n" + (B(title) + "\n" + line if title else line))


def table(head, rows, align=None):
    cols = list(zip(*([head] + rows))) if rows else [[h] for h in head]
    width = [max(len(_strip(x)) for x in col) for col in cols]
    align = align or ["<"] + [">"] * (len(head) - 1)

    def fmt(row):
        out = []
        for x, w, a in zip(row, width, align):
            pad = w - len(_strip(x))
            out.append(x + " " * pad if a == "<" else " " * pad + x)
        return "  ".join(out)
    print(fmt([B(h) for h in head]))
    print("  ".join("-" * w for w in width))
    for r in rows:
        print(fmt(r))


def _strip(s):
    import re
    return re.sub(r"\033\[[0-9;]*m", "", str(s))


# --------------------------------------------------------------- references
def _sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def reference_files():
    """Files whose content defines the reference labels."""
    names = {LLM_STUDY: ["manifest.csv", "labels_A.csv", "labels_B.csv", "adjudication_decisions.csv",
                         "annotation_A.xlsx", "annotation_B.xlsx", "adjudication.xlsx"],
             HUMAN_STUDY: ["manifest.csv", "annotation_A.xlsx", "annotation_B.xlsx", "adjudication.xlsx"],
             EXPERT_STUDY: ["professor_sheet_export.md", "professor_steps.csv"]}
    out = []
    for d, files in names.items():
        for f in files:
            p = os.path.join(d, f)
            if os.path.exists(p):
                out.append(p)
    return out


def _rel(p):
    try:
        return os.path.relpath(p, ROOT).replace("\\", "/")
    except ValueError:                  # another drive
        return os.path.abspath(p).replace("\\", "/")


def load_study(study):
    """Reference labels of a two-annotator study, built exactly as
    score_annotations.py builds them: a step's label is the annotators' common
    answer, or the adjudicated answer where they disagreed. Steps that are not
    labelled by both, or whose disagreement is not resolved yet, are left out.

    Returns None if the study has no workbooks yet."""
    from score_annotations import read_adjudication, read_workbook
    pa, pb = (os.path.join(study, f"annotation_{w}.xlsx") for w in "AB")
    if not (os.path.exists(pa) and os.path.exists(pb)):
        return None
    a, ea = read_workbook(pa)
    b, eb = read_workbook(pb)
    if ea or eb:
        raise SystemExit("Fix these labels first:\n  " + "\n  ".join(ea + eb))
    adj = read_adjudication(os.path.join(study, "adjudication.xlsx"))
    both = [i for i in sorted(set(a) & set(b)) if a[i]["codes"] is not None and b[i]["codes"] is not None]
    gold, unresolved = {}, []
    for i in both:
        if a[i]["codes"] == b[i]["codes"]:
            gold[i] = a[i]["codes"]
        elif adj.get(i, {}).get("codes") is not None:
            gold[i] = adj[i]["codes"]
        else:
            unresolved.append(i)
    # Drop removed projects, keep judgement smells only (after the key is built,
    # so the adjudicated answers are exactly the ones in the files).
    keep = {i for i in a if not _removed(a[i]["repo"])}
    both = [i for i in both if i in keep]
    gold = {i: set(v) & _J for i, v in gold.items() if i in keep}
    unresolved = [i for i in unresolved if i in keep]
    return {"items": {i: a[i] for i in keep}, "A": {i: set(a[i]["codes"]) & _J for i in both},
            "B": {i: set(b[i]["codes"]) & _J for i in both},
            "gold": gold, "unresolved": unresolved, "steps": len(keep), "labelled": len(both)}


# ------------------------------------------------------------------ the tool
_SA = None


def _analyzer():
    global _SA
    if _SA is None:
        import smell_analysis
        _SA = smell_analysis
    return _SA


def tool_smells(items):
    """Run the detector now on every spec file that holds one of the steps and
    return the step-level smells it reports on each step's line."""
    from collections import defaultdict
    from sample_steps import discover_projects
    sa = _analyzer()
    where = {label: specs for label, _root, specs in discover_projects()}
    by_file = defaultdict(list)
    for it in items.values():
        by_file[(it["repo"], it["file"])].append(it)
    pred, missing = {}, []
    for (repo, rel), its in sorted(by_file.items()):
        if repo not in where:
            missing.append(f"{repo}/{rel}")
            continue
        path = os.path.join(where[repo], rel)
        if not os.path.exists(path):
            missing.append(f"{repo}/{rel}")
            continue
        rows = sa.analyze_text(rel, sa.read_spec_text(path))
        by_line = defaultdict(list)
        for r in rows:
            try:
                by_line[int(r.get("line"))].append(r)
            except (TypeError, ValueError):
                pass
        for it in its:
            pred[it["id"]] = {r["smell"] for r in by_line.get(int(it["line"]), []) if r["smell"] in _J}
    return pred, len(by_file), missing


def tool_rows_for(text_rel, text, line):
    rows = _analyzer().analyze_text(text_rel, text)
    return [r for r in rows if str(r.get("line")) == str(line)]


# ---------------------------------------------------------------- metrics
HCD = "Hard-Coded Data"


def _without(labels, smell):
    return {i: set(v) - {smell} for i, v in labels.items()}


def scores(gold, pred, ids):
    from score_annotations import smell_scores
    return smell_scores(gold, pred, ids)


def kappa_sets(x, y, ids):
    """Cohen's kappa over every (step x judgement smell) decision."""
    from evaluation import cohen_kappa
    if not ids:
        return float("nan")
    fa = [s in x[i] for i in ids for s in JUDGEMENT_SMELLS]
    fb = [s in y[i] for i in ids for s in JUDGEMENT_SMELLS]
    return cohen_kappa(fa, fb)


def exact(x, y, ids):
    return sum(1 for i in ids if x[i] == y[i]) / len(ids) if ids else float("nan")


def _k(v):
    from evaluation import kappa_label
    return "n/a" if v != v else f"{v:.3f} ({kappa_label(v)})"


def _p(v):
    return f"{v:.3f}"


# --------------------------------------------------------------- git / ids
def tool_version():
    try:
        head = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True,
                              text=True, timeout=10).stdout.strip()
        dirty = subprocess.run(["git", "status", "--porcelain", "--", "smell_analysis.py"], cwd=ROOT,
                               capture_output=True, text=True, timeout=10).stdout.strip()
        return f"commit {head}" + (" + uncommitted rule changes" if dirty else ", rules unchanged since that commit")
    except (OSError, subprocess.SubprocessError):
        return "git not available"


def fmt_codes(codes):
    if not codes:
        return "none"
    return "; ".join(f"{CODE_OF.get(s, '?')} {s}" for s in sorted(codes, key=lambda s: CODE_OF.get(s, "")))


def _definitions():
    from sample_steps import _catalog
    try:
        return _catalog()
    except OSError:
        return {}


# ================================================================ commands
def check_fingerprints(quiet=False):
    files = reference_files()
    if not os.path.exists(FINGERPRINTS):
        if not quiet:
            print(Y("  No recorded fingerprints yet - run `freeze` once before the demo."))
        return None
    with open(FINGERPRINTS, encoding="utf-8") as f:
        rec = json.load(f)
    ok = True
    rows = []
    for p in files:
        r = _rel(p)
        now = _sha(p)
        was = rec["files"].get(r)
        if was is None:
            state = Y("not recorded")
        elif was == now:
            state = G("unchanged")
        else:
            state, ok = R("CHANGED"), False
        rows.append([r, now[:12], state])
    if not quiet:
        print(f"  Fingerprints recorded on {rec['recorded']}:")
        table(["reference file", "SHA-256", "since then"], rows, ["<", "<", "<"])
    return ok


def cmd_freeze(args):
    files = reference_files()
    rec = {"recorded": time.strftime("%Y-%m-%d %H:%M"), "tool": tool_version(),
           "files": {_rel(p): _sha(p) for p in files}}
    os.makedirs(RESULTS, exist_ok=True)
    with open(FINGERPRINTS, "w", encoding="utf-8") as f:
        json.dump(rec, f, indent=2)
    print(f"Recorded SHA-256 of {len(files)} reference files in {_rel(FINGERPRINTS)}")
    for p in files:
        print(f"  {_sha(p)[:16]}  {_rel(p)}")
    print("Commit this file so the fingerprints are dated by git.")
    return 0


def cmd_score(args):
    t0 = time.time()
    rule("LIVE EVALUATION OF THE BDD SMELL DETECTOR")
    print(f"  Run at     {time.strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"  Tool       {tool_version()}")
    check_fingerprints()

    llm = load_study(LLM_STUDY)
    human = load_study(HUMAN_STUDY)
    if llm is None:
        print(R("LLM reference not found in " + _rel(LLM_STUDY)))
        return 1
    items = dict(llm["items"])
    if human:
        for i, it in human["items"].items():
            items.setdefault(i, it)

    rule("1. Running the detector now on the real spec files")
    t1 = time.time()
    pred, n_files, missing = tool_smells(items)
    print(f"  {len(pred)} steps in {n_files} spec files analysed in {time.time() - t1:.1f} s")
    if missing:
        print(Y(f"  {len(missing)} spec file(s) not found (real_projects folder missing?): {missing[:3]}"))

    lg = llm["gold"]
    lid = sorted(i for i in lg if i in pred)
    lid_real = [i for i in lid if str(items[i]["repo"]).startswith(REAL_PREFIX)]
    lid_own = [i for i in lid if str(items[i]["repo"]).startswith(OWN_PREFIX)]
    rows, report = [], {"run_at": time.strftime("%Y-%m-%d %H:%M:%S"), "tool": tool_version()}

    def add(name, gold, ids, key, pred_override=None):
        sc = scores(gold, pred_override if pred_override is not None else pred, ids)
        mi = sc["micro"]
        rows.append([name, str(len(ids)), _p(mi["precision"]), _p(mi["recall"]), B(_p(mi["f1"])),
                     str(mi["tp"]), str(mi["fp"]), str(mi["fn"])])
        report[key] = sc
        return sc

    rule(f"2. Tool vs reference labels  (precision / recall / F1 over the {len(JUDGEMENT_SMELLS)} judgement smells)")
    add("LLM reference (2 LLMs + adjudicator)", lg, lid, "llm_all")
    add("  ... without Hard-Coded Data *", _without(lg, HCD), lid, "llm_no_hcd", pred_override=_without(pred, HCD))
    add("  ... gauge-tests only", lg, lid_real, "llm_real")
    add("  ... example specs only", lg, lid_own, "llm_own")
    hid = []
    if human:
        hg = human["gold"]
        hid = sorted(i for i in hg if i in pred)
        if hid:
            add("Human reference (2 people + discussion)", hg, hid, "human")
            same = [i for i in hid if i in lg]
            add("LLM reference on the same steps", lg, same, "llm_same_steps")
    table(["reference", "steps", "precision", "recall", "F1", "TP", "FP", "FN"], rows)
    print(D("  * Hard-Coded Data was redefined after labelling (quoted Gauge arguments are parameters, not\n"
            "    hard-coded data), so the report quotes F1 with and without it (Chapter 5)."))
    if not human:
        print(D("  (no human reference yet - create it with `human-packet`)"))
    elif human["unresolved"] or human["labelled"] < human["steps"]:
        print(Y(f"  Human study PROVISIONAL: {human['labelled']} of {human['steps']} steps labelled by both, "
                f"{len(human['unresolved'])} disagreement(s) not resolved yet (left out)."))

    rule("3. Agreement (Cohen's kappa over every step x smell decision)")
    krows = []
    both_llm = sorted(set(llm["A"]) & set(llm["B"]))
    krows.append(["LLM annotator A vs LLM annotator B", str(len(both_llm)),
                  _k(kappa_sets(llm["A"], llm["B"], both_llm)), f"{100 * exact(llm['A'], llm['B'], both_llm):.1f}%"])
    krows.append(["Tool vs LLM reference", str(len(lid)), _k(kappa_sets(pred, lg, lid)),
                  f"{100 * exact(pred, lg, lid):.1f}%"])
    agree = {}
    if human and human["labelled"]:
        hb = sorted(set(human["A"]) & set(human["B"]))
        krows.append(["Human A vs Human B", str(len(hb)), _k(kappa_sets(human["A"], human["B"], hb)),
                      f"{100 * exact(human['A'], human['B'], hb):.1f}%"])
        common = sorted(i for i in human["gold"] if i in lg)
        for who in "AB":
            ids = sorted(i for i in human[who] if i in lg)
            krows.append([f"Human {who} vs LLM reference", str(len(ids)), _k(kappa_sets(human[who], lg, ids)),
                          f"{100 * exact(human[who], lg, ids):.1f}%"])
        krows.append([B("Human reference vs LLM reference"), str(len(common)), B(_k(kappa_sets(human["gold"], lg, common))),
                      f"{100 * exact(human['gold'], lg, common):.1f}%"])
        krows.append(["Tool vs human reference", str(len(hid)), _k(kappa_sets(pred, human["gold"], hid)),
                      f"{100 * exact(pred, human['gold'], hid):.1f}%"])
        agree["human_vs_llm_kappa"] = kappa_sets(human["gold"], lg, common)
    table(["pair", "steps", "kappa", "same smells"], krows)
    print(D("  Kappa: <0.20 slight, 0.21-0.40 fair, 0.41-0.60 moderate, 0.61-0.80 substantial, >0.80 almost perfect."))
    report["agreement"] = {r[0]: {"steps": r[1], "kappa": _strip(r[2]), "same_smells": r[3]} for r in krows}

    ex = expert_section(per_type=args.per_type)
    if ex:
        mi = ex["micro"]
        report["professor"] = {"steps": ex["steps"], "micro": mi, "kappa": ex["kappa"], "same": ex["same"],
                               "per_type": ex["per_type"]}

    if args.per_type:
        for key, title in (("llm_all", "LLM reference"), ("human", "human reference")):
            sc = report.get(key)
            if not sc:
                continue
            rule(f"Per smell type vs {title}")
            prow = [[f"{CODE_OF[s]} {s}", str(v["tp"] + v["fn"]), _p(v["precision"]), _p(v["recall"]), _p(v["f1"]),
                     str(v["tp"]), str(v["fp"]), str(v["fn"])]
                    for s, v in sorted(sc["per_type"].items(), key=lambda kv: -(kv[1]["tp"] + kv[1]["fn"]))]
            table(["smell type", "in ref", "P", "R", "F1", "TP", "FP", "FN"], prow)

    if args.mapping:
        rule("4. Step-to-code mapping vs the annotators' chosen implementation")
        from score_annotations import read_adjudication, read_workbook, tool_predictions
        a, _ = read_workbook(os.path.join(LLM_STUDY, "annotation_A.xlsx"))
        b, _ = read_workbook(os.path.join(LLM_STUDY, "annotation_B.xlsx"))
        adj = read_adjudication(os.path.join(LLM_STUDY, "adjudication.xlsx"))
        gi = {}
        for i in a:
            if _removed(a[i]["repo"]):
                continue
            ia, ib = a[i]["impl"], b.get(i, {}).get("impl")
            if ia in (None, "n/a") or ib in (None, "n/a"):
                continue
            gi[i] = ia if ia == ib else adj.get(i, {}).get("impl")
        gi = {i: v for i, v in gi.items() if v}
        t2 = time.time()
        _, maps, modes = tool_predictions({i: a[i] for i in gi})
        mrows = []
        names = {"tfidf": "Fast (TF-IDF)", "combined": "Semantic", "sbert": "Deep (Sentence-BERT)"}
        for m in modes:
            got = [(gi[i], maps.get(m, {}).get(i)) for i in gi]
            got = [(g, p) for g, p in got if p is not None]
            if got:
                acc = sum(1 for g, p in got if g == p) / len(got)
                mrows.append([names.get(m, m), str(len(got)), f"{100 * acc:.1f}%"])
        table(["mode", "steps", "accuracy"], mrows)
        print(D(f"  mapping done in {time.time() - t2:.1f} s"))

    os.makedirs(RESULTS, exist_ok=True)
    out = os.path.join(RESULTS, "live_demo_latest.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, default=list)
    rule()
    print(f"  Finished in {time.time() - t0:.1f} s. Saved to {_rel(out)}")
    print(D("  Try:  live_demo.py spot -n 5   (pick random steps and judge them yourself)"))
    return 0


def _show_step(i, items, pred, llm, human, defs, reveal=True, header=True):
    it = items[i]
    if header:
        print(f"\n{B(i)}  {D(it['repo'] + '/' + it['file'] + ':' + str(it['line']))}")
        print(f"  Scenario: {it['scenario']}")
        print("  Step:     " + B("* " + str(it["step"])))
    if not reveal:
        return

    def block(title, codes):
        print(f"  {title:<17}" + (G("none") if not codes else ""))
        for s in sorted(codes or [], key=lambda s: CODE_OF.get(s, "")):
            d = defs.get(s, "")
            print(f"      {CODE_OF.get(s, '?')} {B(s)}" + (D("  - " + textwrap.shorten(d, 70)) if d else ""))
    block("TOOL (live):", pred.get(i, set()))
    if llm and i in llm["gold"]:
        block("LLM reference:", llm["gold"][i])
    if human and i in human["gold"]:
        block("Human reference:", human["gold"][i])


def cmd_spot(args):
    llm = load_study(LLM_STUDY)
    human = load_study(HUMAN_STUDY)
    pool_from = human if args.human and human else llm
    pool = sorted(pool_from["gold"])
    seed = args.seed if args.seed is not None else int(time.time()) % 100000
    rng = random.Random(seed)
    pick = rng.sample(pool, min(args.n, len(pool)))
    items = dict(llm["items"])
    if human:
        items.update(human["items"])
    print(f"{B('Spot check')}: {len(pick)} random steps from the "
          f"{'human' if pool_from is human else 'LLM'} reference set (seed {seed} - "
          f"re-run with --seed {seed} to get the same steps).")
    pred, _, _ = tool_smells({i: items[i] for i in pick})
    defs = _definitions()
    tally = {"y": 0, "n": 0, "p": 0}
    ex_tool, ex_llm, ex_hum = [], [], []
    for k, i in enumerate(pick, 1):
        rule(f"Step {k} of {len(pick)}")
        _show_step(i, items, pred, llm, human, defs, reveal=False)
        if args.blind:
            print(D("  Codes: " + ", ".join(f"{c}={n}" for c, n in CODES.items() if n in _J)))
            while True:
                ans = _ask("  Your smell codes for this step (e.g. S08; S23, or none): ")
                if ans is None:
                    return 0
                try:
                    mine = parse_codes(ans) & _J
                    break
                except ValueError as e:
                    print(R("  " + str(e)))
            ex_tool.append(mine == pred.get(i, set()))
            ex_llm.append(mine == llm["gold"].get(i))
            if human and i in human["gold"]:
                ex_hum.append(mine == human["gold"][i])
        else:
            if _ask(D("  Press Enter to see the answers...")) is None:
                return 0
        _show_step(i, items, pred, llm, human, defs, header=False)
        if not args.blind:
            ans = _ask("  Is the tool right on this step?  [y]es / [n]o / [p]artly: ")
            if ans is None:
                return 0
            ans = (ans.strip().lower() or "?")[0]
            if ans in tally:
                tally[ans] += 1
    rule("Spot-check summary")
    print(f"  Tool matched the LLM reference exactly on "
          f"{sum(1 for i in pick if pred.get(i, set()) == llm['gold'].get(i))} of {len(pick)} steps")
    if human:
        hp = [i for i in pick if i in human["gold"]]
        if hp:
            print(f"  Tool matched the human reference exactly on "
                  f"{sum(1 for i in hp if pred.get(i, set()) == human['gold'][i])} of {len(hp)} steps")
    if args.blind:
        n = len(ex_tool)
        print(f"  Your labels matched: tool {sum(ex_tool)}/{n}, LLM reference {sum(ex_llm)}/{n}"
              + (f", human reference {sum(ex_hum)}/{len(ex_hum)}" if ex_hum else ""))
    else:
        judged = tally["y"] + tally["n"] + tally["p"]
        if judged:
            print(f"  You judged the tool right on {tally['y']}, partly right on {tally['p']}, "
                  f"wrong on {tally['n']} of {judged} steps")
    return 0


def _ask(prompt):
    try:
        return input(prompt)
    except EOFError:
        print()
        return None


def cmd_show(args):
    llm = load_study(LLM_STUDY)
    human = load_study(HUMAN_STUDY)
    items = dict(llm["items"])
    if human:
        items.update(human["items"])
    i = args.id.upper()
    if i not in items:
        print(R(f"{i} is not in the reference set ({len(llm['items'])} steps; taiko steps were removed)."))
        return 1
    pred, _, _ = tool_smells({i: items[i]})
    defs = _definitions()
    _show_step(i, items, pred, llm, human, defs)
    print(f"  {'LLM annotator A:':<17}{fmt_codes(llm['A'].get(i))}")
    print(f"  {'LLM annotator B:':<17}{fmt_codes(llm['B'].get(i))}")
    if human and i in human["A"]:
        print(f"  {'Human A:':<17}{fmt_codes(human['A'].get(i))}")
        print(f"  {'Human B:':<17}{fmt_codes(human['B'].get(i))}")
    dec = os.path.join(LLM_STUDY, "adjudication_decisions.csv")
    with open(dec, encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            if r["id"].strip() == i:
                print(f"  {'Adjudicator:':<17}{r['final_codes']}  {D('(' + r['reason'] + ')')}")
    it = items[i]
    from sample_steps import discover_projects
    specs = {label: s for label, _r, s in discover_projects()}.get(it["repo"])
    if specs:
        sa = _analyzer()
        rows = tool_rows_for(it["file"], sa.read_spec_text(os.path.join(specs, it["file"])), it["line"])
        if rows:
            print(f"\n  {B('Why the tool flagged it')}")
            for r in rows:
                print(f"    {r['smell']}: matched {r.get('matched_text', '')!r}")
                fix = str(r.get("exact_fix", "")).splitlines()[0] if r.get("exact_fix") else ""
                if fix:
                    print(D(f"      fix: {fix}"))
    return 0


# ------------------------------------------------------------ professor
# The 25 step-level smells the professor could choose from (sheet "Dropdown
# options"). The tool is only scored on these: a tool finding of a smell the
# professor was not asked about is neither right nor wrong.
EXPERT_SMELLS = JUDGEMENT_SMELLS
EXPERT_REPO = "gauge-tests-master"


def load_expert():
    path = os.path.join(EXPERT_STUDY, "professor_steps.csv")
    if not os.path.exists(path):
        return None
    out = {}
    with open(path, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            codes = set()
            for k in ("smell_1", "smell_2", "smell_3"):
                v = (r.get(k) or "").strip()
                if v and v.lower() != "none":
                    if v not in EXPERT_SMELLS:
                        raise SystemExit(f"{r['id']}: unknown smell {v!r} in professor_steps.csv")
                    codes.add(v)
            out[r["id"]] = {"id": r["id"], "repo": EXPERT_REPO, "file": r["file"], "line": int(r["line"]),
                            "step": r["step"], "scenario": "", "codes": codes, "comment": r.get("comment", "")}
    return out


def tool_on_expert_steps(items):
    """Tool findings on each step's line AND on the data-table rows under it -
    the professor judged the step together with its table."""
    from collections import defaultdict
    from sample_steps import discover_projects
    sa = _analyzer()
    specs = {label: s for label, _r, s in discover_projects()}[EXPERT_REPO]
    by_file = defaultdict(list)
    for it in items.values():
        by_file[it["file"]].append(it)
    pred = {}
    for rel, its in by_file.items():
        path = os.path.join(specs, rel)
        text = sa.read_spec_text(path)
        lines = text.splitlines()
        rows = sa.analyze_text(rel, text)
        by_line = defaultdict(set)
        for r in rows:
            try:
                by_line[int(r["line"])].add(r["smell"])
            except (TypeError, ValueError):
                pass
        for it in its:
            span, n = [it["line"]], it["line"]
            while n < len(lines) and (lines[n].strip().startswith("|") or (not lines[n].strip() and n + 1 < len(lines)
                                                                       and lines[n + 1].strip().startswith("|"))):
                n += 1
                span.append(n)
            found = set().union(*(by_line.get(x, set()) for x in span))
            pred[it["id"]] = {s for s in found if s in EXPERT_SMELLS}
    return pred


def expert_section(per_type=False, quiet=False):
    ex = load_expert()
    if not ex:
        return None
    t = time.time()
    pred = tool_on_expert_steps(ex)
    gold = {i: v["codes"] for i, v in ex.items()}
    ids = sorted(ex)
    from evaluation import cohen_kappa, prf
    tp = fp = fn = 0
    per = {}
    for s in EXPERT_SMELLS:
        a = sum(1 for i in ids if s in gold[i] and s in pred[i])
        b = sum(1 for i in ids if s not in gold[i] and s in pred[i])
        c = sum(1 for i in ids if s in gold[i] and s not in pred[i])
        tp, fp, fn = tp + a, fp + b, fn + c
        if a + b + c:
            per[s] = prf(a, b, c).to_dict()
    mi = prf(tp, fp, fn).to_dict()
    flat_g = [s in gold[i] for i in ids for s in EXPERT_SMELLS]
    flat_p = [s in pred[i] for i in ids for s in EXPERT_SMELLS]
    kap = cohen_kappa(flat_p, flat_g)
    same = sum(1 for i in ids if gold[i] == pred[i])
    clean_g = [i for i in ids if not gold[i]]
    clean_both = sum(1 for i in clean_g if not pred[i])
    res = {"steps": len(ids), "micro": mi, "kappa": kap, "same": same, "per_type": per,
           "prof_clean": len(clean_g), "both_clean": clean_both, "pred": pred, "gold": gold, "items": ex,
           "seconds": time.time() - t}
    if quiet:
        return res
    rule(f"Tool vs professor (expert)  -  {len(ids)} gauge-tests steps, {len(EXPERT_SMELLS)} judgement smells")
    print(f"  Tool run now on the professor's steps in {res['seconds']:.1f} s")
    table(["", "value"], [
        ["Steps where tool and professor give exactly the same answer", B(f"{same} of {len(ids)} ({100 * same / len(ids):.1f}%)")],
        ["Steps the professor called clean that the tool also left clean", f"{clean_both} of {len(clean_g)}"],
        ["Precision (tool findings the professor agrees with)", _p(mi["precision"]) + f"  ({mi['tp']} of {mi['tp'] + mi['fp']})"],
        ["Recall (professor's smells the tool also found)", _p(mi["recall"]) + f"  ({mi['tp']} of {mi['tp'] + mi['fn']})"],
        ["F1", B(_p(mi["f1"]))],
        ["Cohen's kappa (every step x smell decision)", _k(kap)],
    ], ["<", "<"])
    if per_type:
        prow = [[s, str(v["tp"] + v["fn"]), str(v["tp"] + v["fp"]), str(v["tp"]), str(v["fp"]), str(v["fn"])]
                for s, v in sorted(per.items(), key=lambda kv: -(kv[1]["tp"] + kv[1]["fn"] + kv[1]["fp"]))]
        print()
        table(["smell type", "professor", "tool", "both", "tool only", "professor only"], prow)
    return res


def cmd_expert(args):
    res = expert_section(per_type=True)
    if res is None:
        print(R("No professor answers found in " + _rel(EXPERT_STUDY)))
        return 1
    if args.all or args.disagreements:
        rule("Step by step" if args.all else "Steps where the tool and the professor differ")
        for i in sorted(res["items"], key=lambda x: int(x[1:])):
            g, p = res["gold"][i], res["pred"][i]
            if args.disagreements and g == p:
                continue
            it = res["items"][i]
            mark = G("same") if g == p else Y("differs")
            print(f"\n{B(i)} {mark}  {D(it['file'] + ':' + str(it['line']))}")
            print("  * " + it["step"])
            print(f"    professor: {', '.join(sorted(g)) or 'none'}")
            print(f"    tool:      {', '.join(sorted(p)) or 'none'}")
    return 0


def cmd_try(args):
    steps = args.steps or []
    if not steps:
        print("Type steps one per line, empty line to finish:")
        while True:
            s = _ask("  * ")
            if not s:
                break
            steps.append(s)
    if not steps:
        return 0
    text = "# Live demo\n\n## Steps typed by the examiner\n" + "".join(f"* {s.lstrip('* ').strip()}\n" for s in steps)
    t = time.time()
    rows = _analyzer().analyze_text("typed.spec", text)
    print(D(f"analysed in {time.time() - t:.2f} s"))
    for n, s in enumerate(steps, 4):
        found = [r for r in rows if str(r.get("line")) == str(n)]
        print("\n" + B("* " + s.lstrip("* ").strip()))
        if not found:
            print("  " + G("no smell found"))
        for r in found:
            scope = "" if r["smell"] in STEP_SMELLS else D("  [needs the scenario around it]")
            code = CODE_OF.get(r["smell"], "")
            print(f"  {Y(r['smell'])} {D(code)}  matched {r.get('matched_text', '')!r}{scope}")
            fix = str(r.get("exact_fix", "")).splitlines()[0] if r.get("exact_fix") else ""
            if fix:
                print(D(f"     fix: {fix}"))
    other = [r for r in rows if not str(r.get("line", "")).isdigit() or int(r["line"]) < 4]
    for r in other:
        print(D(f"\n  (spec-level: {r['smell']})"))
    return 0


HUMAN_HOWTO_LAST = ("When both of you are done:  python experiments/annotation/score_annotations.py "
                    "--study experiments/annotation/study_human --out experiments/results/human_annotation")


def cmd_human_packet(args):
    from openpyxl import load_workbook
    from sample_steps import discover_projects, impl_targets, write_workbook
    if os.path.exists(os.path.join(HUMAN_STUDY, "annotation_A.xlsx")) and not args.force:
        print(R(f"{_rel(HUMAN_STUDY)} already has workbooks - labels may be in progress. Use --force to overwrite."))
        return 1
    with open(os.path.join(LLM_STUDY, "manifest.csv"), encoding="utf-8-sig") as f:
        rows = [r for r in csv.DictReader(f) if not _removed(r["repo"])]
    rng = random.Random(args.seed)
    by_repo = {}
    for r in rows:
        by_repo.setdefault(r["repo"], []).append(r)
    n = min(args.n, len(rows))
    alloc = {k: round(n * len(v) / len(rows)) for k, v in by_repo.items()}
    while sum(alloc.values()) != n:                    # fix rounding
        k = max(by_repo, key=lambda k: len(by_repo[k]) - alloc[k]) if sum(alloc.values()) < n \
            else max(alloc, key=alloc.get)
        alloc[k] += 1 if sum(alloc.values()) < n else -1
    chosen = set()
    for k, v in by_repo.items():
        chosen |= {r["id"] for r in rng.sample(v, alloc[k])}
    sample = [r for r in rows if r["id"] in chosen]    # keeps the held-out (already shuffled) order
    targets = {label: impl_targets(root) for label, root, _ in discover_projects()}
    os.makedirs(HUMAN_STUDY, exist_ok=True)
    with open(os.path.join(HUMAN_STUDY, "manifest.csv"), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=["id", "repo", "file", "line", "scenario", "step_text"])
        w.writeheader()
        w.writerows(sample)
    for who in "AB":
        p = os.path.join(HUMAN_STUDY, f"annotation_{who}.xlsx")
        write_workbook(p, [dict(r, line=int(r["line"])) for r in sample], targets)
        wb = load_workbook(p)
        ws = wb["How to label"]
        ws.cell(row=ws.max_row, column=1).value = HUMAN_HOWTO_LAST
        ws.append([""])
        ws.append(["The 'Correct implementation' column is optional in this study; the smell codes are required."])
        wb.save(p)
    print(f"{len(sample)} held-out steps chosen (seed {args.seed}): "
          + ", ".join(f"{k} {v}" for k, v in alloc.items() if v))
    print(f"Workbooks for two people: {_rel(HUMAN_STUDY)}/annotation_A.xlsx and annotation_B.xlsx")
    print("They contain only the steps and the definitions - no LLM labels and no tool output.")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd")
    s = sub.add_parser("score", help="run the tool now and score it against the reference labels")
    s.add_argument("--per-type", action="store_true")
    s.add_argument("--mapping", action="store_true", help="also score the three mapping modes (about 2 min)")
    p = sub.add_parser("spot", help="examiner judges random steps")
    p.add_argument("-n", type=int, default=5)
    p.add_argument("--seed", type=int)
    p.add_argument("--blind", action="store_true", help="examiner labels each step before seeing the answers")
    p.add_argument("--human", action="store_true", help="draw from the human-labelled steps")
    sh = sub.add_parser("show", help="everything about one step")
    sh.add_argument("id")
    t = sub.add_parser("try", help="analyse steps typed on the spot")
    t.add_argument("steps", nargs="*")
    h = sub.add_parser("human-packet", help="blank workbooks for two human annotators")
    h.add_argument("-n", type=int, default=100)
    h.add_argument("--seed", type=int, default=20261226)
    h.add_argument("--force", action="store_true")
    e = sub.add_parser("expert", help="tool vs the professor's answers, with details")
    e.add_argument("--disagreements", action="store_true", help="list the steps where they differ")
    e.add_argument("--all", action="store_true", help="list every step")
    sub.add_parser("freeze", help="record SHA-256 fingerprints of the reference labels")
    args = ap.parse_args(argv)
    if args.cmd is None:
        args = ap.parse_args(["score"] + (argv or sys.argv[1:]))
    return {"score": cmd_score, "spot": cmd_spot, "show": cmd_show, "try": cmd_try,
            "human-packet": cmd_human_packet, "freeze": cmd_freeze, "expert": cmd_expert}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
