# real_projects/ — real-world Gauge projects for validation

Unmodified snapshots of public Gauge repositories, downloaded from GitHub so the
tool can be demonstrated on real specifications instead of the hand-written
fixtures in `../BDD_Testing/specs/`.

> **This folder sits beside `BDD_Testing/`, not inside it — deliberately.** Gauge
> scans a project's whole tree for `.cpt` concept files, so keeping a downloaded
> Gauge project inside `BDD_Testing/` makes Gauge report *"Duplicate concept
> definition"* and breaks both `gauge run` and editor go-to-definition for our own
> specs. Do not move these folders into the project.

**Nothing in these folders has been edited.** They are source material: if a
result looks wrong, the spec is what the project's own authors wrote.

| Folder | Repository | Impl language | Why it was chosen |
|---|---|---|---|
| `gauge-tests-master/` | [getgauge/gauge-tests](https://github.com/getgauge/gauge-tests) | Java | Gauge's **own** functional test suite — the most authentic hand-written specs there are, using advanced constructs (concepts, data tables, teardown, tags, table parameters) |
| `taiko-master/` | [getgauge/taiko](https://github.com/getgauge/taiko) | JavaScript | Popular production project (3.7k stars); live, maintained specs |
| `python-selenium-master/` | [getgauge-examples/python-selenium](https://github.com/getgauge-examples/python-selenium) | **Python** | Python `@step` implementations, so **Phase 2 NLP mapping applies** |
| `java-maven-selenium-master/` | [getgauge-examples/java-maven-selenium](https://github.com/getgauge-examples/java-maven-selenium) | Java | Most-starred official example (48 stars) |

`_archives/` holds the downloaded `.zip` files; `_results/` holds every generated
report. Both are reproducible and safe to delete.

## Reproducing

Run these from inside `BDD_Testing/`:

```bash
# analyse one project (Phase 1 always, Phase 2 when Python impls exist)
python run_on_project.py ../real_projects/gauge-tests-master

# spec folder is not <root>/specs (taiko nests them) -- auto-detected, or:
python run_on_project.py ../real_projects/taiko-master --specs tests/functional-tests/specs

# analyse, then open the dashboard on THOSE results
python run_on_project.py ../real_projects/python-selenium-master --serve
```

Re-downloading (no `git` required), from `E:\BDD_Testing (2)`:

```powershell
Invoke-WebRequest -Uri "https://codeload.github.com/getgauge/gauge-tests/zip/refs/heads/master" `
                  -OutFile "real_projects\_archives\gauge-tests.zip"
Expand-Archive "real_projects\_archives\gauge-tests.zip" -DestinationPath "real_projects"
```

## Results

See `../BDD_Testing/REAL_DATA_VALIDATION.md` for the measured findings and the
bugs this exercise exposed.
