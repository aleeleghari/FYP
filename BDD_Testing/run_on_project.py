#!/usr/bin/env python
"""
run_on_project.py — point the whole tool at ANY Gauge project.

Analyses an external Gauge project (Phase 1 smell detection, and Phase 2 NLP
mapping when the project has Python `@step` implementations), writes its results
next to the project, and optionally launches the dashboard against them.

    # analyse a real project
    python run_on_project.py ../real_projects/gauge-tests-master

    # analyse it and open the dashboard on the results
    python run_on_project.py ../real_projects/python-selenium-master --serve

    # spec folder is not <root>/specs
    python run_on_project.py ../real_projects/taiko-master --specs tests/functional-tests/specs

Nothing here changes how detection or mapping work; it only wires the existing
modules up to a different project root. Results are written to
<output-dir>/<project-name>_{smells.csv,results.json,traceability.csv}.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
# real_projects/ lives OUTSIDE this Gauge project on purpose: Gauge scans the
# whole project tree for .cpt concept files, so a downloaded project kept inside
# it makes Gauge report "Duplicate concept definition" and breaks `gauge run`
# plus editor go-to-definition for our own specs.
REAL_PROJECTS = os.path.join(os.path.dirname(BASE_DIR), "real_projects")
DEFAULT_OUT = os.path.join(REAL_PROJECTS, "_results")
IGNORED_DIRS = {'.git', '.hg', '.svn', '.venv', 'venv', '__pycache__', 'node_modules', 'build', 'dist', 'target', '.idea', '.vscode'}


def find_specs_dir(root: str, override: str | None) -> str | None:
    """Locate the spec folder: an explicit override, <root>/specs, else the
    directory containing the most .spec files anywhere under root."""
    if override:
        p = override if os.path.isabs(override) else os.path.join(root, override)
        return p if os.path.isdir(p) else None

    default = os.path.join(root, "specs")
    if os.path.isdir(default) and _count_specs(default):
        return default

    best, best_n = None, 0
    for dirpath, dirnames, files in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in IGNORED_DIRS and not d.startswith('.')]
        n = sum(1 for f in files if f.endswith(".spec"))
        if n > best_n:
            best, best_n = dirpath, n
    return best


def _count_specs(path: str) -> int:
    return sum(1 for _, _, fs in os.walk(path) for f in fs if f.endswith(".spec"))


def phase1(project_name: str, specs_dir: str, out_dir: str) -> dict:
    """Run the smell detector (subprocess, so it re-reads specs fresh)."""
    smells_csv = os.path.join(out_dir, f"{project_name}_smells.csv")
    results_json = os.path.join(out_dir, f"{project_name}_results.json")
    env = {**os.environ, "SPECS_ROOT": specs_dir,
           "SMELL_REPORT_CSV": smells_csv, "RESULTS_FILE": results_json}
    r = subprocess.run([sys.executable, os.path.join(BASE_DIR, "smell_analysis.py")],
                       capture_output=True, text=True, env=env, cwd=BASE_DIR)
    if r.returncode != 0:
        print("  [ERROR] detection failed:")
        print(r.stderr[-2000:])
        return {}
    for line in r.stdout.splitlines():
        if line.startswith("[INFO] Scanned") or "complete" in line:
            print("   ", line.strip())
    with open(results_json, encoding="utf-8") as f:
        data = json.load(f)
    return {"results_json": results_json, "smells_csv": smells_csv,
            "specs": len(data.get("tests", [])),
            "smells": sum(len(t.get("smellDetails") or []) for t in data.get("tests", []))}


def has_python_impls(root: str) -> bool:
    impl_dir = os.path.join(root, "step_impl")
    if not os.path.isdir(impl_dir):
        return False
    for dirpath, _, files in os.walk(impl_dir):
        for f in files:
            if not f.endswith(".py"):
                continue
            try:
                with open(os.path.join(dirpath, f), encoding="utf-8", errors="replace") as fh:
                    if "@step" in fh.read():
                        return True
            except OSError:
                pass
    return False


def implementation_language(root: str, specs_dir: str) -> str:
    """'Python', 'Java', 'Python + Java' or '' -- the step code the mapping can
    use (Python @step functions in step_impl/, Java @Step methods anywhere)."""
    sys.path.insert(0, BASE_DIR)
    import gauge_parser as gp
    return gp.implementation_language(gp.load_project(root, specs_subdir=specs_dir))


def phase2(project_name: str, root: str, out_dir: str, representation: str,
           specs_dir: str) -> dict:
    """Run the NLP mapping pipeline and write the traceability report."""
    sys.path.insert(0, BASE_DIR)
    from mapping_smells import run_mapping_pipeline
    from report_generator import write_traceability_report, write_smell_report

    res = run_mapping_pipeline(root, representation=representation, specs_subdir=specs_dir)
    m = res["matrix"]
    trace = write_traceability_report(m, os.path.join(out_dir, f"{project_name}_traceability.csv"))
    write_smell_report(res["mapping_smells"], os.path.join(out_dir, f"{project_name}_mapping_smells.csv"))
    by_type: dict = {}
    for s in res["mapping_smells"]:
        by_type[s["smell"]] = by_type.get(s["smell"], 0) + 1
    return {"steps": m.total_steps, "mapped": m.mapped_count, "orphaned": m.orphan_count,
            "coverage": round(m.coverage * 100, 1), "unmapped_impls": len(m.unmapped_impls),
            "segments": res["segment_counts"], "mapping_smells": by_type, "traceability": trace}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Run the test-smell tool on any Gauge project.")
    ap.add_argument("project", help="path to the Gauge project root")
    ap.add_argument("--specs", help="spec folder, relative to the project root (auto-detected otherwise)")
    ap.add_argument("--output-dir", default=DEFAULT_OUT, help="where to write results")
    ap.add_argument("--representation", default=None,
                    choices=["combined", "embedding", "tfidf", "sbert"],
                    help="mapping feature space (default: sbert = Sentence-BERT when "
                         "requirements-experiments.txt is installed, else combined = "
                         "embeddings + TF-IDF)")
    ap.add_argument("--skip-mapping", action="store_true", help="Phase 1 only")
    ap.add_argument("--serve", action="store_true", help="launch the dashboard on these results")
    args = ap.parse_args(argv)
    if args.representation is None:
        sys.path.insert(0, BASE_DIR)
        from mapping_engine import sbert_available
        args.representation = "sbert" if sbert_available() else "combined"

    root = os.path.abspath(args.project)
    if not os.path.isdir(root):
        print(f"[ERROR] not a directory: {root}")
        return 2
    name = os.path.basename(root.rstrip(os.sep)) or "project"
    os.makedirs(args.output_dir, exist_ok=True)

    specs_dir = find_specs_dir(root, args.specs)
    if not specs_dir:
        print(f"[ERROR] found no .spec files under {root}")
        return 2

    print(f"\n{'=' * 64}\n  {name}\n{'=' * 64}")
    print(f"  project root : {root}")
    print(f"  spec folder  : {specs_dir}")

    print("\n  Phase 1 - specification smell detection")
    p1 = phase1(name, specs_dir, args.output_dir)
    if p1:
        print(f"    specs analysed : {p1['specs']}")
        print(f"    smells found   : {p1['smells']}")

    p2 = {}
    lang = "" if args.skip_mapping else implementation_language(root, specs_dir)
    if args.skip_mapping:
        print("\n  Phase 2 - skipped (--skip-mapping)")
    elif not lang:
        print("\n  Phase 2 - NOT APPLICABLE: no Python @step or Java @Step implementations found.")
        print("            Mapping supports Python and Java step code; Phase 1 above is language-agnostic.")
    else:
        print(f"\n  Phase 2 - NLP mapping ({args.representation}, {lang} step code)")
        p2 = phase2(name, root, args.output_dir, args.representation, specs_dir)
        print(f"    spec steps     : {p2['steps']}")
        print(f"    mapped/orphan  : {p2['mapped']} / {p2['orphaned']}  ({p2['coverage']}% coverage)")
        print(f"    unmapped impls : {p2['unmapped_impls']}")
        print(f"    segments       : {p2['segments']}")
        print(f"    mapping smells : {p2['mapping_smells']}")

    print(f"\n  Results in {args.output_dir}")

    if args.serve:
        if not p1:
            print("[ERROR] nothing to serve: Phase 1 produced no results")
            return 1
        env = {**os.environ, "SPECS_ROOT": specs_dir,
               "RESULTS_FILE": p1["results_json"], "PROJECT_ROOT": root,
               # this project's CSV, not ours: dashboard re-analysis writes it
               "SMELL_REPORT_CSV": p1["smells_csv"]}
        print("\n  Launching the dashboard on this project -- http://localhost:5000")
        print("  (Ctrl+C to stop)\n")
        return subprocess.call([sys.executable, os.path.join(BASE_DIR, "app.py")],
                               env=env, cwd=BASE_DIR)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
