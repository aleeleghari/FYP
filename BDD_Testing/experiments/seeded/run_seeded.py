#!/usr/bin/env python
"""
Seeded-smell benchmark: score the detector on steps whose smells are known
by construction.

    python experiments/seeded/run_seeded.py

cases.json was written from the smell definitions alone by an author who never
saw the detector (see brief.md). Its SHA-256 is printed and stored with the
results so the benchmark cannot be edited silently after scoring.

Every case becomes a one-step scenario in a generated spec; the detector's
step-level smells on that line (the 34 codes of the annotation study) are
compared with the case's `expected` set.

Outputs: experiments/results/seeded_results.{md,json}
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
EXP = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(EXP, "annotation"))

from common import CODES, CODE_OF, RESULTS, STEP_SMELLS   # noqa: E402

import smell_analysis as sa                               # noqa: E402
from evaluation import prf                                # noqa: E402

CASES = os.path.join(HERE, "cases.json")


def load_cases(path=CASES):
    raw = open(path, "rb").read()
    cases = json.loads(raw.decode("utf-8"))
    for c in cases:
        bad = [x for x in c["expected"] + ([c["planted"]] if c.get("planted") else []) if x not in CODES]
        if bad:
            raise ValueError(f"{c['id']}: unknown codes {bad}")
    return cases, hashlib.sha256(raw).hexdigest()


def detect(cases):
    """{case id: set of smell names the detector reports on that step}."""
    lines, where = ["# Seeded benchmark", ""], {}
    for c in cases:
        lines += [f"## Case {c['id']}", ""]
        where[len(lines) + 1] = c["id"]          # 1-based line of the step
        lines += [f"* {c['text']}", ""]
    rows = sa.analyze_text("seeded.spec", "\n".join(lines) + "\n")
    got = {c["id"]: set() for c in cases}
    for r in rows:
        cid = where.get(r.get("line"))
        if cid and r["smell"] in STEP_SMELLS:
            got[cid].add(r["smell"])
    return got


def score(cases, got):
    gold = {c["id"]: {CODES[x] for x in c["expected"]} for c in cases}
    per, T = {}, [0, 0, 0]
    for s in STEP_SMELLS:
        tp = sum(1 for i in gold if s in gold[i] and s in got[i])
        fp = sum(1 for i in gold if s not in gold[i] and s in got[i])
        fn = sum(1 for i in gold if s in gold[i] and s not in got[i])
        T = [T[0] + tp, T[1] + fp, T[2] + fn]
        if tp + fp + fn:
            per[s] = prf(tp, fp, fn).to_dict()
    fs = [v["f1"] for v in per.values()]
    # planted-smell recall: was the smell the case was written for detected?
    pos = [c for c in cases if c["kind"] == "positive"]
    hit = sum(1 for c in pos if CODES[c["planted"]] in got[c["id"]])
    near = [c for c in cases if c["kind"] == "near_miss"]
    near_fp = sum(1 for c in near if CODES[c["planted"]] in got[c["id"]])
    clean = [c for c in cases if c["kind"] == "clean"]
    clean_fp = sum(1 for c in clean if got[c["id"]])
    return {"micro": prf(*T).to_dict(), "macro_f1": round(sum(fs) / len(fs), 4) if fs else 0.0,
            "per_type": per,
            "planted_recall": {"hit": hit, "n": len(pos), "rate": round(hit / len(pos), 4) if pos else 0},
            "near_miss_false_alarms": {"n_flagged": near_fp, "n": len(near)},
            "clean_steps_flagged": {"n_flagged": clean_fp, "n": len(clean)},
            "misses": [{"id": c["id"], "planted": c["planted"], "text": c["text"],
                        "got": sorted(CODE_OF[s] for s in got[c["id"]])}
                       for c in pos if CODES[c["planted"]] not in got[c["id"]]],
            "false_alarms": [{"id": c["id"], "kind": c["kind"], "text": c["text"],
                              "expected": c["expected"],
                              "extra": sorted(CODE_OF[s] for s in got[c["id"]] - {CODES[x] for x in c["expected"]})}
                             for c in cases if got[c["id"]] - {CODES[x] for x in c["expected"]}]}


def render(r) -> str:
    m = r["score"]["micro"]
    s = r["score"]
    L = ["# Seeded-smell benchmark - results", "",
         f"Generated {r['generated']} · {r['n_cases']} cases · cases.json SHA-256 `{r['sha256'][:16]}…`", "",
         f"- Micro precision **{m['precision']:.3f}**, recall **{m['recall']:.3f}**, F1 **{m['f1']:.3f}** · macro F1 {s['macro_f1']:.3f}",
         f"- Planted smell detected: {s['planted_recall']['hit']} / {s['planted_recall']['n']} ({100 * s['planted_recall']['rate']:.1f}%)",
         f"- Near-misses wrongly flagged with the imitated smell: {s['near_miss_false_alarms']['n_flagged']} / {s['near_miss_false_alarms']['n']}",
         f"- Clean steps with any finding: {s['clean_steps_flagged']['n_flagged']} / {s['clean_steps_flagged']['n']}", "",
         "| Code | Smell | precision | recall | F1 | TP | FP | FN |", "|---|---|---|---|---|---|---|---|"]
    for name in STEP_SMELLS:
        v = s["per_type"].get(name)
        if v:
            L.append(f"| {CODE_OF[name]} | {name} | {v['precision']:.3f} | {v['recall']:.3f} | {v['f1']:.3f} | {v['tp']} | {v['fp']} | {v['fn']} |")
    L += ["", f"## Missed planted smells ({len(s['misses'])})", ""]
    L += [f"- {x['id']} {x['planted']}: {x['text']}  (tool: {', '.join(x['got']) or 'nothing'})" for x in s["misses"]]
    L += ["", f"## Findings not in the expected set ({len(s['false_alarms'])})", ""]
    L += [f"- {x['id']} [{x['kind']}] +{', '.join(x['extra'])}: {x['text']}" for x in s["false_alarms"]]
    return "\n".join(L) + "\n"


def main(argv=None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description="Score the detector on a seeded benchmark.")
    ap.add_argument("--cases", default=CASES, help="cases.json (default: development benchmark)")
    ap.add_argument("--name", default="seeded_results", help="output file name in experiments/results")
    args = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):          # Windows console: non-ASCII steps
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    cases, digest = load_cases(args.cases)
    got = detect(cases)
    result = {"generated": time.strftime("%Y-%m-%d %H:%M"), "sha256": digest,
              "n_cases": len(cases), "score": score(cases, got)}
    os.makedirs(RESULTS, exist_ok=True)
    with open(os.path.join(RESULTS, args.name + ".json"), "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2)
    text = render(result)
    with open(os.path.join(RESULTS, args.name + ".md"), "w", encoding="utf-8") as f:
        f.write(text)
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
