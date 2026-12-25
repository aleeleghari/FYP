"""Checks the tool's 30 EXACT smells on the three real Gauge projects of the report.

Put this file in the BDD_Testing folder (next to run_on_project.py); exact_oracle.py stays in experiments/. Then run:
    python run_exact_check.py
It downloads the projects, runs the tool on them, runs the exact checker and compares the two.
It changes no file of the tool. It writes exact_check_results.json next to this file.
"""
import io, json, os, subprocess, sys, tempfile, urllib.request, zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ORACLE = next((p for p in (os.path.join(HERE, "experiments", "exact_oracle.py"), os.path.join(HERE, "exact_oracle.py"))
               if os.path.exists(p)), None)
if not os.path.exists(os.path.join(HERE, "run_on_project.py")):
    sys.exit("Please put this file in the BDD_Testing folder, next to run_on_project.py.")
if ORACLE is None:
    sys.exit("exact_oracle.py was not found. Put it in the BDD_Testing/experiments folder.")

import importlib.util
MISSING = [m for m in ("pandas", "numpy", "spacy", "sklearn") if importlib.util.find_spec(m) is None]
if MISSING:
    sys.exit("Your tool needs these Python packages first: " + ", ".join(MISSING))

PROJECTS = {   # the exact versions used in the report
    "gauge-tests": ("getgauge/gauge-tests", "00a5bdc40d2fbda7e8f346e6629f63239e714d1c"),
    "python-selenium": ("getgauge-examples/python-selenium", "f17f0aa7e5aafa915484979f06a7a75cd7b7c4ab"),
    "java-maven-selenium": ("getgauge-examples/java-maven-selenium", "1828ce9888b3db0407ed57f8fc72ec14c7aac4e2"),
}


def run(cmd):
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    r = subprocess.run([sys.executable] + cmd, cwd=HERE, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if r.returncode:
        sys.exit(r.stdout.decode("utf-8", "replace")[-3000:] + "\nStopped: please send this message back.")
    return r.stdout.decode("utf-8", "replace")


def scores(tp, fp, fn):
    p = tp / (tp + fp) if tp + fp else 0
    r = tp / (tp + fn) if tp + fn else 0
    return p, r, (2 * p * r / (p + r) if p + r else 0)


def main():
    tmp, result, total = tempfile.mkdtemp(prefix="exact_"), {}, [0, 0, 0]
    for name, (repo, sha) in PROJECTS.items():
        print(name)
        print("  downloading ...")
        data = urllib.request.urlopen(f"https://codeload.github.com/{repo}/zip/{sha}", timeout=120).read()
        zipfile.ZipFile(io.BytesIO(data)).extractall(tmp)
        root = os.path.join(tmp, name)
        os.rename(os.path.join(tmp, f"{repo.split('/')[1]}-{sha}"), root)
        out = os.path.join(tmp, "out_" + name)
        print("  running your tool ...")
        log = run(["run_on_project.py", root, "--output-dir", out, "--skip-mapping"])
        found = [os.path.join(d, f) for d, _, fs in os.walk(out) for f in fs
                 if f.endswith("_smells.csv") and "mapping" not in f]
        if len(found) != 1:
            sys.exit(log[-3000:] + f"\nThe tool wrote no smell file for {name}: please send this message back.")
        print("  running the exact checker ...")
        js = os.path.join(tmp, name + ".json")
        run([ORACLE, json.dumps([[name, os.path.join(root, "specs"), found[0]]]), js])
        with open(js, encoding="utf-8") as f:
            res = json.load(f)
        result[name] = res
        c = [sum(v[k] for v in res.values()) for k in ("tp", "fp", "fn")]
        total = [a + b for a, b in zip(total, c)]
        line = "    {:34s} {:>13} {:>15} {:>8} {:>12} {:>7}".format
        print(line("Smell", "Your tool", "Exact checker", "Same", "False alarm", "Missed"))
        rows = [(k, v["tp"], v["fp"], v["fn"]) for k, v in res.items() if v["tp"] or v["fp"] or v["fn"]] + [("TOTAL", *c)]
        for smell, tp, fp, fn in rows:
            print(line(smell, tp + fp, tp + fn, tp, fp, fn))
    p, r, f1 = scores(*total)
    print("\nALL THREE PROJECTS")
    print(f"your tool found {total[0] + total[1]}   exact checker found {total[0] + total[2]}")
    print(f"correct {total[0]}   false alarms {total[1]}   missed {total[2]}")
    print(f"precision {p:.1%}   recall {r:.1%}   F1 {f1:.1%}")
    result["all"] = dict(tp=total[0], fp=total[1], fn=total[2], precision=round(p, 4), recall=round(r, 4), f1=round(f1, 4))
    with open(os.path.join(HERE, "exact_check_results.json"), "w", encoding="utf-8") as f:
        json.dump(result, f, indent=1)


if __name__ == "__main__":
    main()