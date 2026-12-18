"""Precision fixes (2026-11): each rule change has two tests -- the false alarm
it removes is gone, and the genuine smell it targets is still reported."""

import os

import pytest

import smell_analysis as sa


def _types(*step_lines, title="Scenario"):
    text = "# Test Spec\n## " + title + "\n" + "\n".join(step_lines) + "\n"
    return [r["smell"] for r in sa.analyze_text("t.spec", text)]


def _write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def _dups(tmp_path, files):
    specs = os.path.join(str(tmp_path), "specs")
    for name, body in files.items():
        _write(os.path.join(specs, name), body)
    return sa.detect_duplicate_across_files(sa.collect_step_occurrences(specs))


# ---- 1. Conditional Steps ----
@pytest.mark.parametrize("step", [
    '* Check if the user "Jann18" is logged in',
    '* test if "1" divide by "1" works',
    '* If "This is a book" contains "book"',
    '* Verify whether if the cart is empty',
])
def test_check_if_is_not_a_conditional(step):
    assert "Conditional Steps" not in _types(step)


@pytest.mark.parametrize("step", [
    '* If the user forgot the password, send a reset email',
    '* Retry the payment unless the card is blocked',
    '* If the page contains an error then reload it',
])
def test_real_conditionals_still_flagged(step):
    assert "Conditional Steps" in _types(step)


# ---- 2. Hard-Coded Named Entity ----
@pytest.mark.parametrize("step", [
    "Transaction status is Complete",
    "Notify billing@example.com when payment fails",
    "Extra  spaces  in  this  step",
    'Write "flow" into TextBox with name "username"',
    'Console should contain "abc"',
])
def test_ordinary_words_are_not_named_entities(step):
    if sa.nlp is None:
        pytest.skip("spaCy model not available")
    assert sa.find_hardcoded_named_entities(step) == []


@pytest.mark.parametrize("step", ["Log in as Barack Obama", "Ship the order to London"])
def test_real_named_entities_still_found(step):
    if sa.nlp is None:
        pytest.skip("spaCy model not available")
    assert sa.find_hardcoded_named_entities(step)


# ---- 3. Steps with External Data Sources ----
@pytest.mark.parametrize("step", ["* Use values from table", "* Sample products to test table",
                                  "* Leave feedback on the order"])
def test_gauge_table_is_not_an_external_data_source(step):
    assert "Steps with External Data Sources" not in _types(step)


def test_database_is_still_an_external_data_source():
    assert "Steps with External Data Sources" in _types("* Fetch the order record from the database")


# ---- 4. External Resource Dependency ----
@pytest.mark.parametrize("text", ["process 1000 documents/minute", "isolates 3/7 validator nodes",
                                  "pick the and/or option"])
def test_slash_in_prose_is_not_a_path(text):
    assert sa.has_external_resource(text) == (False, "")


@pytest.mark.parametrize("text, ref", [
    ("export to /tmp/export/sign_ops.csv now", "/tmp/export/sign_ops.csv"),
    ("upload /orders.csv", "/orders.csv"),
    ("open https://shop.example.com/cart", "https://shop.example.com/cart"),
    (r"open C:\data\file.txt", r"C:\data\file.txt"),
    ("compile test/java/impls", "test/java/impls"),
    ("read specs/example.spec", "specs/example.spec"),
])
def test_real_paths_and_urls_still_found(text, ref):
    assert sa.has_external_resource(text) == (True, ref)


# ---- 5. Hard-Coded Data (Numeric): HTTP status codes ----
@pytest.mark.parametrize("step", ["Assert the response status code is 200",
                                  "Expect HTTP 503 from the gateway"])
def test_http_status_code_is_not_a_magic_number(step):
    assert sa.find_numeric_literals(step) == []


@pytest.mark.parametrize("step, num", [("Verify cart total equals 299.99", "299.99"),
                                       ("Add 200 items to the cart", "200")])
def test_other_numbers_still_flagged(step, num):
    assert num in sa.find_numeric_literals(step)


# ---- 6. Hard-Coded Data (Table) in parameter tables ----
PARAM_TABLE = ("* Write \"<text>\" in this file \"<filename>\"\n"
               "   | text | filename  | password |\n"
               "   |------|-----------|----------|\n"
               "   | hi   | extra.txt | s3cret   |\n")


def test_parameter_table_values_are_not_hard_coded_data():
    rows = sa.analyze_text("t.spec", "# T\n## S\n" + PARAM_TABLE)
    values = {r["matched_text"] for r in rows if r["smell"] == "Hard-Coded Data (Table)"}
    assert "extra.txt" not in values


def test_table_cells_are_gauge_data_not_hard_coded_data():
    """Supervisor review (2026-11-17): a data table is Gauge's own syntax for
    passing test data -- it is the fix the hard-coded-data rules recommend --
    so no cell value is reported, not even one in a password column."""
    rows = sa.analyze_text("t.spec", "# T\n## S\n" + PARAM_TABLE)
    hard_coded = [r for r in rows if r["smell"].startswith(("Hard-Coded", "Magic Value"))
                  or r["smell"] == "External Resource Dependency"]
    assert hard_coded == []


# ---- 7. Steps with SQL Queries ----
@pytest.mark.parametrize("step", ["* Select the appropriate option from various choices",
                                  "* Select country from the dropdown",
                                  "* Update the profile and set a new nickname"])
def test_english_select_is_not_sql(step):
    assert "Steps with SQL Queries" not in _types(step)


@pytest.mark.parametrize("step", ["* Run SELECT name FROM users WHERE id = 5",
                                  "* Execute select id, email from customers",
                                  "* Run UPDATE users SET active = 0",
                                  "* Run DELETE FROM orders"])
def test_real_sql_still_flagged(step):
    assert "Steps with SQL Queries" in _types(step)


# ---- 8. Unmaintainable Steps ----
def test_file_url_is_not_an_xpath():
    assert "Unmaintainable Steps" not in _types('* Open "file:///Users/me/report/index.html"')


def test_xpath_still_flagged():
    assert "Unmaintainable Steps" in _types("* Click the element at //div[2]/span")


# ---- 9. Steps with Mixed Languages ----
@pytest.mark.parametrize("step", ["* Run the compare utility — if mismatch, retry",
                                  "* Verify the “total” label"])
def test_punctuation_is_not_another_language(step):
    assert "Steps with Mixed Languages" not in _types(step)


def test_foreign_letters_still_flagged():
    assert "Steps with Mixed Languages" in _types("* Vérifier le paiement du client")


# ---- Redesign: Insufficient Waits ----
@pytest.mark.parametrize("step", ["* Submit the order", "* Click submit",
                                  "* Navigate to the cart page"])
def test_plain_actions_are_not_insufficient_waits(step):
    assert "Insufficient Waits" not in _types(step)


@pytest.mark.parametrize("step", ["* Wait for the page to load for 999 seconds",
                                  "* Sleep 2000 ms before checking",
                                  "* Wait a few seconds for the banner",
                                  "* Check the inbox after 30 seconds"])
def test_fixed_and_vague_delays_flagged(step):
    assert "Insufficient Waits" in _types(step)


# ---- Redesign: Steps with Missing Assertions ----
def test_action_followed_by_a_check_is_verified():
    assert "Steps with Missing Assertions" not in _types(
        "* Submit the order", "* Verify the confirmation message is shown")


def test_trailing_action_without_a_check_is_flagged():
    smells = _types("* Verify the cart has 2 items", "* Submit the order")
    assert smells.count("Steps with Missing Assertions") == 1


def test_step_stating_its_result_is_verified():
    assert "Steps with Missing Assertions" not in _types(
        "* Open the calculator", "* Add <a> and <b> to get <result>")


def test_single_step_scenario_is_not_flagged():
    assert "Steps with Missing Assertions" not in _types('* Open "<url>" this in browser')


def test_context_and_teardown_steps_are_not_flagged():
    text = ("# Spec\n* Navigate to the home page\n\n## S1\n* Verify the title is shown\n"
            "## S2\n* Verify the logo is shown\n\n___\n* Click logout\n")
    smells = [r["smell"] for r in sa.analyze_text("t.spec", text)]
    assert "Steps with Missing Assertions" not in smells


def test_scenario_rule_owns_scenarios_with_no_check_at_all():
    smells = _types("* Open the shop", "* Add a book", "* Click checkout", "* Submit the order")
    assert "Missing Assertion (Scenario)" in smells
    assert "Steps with Missing Assertions" not in smells


# ---- Redesign: Duplicate Step (Cross-File) ----
def test_reusing_the_same_step_is_not_a_duplicate(tmp_path):
    rows = _dups(tmp_path, {"a.spec": '# A\n## S\n* Log in as "alice"\n',
                            "b.spec": '# B\n## S\n* Log in as "bob"\n'})
    assert rows == []


def test_near_copy_wording_is_a_duplicate(tmp_path):
    rows = _dups(tmp_path, {"a.spec": "# A\n## S\n* Submit order\n",
                            "b.spec": "# B\n## S\n* Submit the order\n"})
    assert sorted(r["file"] for r in rows) == ["a.spec", "b.spec"]
    assert all(r["matched_text"].startswith("Near-copy of") for r in rows)


def test_opposite_outcomes_are_not_near_copies(tmp_path):
    rows = _dups(tmp_path, {"a.spec": "# A\n## S\n* Run the spec and ensure success\n* Log in\n",
                            "b.spec": "# B\n## S\n* Run the spec and ensure failure\n* Log out\n"})
    assert rows == []


def test_repeated_block_of_steps_is_reported_once(tmp_path):
    block = "* Open the shop\n* Add a book to the cart\n* Proceed to checkout\n"
    rows = _dups(tmp_path, {"a.spec": "# A\n## S\n" + block + "* Pay by card\n",
                            "b.spec": "# B\n## S\n* Log in\n" + block})
    assert len(rows) == 2                       # one per file, not one per step
    assert {r["file"]: r["line"] for r in rows} == {"a.spec": 3, "b.spec": 4}
    assert all("(3 steps)" in r["matched_text"] for r in rows)


# ---- Recall gaps ----
@pytest.mark.parametrize("step", ["* Continue", "* Proceed", "* Use rows"])
def test_bare_vague_verbs_are_non_descriptive(step):
    assert "Non-descriptive Step Names" in _types(step)


def test_descriptive_short_step_is_fine():
    assert "Non-descriptive Step Names" not in _types("* Proceed to checkout")


def test_star_run_is_invalid_syntax_but_bold_text_is_not():
    rows = sa.analyze_text("t.spec", "# T\n## S\n***** not a step\n**Note** this is prose\n* ok step\n")
    lines = {r["line"] for r in rows if r["smell"] == "Invalid Gauge Syntax"}
    assert 3 in lines and 4 not in lines
