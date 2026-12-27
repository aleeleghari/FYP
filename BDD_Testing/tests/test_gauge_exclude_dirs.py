"""The project loader skips the folders Gauge is told to skip (gauge_exclude_dirs).

The dashboard stores uploaded projects in uploads/ inside this project. Their
.cpt concepts and Java @Step code were loaded as if they belonged to this
project, so mapping on the example specs compared against 131 targets instead
of 26 (Semantic mode accuracy on the held-out steps fell from 67.1% to 54.1%).
"""

import os
import textwrap

import gauge_parser as gp


def _write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(textwrap.dedent(text))


def _project(tmp_path, properties=None):
    root = str(tmp_path)
    _write(os.path.join(root, "specs", "a.spec"), "# A\n## S\n* Log in\n")
    _write(os.path.join(root, "specs", "own.cpt"), "# Log in\n* Open the page\n")
    _write(os.path.join(root, "uploads", "x1", "other.cpt"), "# Console should contain <text>\n* Check it\n")
    _write(os.path.join(root, "uploads", "x1", "src", "Steps.java"),
           'class Steps { @Step("Run the other project") public void run() {} }\n')
    if properties is not None:
        _write(os.path.join(root, "env", "default", "default.properties"), properties)
    return root


def test_excluded_folder_is_not_loaded(tmp_path):
    root = _project(tmp_path, "# comment\ngauge_exclude_dirs = uploads\n")
    p = gp.load_project(root, specs_subdir="specs")
    assert [c.name for c in p.concepts] == ["Log in"]
    assert p.impls == []


def test_without_the_setting_everything_is_loaded(tmp_path):
    root = _project(tmp_path)
    p = gp.load_project(root, specs_subdir="specs")
    assert len(p.concepts) == 2
    assert [i.step_text for i in p.impls] == ["Run the other project"]


def test_several_folders_and_nested_paths(tmp_path):
    root = _project(tmp_path, "gauge_exclude_dirs = build_out, uploads/x1/\n")
    _write(os.path.join(root, "uploads", "keep", "kept.cpt"), "# Kept concept\n* Step\n")
    excluded = gp.gauge_excluded_dirs(root)
    assert os.path.normcase(os.path.abspath(os.path.join(root, "uploads", "x1"))) in excluded
    p = gp.load_project(root, specs_subdir="specs")
    assert sorted(c.name for c in p.concepts) == ["Kept concept", "Log in"]
    assert p.impls == []


def test_this_project_loads_only_its_own_targets():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if not gp.gauge_excluded_dirs(root):
        return                          # env file not present in this checkout
    p = gp.load_project(root, specs_subdir="specs")
    sources = {i.source_path.split("/")[0] for i in p.impls} | {c.source_path.split("/")[0] for c in p.concepts}
    assert "uploads" not in sources
