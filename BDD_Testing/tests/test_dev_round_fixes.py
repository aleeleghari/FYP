"""Rule fixes from the Experiment 2 development round (2026-11-15).

Each fix has a pair of checks: the false alarm seen in the development round is
gone, and the genuine smell is still (or now) reported. The development-round
data is never used to score the final rules - that is the held-out round.
"""

import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import smell_analysis as sa  # noqa: E402


def smells_of(step):
    rows = sa.analyze_text("t.spec", f"# Spec\n\n## Scenario\n\n* {step}\n")
    return {r["smell"] for r in rows if r.get("line") == 5}


# ---------------------------------------------------------- Unclear Assertions
@pytest.mark.parametrize("step", [
    "Execute the current project and ensure success",
    "verify statistics in html with",
    'Ensure Check Box "Vehicle" exists',
    "Check if alert was accepted",
    "Verify the order <orderId> has status <expectedStatus>",
    "Verify HTML Details <table:resources/a/b.csv>",
    'Assert text "Hello World" exists on the page.',
    "Wait for the upstream system to confirm stock for <sku>",
])
def test_clear_checks_are_not_unclear(step):
    assert not sa.has_unclear_assertion(step)[0]


@pytest.mark.parametrize("step", [
    "Validate the hotel search results for <city>",
    "Assert Exists",
    "Verify the login works",
    "Check that shipping cost is calculated correctly",
    "Test multiple values",
])
def test_vague_checks_are_unclear(step):
    assert sa.has_unclear_assertion(step)[0]


# ---------------------------------------------------- Multiple Actions per Step
@pytest.mark.parametrize("step", [
    'Execute the spec "Basic spec" and ensure success',
    'Assert width is "375" and height is "667"',
    'Add item "Book" to the cart.',
])
def test_not_multiple_actions(step):
    assert not sa.is_multiple_actions_step(step)


@pytest.mark.parametrize("step", [
    'Place order for "Ruby". The cart should now contain "1" items',
    "Search for hotels in <city>, then reserve the cheapest room",
    "Enter the name and click submit",
])
def test_multiple_actions(step):
    assert sa.is_multiple_actions_step(step)


# --------------------------------------------------------------- Hard-Coded Data
@pytest.mark.parametrize("step,lit", [
    ('Console should contain "Successfully generated html-report to =>"', "Successfully generated html-report to =>"),
    ('Write "Gopher" into Text Box "Username"', "Gopher"),
    ('Execute the spec folder "specs/subFolder/" and ensure success', "specs/subFolder/"),
    ('Attach file "file.txt" to file field "File"', "file.txt"),
    ('Console should contain "inside after scenario hook" "2" times', "2"),
    ('Create a scenario "S" in specification "Basic_spec_execution2" with the following steps', "Basic_spec_execution2"),
    ('Execute the spec "x" with row range "2-3" and ensure success', "2-3"),
])
def test_ordinary_arguments_are_not_hard_coded_data(step, lit):
    assert not sa.should_flag_literal(step, lit)


@pytest.mark.parametrize("step,lit", [
    ('Log in with customer name "ScroogeMcduck" and "password"', "ScroogeMcduck"),
    ('Log in with customer name "ScroogeMcduck" and "password"', "password"),
    ('Upload "C:/data/claims/claim_form.pdf"', "C:/data/claims/claim_form.pdf"),
    ('Add product with ID "PROD_12345" to cart', "PROD_12345"),
    ('Navigate to "google.com"', "google.com"),
    ('Open "https://shop.example.com"', "https://shop.example.com"),
    ('Enter card number "4111-1111-1111-1111" with expiry "12/25" and CVV "123"', "123"),
    ('Enter card number "4111-1111-1111-1111" with expiry "12/25" and CVV "123"', "12/25"),
])
def test_sensitive_values_are_hard_coded_data(step, lit):
    assert sa.should_flag_literal(step, lit)


# ------------------------------------------------------- Hard-Coded Named Entity
def test_quoted_person_names_are_found():
    assert ("Jann", "PERSON") in sa.find_quoted_person_names('Sign up a new customer with name "Jann"')
    assert sa.find_quoted_person_names('Check if the user "Jann18" is logged in') == [("Jann18", "PERSON")]


def test_lower_case_field_names_are_not_people():
    assert sa.find_quoted_person_names('Open Tab with name "newTab"') == []
    assert sa.find_quoted_person_names('Write "flow" into TextBox with name "username"') == []


# ------------------------------------------------------------------ Long Step Name
def test_long_step_counts_wording_not_quoted_data():
    step = ('Create a scenario "Sample scenario2" in specification "Basic spec execution" '
            'with the following steps with implementation')
    assert "Long Step Name" not in smells_of(step)
    long_prose = ("Verify that the refund which the customer requested after the order that was partially "
                  "shipped had been cancelled is credited to the card that was originally used")
    assert "Long Step Name" in smells_of(long_prose)


# ---------------------------------------- Unnecessary Negations / Incorrect Assertions
@pytest.mark.parametrize("step", [
    'Assert text "mocked dropdown page" does not exist',
    "Console should not contain following lines",
    'Create a scenario "step should not be empty" in specification "x"',
])
def test_plain_negative_checks_are_not_unnecessary_negations(step):
    assert not sa.detect_unnecessary_negations(step)


@pytest.mark.parametrize("step", ["Verify the account is not inactive", "Ensure the user is not unable to log in"])
def test_double_and_opposite_negations(step):
    assert sa.detect_unnecessary_negations(step)


@pytest.mark.parametrize("step", [
    "Verify the transfer to <a> does not fail", "Verify uploading <d> raises no error",
    "The app should not crash after login", "Verify the import completes without exceptions",
])
def test_absence_of_failure_is_incorrect_assertion_only(step):
    assert sa.detect_incorrect_assertions(step)
    assert not sa.detect_unnecessary_negations(step)


def test_negative_display_check_is_not_incorrect_assertion():
    assert not sa.detect_incorrect_assertions("Verify the banner is not displayed")


# -------------------------------------------------- Verbose / Complicated / Ext. data
def test_verbose_needs_explanatory_filler():
    no_filler = ('Navigate to checkout page and fill billing address then select payment method '
                 'and enter card number with expiry and CVV')
    assert not sa.detect_verbose_step_definitions(no_filler)
    assert sa.detect_verbose_step_definitions(
        "Set the discharge status of <patientId> to <status> with the purpose of making sure billing can close the case")


def test_complicated_needs_a_computation_word():
    assert not sa.detect_complicated_step_definitions(
        "The fulfillment process should typically complete within 2400 seconds for large orders")
    assert not sa.detect_complicated_step_definitions(
        "Verify cart total equals 299.99 and check that shipping cost is calculated correctly")
    assert sa.detect_complicated_step_definitions(
        "Calculate the compound interest for <accountId> from the annual rate and the period")


@pytest.mark.parametrize("step", [
    "Export the signing operations to /tmp/export/sign_ops.csv",
    'Submit each row using API key "AK_TEST_12345"',
    "Verify the service fee of <orderId> is <fee>",
])
def test_paths_and_generic_words_are_not_external_data_sources(step):
    assert not sa.detect_steps_with_external_data_sources(step)


def test_external_data_source_still_found():
    assert sa.detect_steps_with_external_data_sources("Load the customers from the CRM database")


# --------------------------------------------------- recall gaps closed in this round
@pytest.mark.parametrize("step", [
    'Write "Gopher" into Text Box "Username"', 'Select "x" of Combo Box near', 'Ensure Drop down "Cars" exists',
    'Attach file "file.txt" to file field "File"', "clear textArea to left of", 'Tap on "Click"',
])
def test_two_word_widgets_are_ui_dependencies(step):
    assert sa.has_ui_dependency(step)[0]


@pytest.mark.parametrize("step,expected", [
    ("Hover on element", True), ("Scroll to", True), ("Enter data", True), ("Click button", True),
    ("Open the page", True), ('Navigate to "http://localhost"', False), ("Log out", False), ("Checkout now", False),
])
def test_generic_short_steps_are_non_descriptive(step, expected):
    assert sa.detect_nondescriptive_step_names(step) is expected


@pytest.mark.parametrize("step,expected", [
    ("Given the system is ready", True), ("Given the test data is in place", True),
    ("Given a customer <name> with balance <balance>", False),
])
def test_vague_setup(step, expected):
    assert sa.detect_unclear_setup(step) is expected


@pytest.mark.parametrize("step,expected", [
    ("Sleep for <delaySeconds> seconds", True), ("Pause briefly after submitting", True),
    ("Wait ten seconds before refreshing", True), ("Wait for the order to appear", False),
])
def test_fixed_waits(step, expected):
    assert sa.detect_insufficient_waits(step) is expected


@pytest.mark.parametrize("step,expected", [
    ("Wait for a while", False), ("Verify the account <a> is locked until <date>", False),
    ("Verify the repeat prescription is issued", False), ("For each order in the list verify it", True),
    ("Retry the payment until it succeeds", True), ("Repeat the login 3 times", True),
])
def test_complex_loops(step, expected):
    assert sa.detect_steps_with_complex_loops(step) is expected


def test_ui_assertions_on_colours_and_pixels():
    assert sa.detect_ui_assertions("Verify the overdue amount is shown in red")
    assert sa.detect_ui_assertions("Verify the clinic logo is <w> pixels wide")
    assert not sa.detect_ui_assertions("Verify the Submit button is shown")


def test_side_effects_on_cards_and_shared_queues():
    assert sa.detect_side_effects("Charge <amount> to the stored card of <customerId>")
    assert sa.detect_side_effects("Purge the shared order queue")


def test_formatting_tab_and_glued_parameter():
    assert sa.detect_steps_with_formatting("Log in as <username>\twith password <password>")
    assert sa.detect_steps_with_formatting("Verify the order<orderId> has status <status>")
    assert not sa.detect_steps_with_formatting("Verify the order <orderId> has status <status>")


def test_invalid_syntax_double_marker_heading_and_open_quote():
    text = "# Spec\n\n## S\n\n* * Verify the balance is <b>\n* # Checkout\n* Verify the order is shipped\"\n* Fine step\n"
    rows = [r for r in sa.analyze_text("t.spec", text) if r["smell"] == "Invalid Gauge Syntax"]
    assert {r["line"] for r in rows} == {5, 6, 7}


def test_escaped_quotes_are_not_unbalanced():
    text = '# Spec\n\n## S\n\n* Respond with json "{\\"city\\":\\"One\\"}"\n'
    assert not [r for r in sa.analyze_text("t.spec", text) if r["smell"] == "Invalid Gauge Syntax"]


def test_numbers_inside_names_are_not_magic_numbers():
    assert sa.find_numeric_literals("Verify the patient is enrolled in the COVID-19 programme") == []
    assert sa.find_numeric_literals("Verify the heart rate stays below 120") == ["120"]


def test_untestable_frequency_words_whole_words():
    assert sa.detect_untestable_steps("Verify the courier often delivers before noon")
    assert not sa.detect_untestable_steps('Verify the message "usually" is shown')
