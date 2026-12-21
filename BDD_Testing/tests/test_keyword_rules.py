"""Rules that used to fire on a keyword, or could never fire on a Gauge project.

Every wording here comes from the real projects (gauge-tests, taiko) unless it
is the counter-example that shows the rule still works."""
import pytest

import smell_analysis as sa


def _rows(text, smell):
    return [r for r in sa.analyze_text("t.spec", text) if r["smell"] == smell]


def _has(step, smell):
    return bool(_rows(f"# T\n## S\n* {step}\n", smell))


# ---- Repetitive Steps: repetition, not the word "repeat" ----
@pytest.mark.parametrize("step", [
    'Repeat last run and ensure "SUCCESS"',
    'Console should contain "Duplicate step implementation"',
    "Verify both pages show the same total",
])
def test_the_word_repeat_is_not_repetition(step):
    assert not _has(step, "Repetitive Steps")


def test_three_steps_that_differ_only_in_values_are_repetitive():
    rows = _rows('# T\n## S\n* Open the shop\n* Add "pen"\n* Add "ink"\n* Add "pad"\n* Pay\n', "Repetitive Steps")
    assert [r["line"] for r in rows] == [4]
    assert "3 steps in a row" in rows[0]["matched_text"]


@pytest.mark.parametrize("steps", [
    '* Add "pen"\n* Add "ink"\n* Pay\n* Add "pad"\n',           # not in a row
    '* Add "pen"\n* Add "pen"\n* Add "pen"\n',                   # copies: Duplicate Step reports them
    '* Add "a"\n\n   |q|\n   |-|\n   |1|\n* Add "b"\n\n   |q|\n   |-|\n   |2|\n* Add "c"\n\n   |q|\n   |-|\n   |3|\n',
])
def test_not_repetitive(steps):
    assert not _rows("# T\n## S\n" + steps, "Repetitive Steps")


# ---- Redundant Preconditions: set-up repeated in every scenario ----
SETUP = '* Initialize a project named "a"\n* Configure project to return "x.png"\n'


def test_shared_setup_is_reported_once():
    rows = _rows(f"# T\n## A\n{SETUP}* Run one\n## B\n{SETUP}* Run two\n", "Redundant Preconditions")
    assert len(rows) == 1 and "first 2 steps" in rows[0]["matched_text"]


@pytest.mark.parametrize("text", [
    f"# T\n## A\n{SETUP}* Run one\n",                                          # one scenario
    f"# T\n{SETUP}## A\n* Run one\n## B\n* Run two\n",                         # already context steps
    "# T\n## A\n* Log in\n* Run one\n## B\n* Log in\n* Run two\n",             # one shared step
    "# T\n## A\n* Log in\n* Verify the menu is shown\n* Pay\n## B\n* Log in\n* Verify the menu is shown\n* Go\n",
    "# T\n## A\n* Log in\n* Add rows\n\n   |a|\n   |-|\n   |1|\n* X\n## B\n* Log in\n* Add rows\n\n   |a|\n   |-|\n   |2|\n* Y\n",
])
def test_not_redundant_preconditions(text):
    assert not _rows(text, "Redundant Preconditions")


def test_two_given_steps_are_still_reported():
    assert _has("Given a user\n* Given a cart", "Redundant Preconditions")


# ---- Table cells are data ----
@pytest.mark.parametrize("cell", ["some step1", "Step that throws an exception and continues",
                                  "Some temporary datastore value"])
def test_table_cell_wording_is_not_judged(cell):
    text = f"# T\n## S\n* Create a scenario\n\n   |step text|\n   |---------|\n   |{cell}|\n"
    assert not _rows(text, "Ambiguous Step (Table Row)")
    assert not _rows(text, "Multiple Actions per Step")


def test_a_cell_that_is_only_a_vague_word_is_reported():
    text = "# T\n## S\n* Create orders\n\n   |item|quantity|\n   |----|--------|\n   |pen |maybe   |\n"
    assert len(_rows(text, "Ambiguous Step (Table Row)")) == 1


# ---- Unclear Assertions: the expected value is given ----
@pytest.mark.parametrize("step", [
    'Assert page navigated to "/windows"',
    'Assert location longitude as "78.040009" and latitude as "27.1752868"',
    'Repeat last run and ensure "SUCCESS"',
])
def test_assertion_with_its_expected_value_is_clear(step):
    assert not _has(step, "Unclear Assertions")


@pytest.mark.parametrize("step", ['Check the value of Check Box "Vehicle"', "Assert tap on screen",
                                  "Verify the transfer to <account>", "Verify login as <user>"])
def test_assertion_without_expected_value_is_still_unclear(step):
    assert _has(step, "Unclear Assertions")


# ---- External Data Sources: reading a source, not naming a format ----
@pytest.mark.parametrize("step", [
    "Add xml report plugin in manifest.json", "verify statistics in xml with",
    'Create a csv file "abc" with "header"', 'Respond to "http://localhost/x" with json "{}"',
])
def test_a_data_format_is_not_a_data_source(step):
    assert not _has(step, "Steps with External Data Sources")


@pytest.mark.parametrize("step", ["Load the customers from the shared CSV file",
                                  "Fetch the order from the database", "Read the prices from the rates API"])
def test_reading_a_source_is_reported(step):
    assert _has(step, "Steps with External Data Sources")


# ---- Non-descriptive Step Names ----
def test_reload_the_page_is_clear_but_hover_on_element_is_not():
    assert not _has("Reload the page", "Non-descriptive Step Names")
    assert _has("Hover on element", "Non-descriptive Step Names")


# ---- Multiple Actions per Step ----
@pytest.mark.parametrize("step", ['Alert "Hello" and await accept', 'Intercept "http://localhost/x" and continue',
                                  "Open the cart and verify the total is 5"])
def test_second_instruction_is_found(step):
    assert _has(step, "Multiple Actions per Step")


@pytest.mark.parametrize("step", [
    'Repeat last run and ensure "SUCCESS"', "Execute the spec and ensure success",
    "Execute current project with failed and repeat flags", 'Drag "a" and drop to "b"',
    'Create a scenario "n" with steps to read and write to datastore',
])
def test_one_instruction_is_not_split(step):
    assert not _has(step, "Multiple Actions per Step")


# ---- Assertion Roulette: six or more checks ----
@pytest.mark.parametrize("checks, reported", [(5, False), (6, True)])
def test_assertion_roulette_starts_at_six_checks(checks, reported):
    lines = ["# T", "## S", "* Open the shop"] + [f'* Verify "item{n}" is shown' for n in range(checks)]
    rows = sa.detect_scenario_structure_smells("t.spec", sa.detect_scenarios(lines))
    assert any(r["smell"] == "Assertion Roulette" for r in rows) is reported


# ---- Unclear Assertions: "see" and "is created" without naming anything ----
@pytest.mark.parametrize("step", ["See items available for purchase.",
                                  "Verify language specific files are created"])
def test_check_that_names_nothing_specific_is_unclear(step):
    assert _has(step, "Unclear Assertions")


@pytest.mark.parametrize("step", ['Verify file "a.txt" is created', "Verify the file <name> is created",
                                  "Verify 3 files are created"])
def test_named_file_is_created_is_clear(step):
    assert not _has(step, "Unclear Assertions")
