"""Supervisor review, 2026-11-17 -- one test group per requested change.

1. A folder / several files can be uploaded and are analysed together.
2. Cross-file smells compare only the files uploaded together (never the
   project); the project is compared as a whole only when it is analysed.
3. Scenario names and comments are not analysed.
4. Hard-coded data passed the Gauge way (quoted argument, <parameter>, table
   cell) is not a smell; data written into the step wording still is.
5. History records every analysis, not only mapping runs.
6. "====" / "----" heading underlines (any length) are heading markup.
7./8. Ctrl+click goes to the implementation -- Python and Java.
"""
import io
import json
import os
import textwrap
from datetime import datetime, timedelta, timezone

import pytest

import app as app_module
import gauge_parser as gp
import smell_analysis as sa
from auth import SECRET_KEY
from usage_history import HistoryManager, SessionRecord


def _types(text):
    return [r["smell"] for r in sa.analyze_text("t.spec", textwrap.dedent(text))]


def _rows(text):
    return sa.analyze_text("t.spec", textwrap.dedent(text))


# ======================================================== 3. names & comments
def test_dash_list_items_are_comments_not_steps():
    rows = _rows("""\
        # Spec
        ## Scenario
        - maybe this comment says check it works somehow and then something else
        * Open the store page and verify the cart shows <count> items
        """)
    assert all(r["line"] != 3 for r in rows)
    assert not sa.STEP_RE.match("- a markdown list item")
    assert sa.STEP_RE.match("* a gauge step")


def test_free_text_comment_lines_are_not_analysed():
    rows = _rows("""\
        # Spec
        This comment mentions "https://shop.example.com", maybe, and password secret1.
        ## Scenario
        Another comment: if the user exists then log in and verify things work correctly.
        * Log out the customer
        """)
    assert {r["line"] for r in rows} & {2, 4} == set()


@pytest.mark.parametrize("title", [
    "Another scenario name that is very long and has more than twelve words in it for sure",
    "test",
    "x",
])
def test_scenario_titles_are_not_judged(title):
    types = _types(f"# Spec\n## {title}\n* Log out the customer\n")
    for name_rule in ("Verbose Scenario Names", "Inconsistent Naming", "Duplicate Scenario"):
        assert name_rule not in types


def test_same_scenario_title_twice_is_not_a_smell():
    types = _types("# Spec\n## Login\n* Log in as <user>\n## Login\n* Log out the customer\n")
    assert "Duplicate Scenario" not in types


# ===================================================== 6. heading underlines
def test_double_underline_is_the_spec_heading_not_a_scenario():
    text = textwrap.dedent("""\
        Parallel Execution
        ==================
        * Initialize a project named "parallel_exec"
        * Create a scenario "Scenario 11" in specification "Spec 1"
        * Create a scenario "Scenario 21" in specification "Spec 2"
        * Create a scenario "Scenario 31" in specification "Spec 3"
        * Create a scenario "Scenario 41" in specification "Spec 4"

        Execute specs
        -------------
        * Execute the current project
        * Console should contain "Successfully generated html-report"
        """)
    scen = sa.detect_scenarios(text.splitlines())
    assert [(s["level"], s["context"]) for s in scen] == [(1, True), (2, False)]
    rows = sa.analyze_text("t.spec", text)
    # context steps run before every scenario: no scenario rule fires on line 1
    assert not [r for r in rows if r["line"] == 1]


@pytest.mark.parametrize("under", ["=", "==", "===", "=" * 40])
def test_underline_of_any_length_makes_a_heading(under):
    lines = ["Short underline spec", under, "* Go to the store website", "",
             "First scenario", "--", "* Log out the customer"]
    scen = sa.detect_scenarios(lines)
    assert [s["title"] for s in scen] == ["Short underline spec", "First scenario"]
    spec = gp.parse_spec_text("t.spec", "\n".join(lines))
    assert spec.heading == "Short underline spec"
    assert [s.text for s in spec.context_steps] == ["Go to the store website"]
    assert [sc.title for sc in spec.scenarios] == ["First scenario"]


def test_underline_lines_never_carry_a_finding():
    text = "Spec title\n==========\n## A\n* Log in with customer name <n> and <p>\n\nB\n---\n* Clear previous login\n"
    rows = sa.analyze_text("t.spec", text)
    lines = text.splitlines()
    assert not [r for r in rows if r["line"] and sa.SETEXT_UNDER_RE.match(lines[int(r["line"]) - 1])]


def test_spec_without_spec_heading_keeps_its_first_scenario():
    spec = gp.parse_spec_text("t.spec", "## First\n* a step\n## Second\n* b step\n")
    assert spec.heading == ""
    assert [sc.title for sc in spec.scenarios] == ["First", "Second"]
    assert spec.context_steps == []


# =========================================================== 4. hard-coded
@pytest.mark.parametrize("step", [
    '* Sign up a new customer with name "Jann" email "jann.doe@example.com" and "password"',
    '* Open "https://shop.example.com/login" and log in as "admin" with "s3cret"',
    '* Write "specs/example.spec" with the content "INV-2024"',
    '* Check if the user "Scrooge" is logged in',
    '* Log in with customer name <name> and <password>',
])
def test_gauge_arguments_are_not_hard_coded_data(step):
    types = _types(f"# S\n## A\n{step}\n")
    assert not [t for t in types if t.startswith(("Hard-Coded", "Magic Value"))]


def test_table_cells_are_not_hard_coded_data():
    types = _types("""\
        # S
        ## A
        * Sign up as <name> with email <email> and <password>
           |name   |email               |password|path                  |
           |-------|--------------------|--------|----------------------|
           |John18 |john18@example.com  |secret1 |src/test/java/impls/a |
        """)
    assert not [t for t in types if t.startswith(("Hard-Coded", "Magic Value"))
                or t == "External Resource Dependency"]


@pytest.mark.parametrize("step, value", [
    ("* Log in with password secret123", "secret123"),
    ("* Enter the pin 4321 at the ATM", "4321"),
    ("* Book the delivery for 12/05/2026", "12/05/2026"),
    ("* Open the order INV-2024 details", "INV-2024"),
])
def test_data_written_into_the_wording_is_still_hard_coded(step, value):
    assert value in sa.find_unquoted_hardcoded_values(step)
    assert "Hard-Coded Data" in _types(f"# S\n## A\n{step}\n")


def test_values_in_wording_still_reported_by_their_own_rules():
    assert sa.find_numeric_literals("Add 200 items to the cart") == ["200"]
    types = _types("# S\n## A\n* Send the report to admin@shop.com\n")
    assert "Magic Value (Email)" in types


@pytest.mark.parametrize("step", ["* Log in with password field empty",
                                  "* Reset the password and log in again",
                                  "* Verify the token is expired"])
def test_credential_words_without_a_value_are_not_flagged(step):
    assert sa.find_unquoted_hardcoded_values(step) == []


def test_while_doing_something_is_not_a_loop():
    assert not sa.detect_steps_with_complex_loops(
        "Ensure success while executing current project with environment variables")
    assert sa.detect_steps_with_complex_loops("Refresh the page while the order is pending")


# ======================================================= 8. Java step code
JAVA = textwrap.dedent('''\
    import com.thoughtworks.gauge.Step;
    public class CustomerSignup {
        // @Step("Commented out step")
        @Step("Sign up as <customer> with email <customer@example.com> and <password>")
        public void registerCustomerWith(String customer, String email, String password) {
        }

        @Step({"Log out", "Sign out of the \\"store\\""})
        public void logOut() throws Exception {
        }
    }
    ''')


def test_java_step_methods_are_parsed():
    impls = gp.parse_java_step_text(JAVA, file="CustomerSignup.java")
    got = [(i.step_text, i.function, i.line_no) for i in impls]
    assert got == [
        ("Sign up as <customer> with email <customer@example.com> and <password>", "registerCustomerWith", 4),
        ("Log out", "logOut", 8),
        ('Sign out of the "store"', "logOut", 8),
    ]
    assert impls[0].params == ["customer", "email", "password"]


def test_inline_table_is_an_extra_step_argument():
    # gauge-tests: "Statistics generated should have" + table is implemented as
    # @Step("Statistics generated should have <table>")
    assert gp.gauge_step_signature("Statistics generated should have", has_table=True) == \
        gp.gauge_step_signature("Statistics generated should have <table>")
    spec = gp.parse_spec_text("t.spec", "# S\n## A\n* Statistics generated should have\n\n   |a  |b  |\n   |---|---|\n   |1  |2  |\n")
    assert spec.scenarios[0].steps[0].table is not None


def test_java_project_is_loaded_and_mapped(tmp_path):
    (tmp_path / "specs").mkdir()
    (tmp_path / "specs" / "signup.spec").write_text(
        "# Signup\n## New customer\n* Sign up as <name> with email <email> and <password>\n", encoding="utf-8")
    src = tmp_path / "src" / "test" / "java"
    src.mkdir(parents=True)
    (src / "CustomerSignup.java").write_text(JAVA, encoding="utf-8")
    (tmp_path / "target").mkdir()
    (tmp_path / "target" / "Copy.java").write_text(JAVA, encoding="utf-8")   # build output: ignored
    project = gp.load_project(str(tmp_path))
    assert gp.implementation_language(project) == "Java"
    assert len(project.impls) == 3
    assert project.impls[0].source_path == "src/test/java/CustomerSignup.java"


# ===================================================== dashboard API (1,2,5,7)
def _token():
    import jwt
    payload = {"user_id": "user1", "username": "user", "role": "user",
               "exp": datetime.now(timezone.utc) + timedelta(hours=1),
               "iat": datetime.now(timezone.utc)}
    return jwt.encode(payload, SECRET_KEY, algorithm="HS256")


@pytest.fixture
def api(tmp_path, monkeypatch):
    """Test client with uploads and history in a temporary folder; the
    dashboard is always switched back to the project afterwards."""
    monkeypatch.setattr(app_module, "UPLOADS_DIR", str(tmp_path / "uploads"))
    monkeypatch.setattr(app_module, "HISTORY_FILE", str(tmp_path / "history.json"))
    app_module.app.config["TESTING"] = True
    client = app_module.app.test_client()
    yield client, {"Authorization": f"Bearer {_token()}"}, tmp_path
    app_module._set_source(app_module._PROJECT_SOURCE)


COPIED_BLOCK = "* Open the shop home page\n* Search for the product <item>\n* Add the first result to the cart\n"


def _upload(client, headers, files):
    """files: list of (relative path, text)."""
    data = {"files": [(io.BytesIO(t.encode()), os.path.basename(p)) for p, t in files],
            "paths": [p for p, _ in files]}
    return client.post("/api/upload-spec", headers=headers, data=data, content_type="multipart/form-data")


def _results(client, headers):
    return client.get("/api/results", headers=headers).get_json()


def _cross_file(results):
    return [s for t in results["tests"] for s in t["smellDetails"] if s["type"] == "Duplicate Step (Cross-File)"]


def test_folder_upload_is_analysed_as_its_own_set(api):
    client, headers, tmp = api
    project_specs = sorted(os.listdir(app_module._PROJECT_SOURCE["specs_dir"]))
    r = _upload(client, headers, [
        ("my-specs/specs/a.spec", "# A\n## One\n" + COPIED_BLOCK),
        ("my-specs/specs/b.spec", "# B\n## Two\n" + COPIED_BLOCK),
        ("my-specs/notes.txt", "not a spec"),
    ])
    body = r.get_json()
    assert r.status_code == 200, body
    assert body["spec_count"] == 2 and body["files_skipped"] == ["my-specs/notes.txt"]
    # the project's own specs folder is untouched
    assert sorted(os.listdir(app_module._PROJECT_SOURCE["specs_dir"])) == project_specs
    res = _results(client, headers)
    assert sorted(t["name"] for t in res["tests"]) == ["a.spec", "b.spec"]
    # the copied block is found -- between the two uploaded files only
    assert _cross_file(res)
    info = client.get("/api/project", headers=headers).get_json()
    assert info["kind"] == "Uploaded files" and info["source"]["spec_count"] == 2


def test_single_uploaded_file_gets_no_cross_file_smells(api):
    client, headers, _ = api
    # The project itself contains these steps; a single upload must not be compared with it.
    with open(os.path.join(app_module._PROJECT_SOURCE["specs_dir"], "PlaceOrder.spec"), encoding="utf-8") as f:
        project_spec = f.read()
    r = _upload(client, headers, [("PlaceOrder.spec", project_spec)])
    assert r.status_code == 200, r.get_json()
    res = _results(client, headers)
    assert [t["name"] for t in res["tests"]] == ["PlaceOrder.spec"]
    assert _cross_file(res) == []
    # switching back shows the project again, unchanged
    assert client.post("/api/source", headers=headers, json={"kind": "project"}).status_code == 200
    assert len(_results(client, headers)["tests"]) > 1


def test_upload_rejects_traversal_and_non_spec_sets(api):
    client, headers, _ = api
    assert _upload(client, headers, [("../evil.spec", "# x\n## y\n* z step\n")]).status_code == 400
    assert _upload(client, headers, [("readme.md", "hello")]).status_code == 400


def test_every_analysis_is_recorded_in_history(api):
    client, headers, tmp = api
    _upload(client, headers, [("a.spec", "# A\n## One\n" + COPIED_BLOCK)])
    assert client.post("/api/run-tests", headers=headers).status_code == 200
    sessions = client.get("/api/history", headers=headers).get_json()["sessions"]
    kinds = [s["kind"] for s in sessions]
    assert kinds[:2] == ["Smell analysis", "Upload"]
    assert sessions[0]["source"].startswith("Upload:") and sessions[0]["total_specs"] == 1
    assert sessions[0]["total_steps"] == 3


def test_trend_compares_sessions_of_the_same_kind(tmp_path):
    mgr = HistoryManager(str(tmp_path / "h.json"))
    for kind, smells, ts in [("Smell analysis", 40, "2026-01-01T10:00"), ("Mapping", 5, "2026-01-01T11:00"),
                             ("Smell analysis", 30, "2026-01-01T12:00")]:
        r = SessionRecord(project_path="P", total_smells=smells, kind=kind)
        r.timestamp = ts
        mgr.record_session(r)
    t = mgr.trend("P")
    assert (t["kind"], t["previous_smells"], t["latest_smells"]) == ("Smell analysis", 40, 30)


def test_go_to_definition_python_and_concept(api):
    client, headers, _ = api
    r = client.get("/api/step-definition", headers=headers,
                   query_string={"text": "Sign up as <name> with email <email> and <password>"})
    d = r.get_json()["definitions"]
    assert [(x["language"], x["path"], x["function"]) for x in d] == [("Python", "step_impl/signUp.py", "signUp")] \
        or d[0]["path"].endswith("signUp.py")
    r = client.get("/api/step-definition", headers=headers, query_string={"text": "Log out"})
    d = r.get_json()["definitions"][0]
    assert d["kind"] == "concept" and d["path"].endswith("Authentication.cpt")
    # each step of the concept resolves to its code
    assert any(t["path"].endswith(".py") for s in d["steps"] for t in s["definitions"])


def test_go_to_definition_by_spec_line(api):
    client, headers, _ = api
    r = client.get("/api/step-definition", headers=headers,
                   query_string={"spec": "CustomerLogout.spec", "line": 13})
    body = r.get_json()
    assert body["step"].startswith("Sign up as") and body["definitions"][0]["path"].endswith(".py")
    assert client.get("/api/step-definition", headers=headers,
                      query_string={"spec": "CustomerLogout.spec", "line": 1}).status_code == 400


def test_go_to_definition_java(api):
    client, headers, _ = api
    r = _upload(client, headers, [
        ("shop/specs/signup.spec", "# Signup\n## New customer\n* Sign up as <name> with email <email> and <password>\n"),
        ("shop/src/test/java/CustomerSignup.java", JAVA),
    ])
    assert r.status_code == 200, r.get_json()
    d = client.get("/api/step-definition", headers=headers,
                   query_string={"spec": "signup.spec", "line": 3}).get_json()["definitions"]
    assert [(x["language"], x["path"], x["line"]) for x in d] == [
        ("Java", "src/test/java/CustomerSignup.java", 4)]
    src = client.get("/api/project-file/content", headers=headers,
                     query_string={"path": "src/test/java/CustomerSignup.java", "line": 4})
    assert src.status_code == 200 and "registerCustomerWith" in src.get_json()["content"]


# --- adding files to / removing files from an existing upload -------------------

def _add(client, headers, batch_id, files):
    data = {"files": [(io.BytesIO(t.encode()), os.path.basename(p)) for p, t in files],
            "paths": [p for p, _ in files]}
    return client.post(f"/api/uploads/{batch_id}/files", headers=headers, data=data,
                       content_type="multipart/form-data")


def test_files_can_be_added_to_an_existing_upload(api):
    client, headers, _ = api
    project_specs = sorted(os.listdir(app_module._PROJECT_SOURCE["specs_dir"]))
    r = _upload(client, headers, [("a.spec", "# A\n## One\n" + COPIED_BLOCK)])
    batch = r.get_json()["upload_id"]
    assert _cross_file(_results(client, headers)) == []          # alone: nothing to compare with
    r = _add(client, headers, batch, [("b.spec", "# B\n## Two\n" + COPIED_BLOCK)])
    body = r.get_json()
    assert r.status_code == 200, body
    assert body["added"] == ["b.spec"] and body["replaced"] == [] and body["spec_count"] == 2
    res = _results(client, headers)
    assert sorted(t["name"] for t in res["tests"]) == ["a.spec", "b.spec"]
    assert _cross_file(res)                                      # the new file is compared with the old one
    # a file with the same name replaces the old version; the set stays at two specs
    r = _add(client, headers, batch, [("a.spec", "# A\n## One\n* Open the account settings page\n")])
    body = r.get_json()
    assert body["replaced"] == ["a.spec"] and body["added"] == [] and body["spec_count"] == 2
    assert _cross_file(_results(client, headers)) == []
    # the project itself is never touched, and the upload list shows the new count
    assert sorted(os.listdir(app_module._PROJECT_SOURCE["specs_dir"])) == project_specs
    ups = client.get("/api/source", headers=headers).get_json()["uploads"]
    assert [u["spec_count"] for u in ups if u["id"] == batch] == [2]


def test_added_step_code_is_placed_where_mapping_finds_it(api):
    client, headers, _ = api
    r = _upload(client, headers, [("shop/specs/signup.spec",
                                   "# Signup\n## New customer\n* Sign up as <name> with email <email> and <password>\n")])
    batch = r.get_json()["upload_id"]
    r = _add(client, headers, batch, [("CustomerSignup.java", JAVA)])
    assert r.status_code == 200, r.get_json()
    assert r.get_json()["added"] == ["shop/src/test/java/CustomerSignup.java"]
    d = client.get("/api/step-definition", headers=headers,
                   query_string={"spec": "signup.spec", "line": 3}).get_json()["definitions"]
    assert d and d[0]["path"] == "src/test/java/CustomerSignup.java"


def test_a_file_can_be_removed_from_an_upload(api):
    client, headers, _ = api
    r = _upload(client, headers, [("a.spec", "# A\n## One\n" + COPIED_BLOCK),
                                  ("b.spec", "# B\n## Two\n" + COPIED_BLOCK)])
    batch = r.get_json()["upload_id"]
    assert _cross_file(_results(client, headers))
    r = client.delete(f"/api/uploads/{batch}/files", headers=headers, json={"name": "b.spec"})
    assert r.status_code == 200, r.get_json()
    res = _results(client, headers)
    assert [t["name"] for t in res["tests"]] == ["a.spec"] and _cross_file(res) == []
    # the last spec cannot be removed (delete the upload instead); paths outside the upload are refused
    assert client.delete(f"/api/uploads/{batch}/files", headers=headers, json={"name": "a.spec"}).status_code == 400
    assert client.delete(f"/api/uploads/{batch}/files", headers=headers,
                         json={"name": "../../../app.py"}).status_code == 404


def test_add_rejects_unknown_uploads_and_bad_files(api):
    client, headers, _ = api
    assert _add(client, headers, "20990101-000000-abcdef", [("x.spec", "# X\n")]).status_code == 404
    batch = _upload(client, headers, [("a.spec", "# A\n## One\n* Do it\n")]).get_json()["upload_id"]
    assert _add(client, headers, batch, [("../evil.spec", "# x\n")]).status_code == 400
    assert _add(client, headers, batch, [("notes.txt", "hello")]).status_code == 400


def test_source_says_exactly_what_analyze_all_covers(api):
    client, headers, _ = api
    src = client.get("/api/source", headers=headers).get_json()
    assert src["active"]["kind"] == "project" and src["active"]["builtin"] is True
    assert src["active"]["spec_count"] == src["project_spec_count"] > 0
    _upload(client, headers, [("my/specs/a.spec", "# A\n## One\n* Do it\n"),
                              ("my/specs/b.spec", "# B\n## Two\n* Do that\n")])
    active = client.get("/api/source", headers=headers).get_json()["active"]
    assert active["kind"] == "upload" and active["spec_count"] == 2
    body = client.post("/api/run-tests", headers=headers).get_json()
    assert "all 2 spec file(s) of Upload: my" in body["message"]


def test_folder_with_more_than_500_files_can_be_uploaded(api):
    """Each file is two form parts; Flask's default limit is 1000 parts."""
    client, headers, tmp = api
    files = [("big/specs/a.spec", "# A\n\n## One\n\n* Open the shop home page\n")]
    files += [(f"big/step_impl/s{i}.py", "x = 1\n") for i in range(600)]
    r = _upload(client, headers, files)
    assert r.status_code == 200, r.get_json()
    assert r.get_json()["files_saved"] == 601


def test_one_file_that_cannot_be_saved_does_not_fail_the_upload(api, monkeypatch):
    client, headers, tmp = api
    real = app_module._save_upload
    monkeypatch.setattr(app_module, "_save_upload",
                        lambda up, dest: False if dest.endswith("deep.spec") else real(up, dest))
    spec = "# A\n\n## One\n\n* Open the shop home page\n"
    r = _upload(client, headers, [("p/specs/a.spec", spec), ("p/specs/deep.spec", spec)])
    body = r.get_json()
    assert r.status_code == 200 and body["spec_count"] == 1
    assert "could not be saved" in body["message"] and "deep.spec" in body["message"]
    r = _upload(client, headers, [("p/specs/deep.spec", spec)])
    assert r.status_code == 400 and "could not be saved" in r.get_json()["message"]


def test_save_upload_reports_a_refused_path(tmp_path):
    class Refused:
        def save(self, dest):
            raise FileNotFoundError(dest)
    assert app_module._save_upload(Refused(), str(tmp_path / "x" / "a.spec")) is False


def test_too_large_message_states_the_real_limit(api, monkeypatch):
    client, headers, tmp = api
    monkeypatch.setitem(app_module.app.config, "MAX_CONTENT_LENGTH", 100)
    r = _upload(client, headers, [("a.spec", "# A\n" * 100)])
    assert r.status_code == 413 and "50 MB" in r.get_json()["message"]
