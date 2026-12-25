"""Runs the mapping modes of the BDD Smell Detector, Deep (Sentence-BERT) included, on the three real
Gauge projects of the report (961 steps) and scores them with Gauge's own step rule.

Put this file inside the BDD_Testing folder (next to mapping_engine.py) and run:
    pip install sentence-transformers
    python run_deep_mapping.py
It changes no file of the tool. It writes deep_mapping_results.json and deep_mapping_steps.csv.
"""
import csv, io, json, os, re, sys, tempfile, time, urllib.request, zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
if not os.path.exists(os.path.join(HERE, "mapping_engine.py")):
    sys.exit("Please put this file in the BDD_Testing folder, next to mapping_engine.py, and run it again.")
sys.path.insert(0, HERE)
import numpy as np
import gauge_parser as gp
from mapping_engine import MappingEngine, abstract_arguments

PROJECTS = {   # the exact versions used in the report
    "gauge-tests": ("getgauge/gauge-tests", "00a5bdc40d2fbda7e8f346e6629f63239e714d1c", 926),
    "python-selenium": ("getgauge-examples/python-selenium", "f17f0aa7e5aafa915484979f06a7a75cd7b7c4ab", 18),
    "java-maven-selenium": ("getgauge-examples/java-maven-selenium", "1828ce9888b3db0407ed57f8fc72ec14c7aac4e2", 17),
}
MODES = [("tfidf", "Fast"), ("combined", "Semantic"), ("sbert", "Deep")]
if "--skip-deep" in sys.argv:
    MODES = MODES[:2]
else:
    try:
        import sentence_transformers  # noqa: F401
    except ImportError:
        sys.exit("Sentence-BERT is not installed. Run:  pip install sentence-transformers")

# ---- answer key: Gauge's own rule (same text once arguments are replaced by a placeholder); no tool code used
ARG = re.compile(r'<[^<>]*>|"[^"]*"')


def sig(text, table=False):
    return " ".join(ARG.sub("{}", text).split()).strip() + (" {}" if table else "")


def tables(specs):
    out = {}
    for dp, _, fn in os.walk(specs):
        for f in fn:
            if f.endswith(".spec"):
                p = os.path.join(dp, f)
                L = open(p, encoding="utf-8", errors="replace").read().splitlines()
                for i, line in enumerate(L):
                    if re.match(r"\*\s+\S", line):
                        j = i + 1
                        while j < len(L) and not L[j].strip():
                            j += 1
                        out[(os.path.relpath(p, specs).replace(os.sep, "/"), i + 1)] = j < len(L) and L[j].lstrip().startswith("|")
    return out


def fetch(repo, sha, where):
    local = os.environ.get("GAUGE_PROJECTS")          # optional: folder that already holds the projects
    if local:
        return os.path.join(local, repo.split("/")[1])
    print("  downloading", repo, "...")
    data = urllib.request.urlopen(f"https://codeload.github.com/{repo}/zip/{sha}", timeout=120).read()
    zipfile.ZipFile(io.BytesIO(data)).extractall(where)
    return os.path.join(where, f"{repo.split('/')[1]}-{sha}")


def main():
    tmp, res, rows = tempfile.mkdtemp(prefix="gauge_"), {}, []
    for name, (repo, sha, expected) in PROJECTS.items():
        print(name)
        root = fetch(repo, sha, tmp); specs = os.path.join(root, "specs")
        pr = gp.load_project(root, specs_subdir=specs); tab = tables(specs)
        items = [dict(file=s.spec_id.replace("\\", "/"), text=st.text, line=st.line_no,
                      match=st.text_without_keyword or st.text) for s, _, st in pr.all_spec_steps]
        if len(items) != expected:
            sys.exit(f"Expected {expected} steps in {name} but found {len(items)}: stop and report this.")
        targets = list(pr.impls) + gp.concepts_as_impls(pr.concepts)
        tsig = [sig(t.step_text) for t in targets]
        gold = [sig(i["text"], tab.get((i["file"], i["line"]), False)) for i in items]
        for mode, label in MODES:
            eng = MappingEngine(representation=mode)
            eng._embed_groups([["warm up"], ["warm up"], []])      # load the model before timing
            t0 = time.perf_counter(); m = eng.map_project(pr); dt = time.perf_counter() - t0
            link = {(l.spec_file.replace("\\", "/"), l.step_line): l for l in m.links}
            tv, sv, _ = eng._embed_groups([[abstract_arguments(t.step_text) for t in targets],
                                           [abstract_arguments(i["match"]) for i in items], []])
            nrm = np.linalg.norm(tv, axis=1)
            S = np.vstack([eng._cosine_to_all(v, tv, nrm.copy()) for v in sv])
            wrong = np.array([max((S[k, j] for j, s in enumerate(tsig) if s != g), default=0.0) for k, g in enumerate(gold)])
            ok = 0
            for k, (i, g) in enumerate(zip(items, gold)):
                l = link[(i["file"], i["line"])]
                good = g in tsig and not l.orphaned and sig(l.matched_step_text) == g
                ok += good
                rows.append([name, label, i["file"], i["line"], i["text"], "" if l.orphaned else l.matched_step_text,
                             round(float(l.score), 4), round(float(wrong[k]), 4), "correct" if good else "WRONG"])
            r = dict(steps=len(items), mapped=int(m.mapped_count), correct=int(ok), threshold=float(eng.threshold),
                     wrong_above_threshold=int((wrong >= eng.threshold).sum()), wrong_above_050=int((wrong >= .5).sum()),
                     unused=len(m.unmapped_impls), seconds=round(dt, 2))
            res.setdefault(label, {})[name] = r
            print(f"  {label:9s} mapped {r['mapped']}/{r['steps']}  correct {r['correct']}/{r['steps']}  {dt:.1f} s")
    print("\nALL THREE PROJECTS")
    for label, d in res.items():
        t = {k: sum(x[k] for x in d.values()) for k in ("steps", "mapped", "correct", "wrong_above_threshold", "wrong_above_050", "unused")}
        t["seconds"] = round(sum(x["seconds"] for x in d.values()), 1); t["threshold"] = next(iter(d.values()))["threshold"]
        d["all"] = t
        print(f"{label:9s} threshold {t['threshold']:.2f} | coverage {t['mapped']}/{t['steps']} | mapped correctly {t['correct']}/{t['steps']} | "
              f"second impl. above threshold {t['wrong_above_threshold']} ({t['wrong_above_threshold']/t['steps']:.1%}) | unused found {t['unused']} | {t['seconds']} s")
    try:
        import sentence_transformers as st; res["versions"] = {"sentence_transformers": st.__version__, "python": sys.version.split()[0]}
    except ImportError:
        pass
    json.dump(res, open(os.path.join(HERE, "deep_mapping_results.json"), "w"), indent=1)
    with open(os.path.join(HERE, "deep_mapping_steps.csv"), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f); w.writerow(["project", "mode", "spec file", "line", "step", "mapped to", "score", "best wrong score", "result"]); w.writerows(rows)
    print("\nDone. Send back deep_mapping_results.json and deep_mapping_steps.csv")


if __name__ == "__main__":
    main()