"""Sprint 1 tests — gauge_parser.py (spec + @step implementation parsing)."""

import os

import gauge_parser as gp


# ---------------- @step implementation parsing ----------------
def test_parse_single_step_impl():
    src = '''
from getgauge.python import step

@step("Login as name <name> and <password>")
def login(name, password):
    pass
'''
    impls = gp.parse_step_impl_text(src, file="login.py")
    assert len(impls) == 1
    impl = impls[0]
    assert impl.step_text == "Login as name <name> and <password>"
    assert impl.function == "login"
    assert impl.params == ["name", "password"]
    assert impl.param_names == ["name", "password"]  # from the pattern
    assert impl.file == "login.py"
    assert impl.line_no > 0


def test_parse_step_impl_aliases_and_qualified_decorator():
    src = '''
import getgauge.python as g

@g.step(["First alias <x>", "Second alias <x>"])
def aliased(x):
    pass

def not_a_step(y):
    pass
'''
    impls = gp.parse_step_impl_text(src)
    texts = sorted(i.step_text for i in impls)
    assert texts == ["First alias <x>", "Second alias <x>"]
    # A plain (undecorated) function must not be picked up.
    assert all(i.function == "aliased" for i in impls)


def test_parse_step_impl_ignores_bad_syntax():
    assert gp.parse_step_impl_text("def broken(:\n") == []


# ---------------- concept (.cpt) parsing ----------------
def test_parse_concepts():
    src = (
        "# Log in with customer name <name> and <password>\n"
        "* Login as name <name> and <password>\n"
        "* See items available for purchase.\n"
        "\n"
        "# Log out\n"
        "* Log out the customer\n"
    )
    concepts = gp.parse_concept_text(src, file="Auth.cpt")
    names = [c.name for c in concepts]
    assert "Log in with customer name <name> and <password>" in names
    assert "Log out" in names
    login = next(c for c in concepts if c.name.startswith("Log in"))
    assert login.params == ["name", "password"]
    assert "Login as name <name> and <password>" in login.sub_steps
    assert login.file == "Auth.cpt"


def test_concepts_as_impls():
    concepts = gp.parse_concept_text("# Go to store\n* open browser\n")
    impls = gp.concepts_as_impls(concepts)
    assert len(impls) == 1
    assert impls[0].step_text == "Go to store"
    assert impls[0].function == "(concept)"
    assert impls[0].kind == "concept"


def test_load_project_collects_concepts(project_root):
    proj = gp.load_project(project_root)
    assert len(proj.concepts) >= 1          # activeadmin .cpt files in specs/concepts/
    names = " ".join(c.name for c in proj.concepts)
    assert "Log in with customer name" in names or "Sign up" in names
    assert all(concept.source_path.startswith("specs/") for concept in proj.concepts)
    assert all(impl.source_path.startswith("step_impl/") for impl in proj.impls)


# ---------------- Spec parsing ----------------
SAMPLE_SPEC = """# Order Feature
================

* Go to active admin store

## Buy a book
tags: customer, smoke

* Log in with customer name "Scrooge" and "password"
* Place order for <item>

   | item        |
   |-------------|
   | Ruby Basics |

## Checkout
* Given the user has items in cart
* Submit order
"""


def test_spec_heading_and_context_steps():
    spec = gp.parse_spec_text("order.spec", SAMPLE_SPEC)
    assert spec.heading == "Order Feature"
    assert len(spec.context_steps) == 1
    assert spec.context_steps[0].text == "Go to active admin store"


def test_spec_scenarios_and_tags():
    spec = gp.parse_spec_text("order.spec", SAMPLE_SPEC)
    assert [s.title for s in spec.scenarios] == ["Buy a book", "Checkout"]
    assert spec.scenarios[0].tags == ["customer", "smoke"]


def test_spec_step_params_and_table():
    spec = gp.parse_spec_text("order.spec", SAMPLE_SPEC)
    buy = spec.scenarios[0]
    place = next(s for s in buy.steps if s.text.startswith("Place order"))
    assert place.params == ["item"]
    assert place.table is not None
    assert place.table["header"] == ["item"]
    assert place.table["rows"] == [["Ruby Basics"]]


def test_spec_bdd_keyword_detection():
    spec = gp.parse_spec_text("order.spec", SAMPLE_SPEC)
    checkout = spec.scenarios[1]
    given = checkout.steps[0]
    assert given.keyword == "given"
    assert given.text_without_keyword == "the user has items in cart"


def test_spec_setext_and_atx_mixed():
    # ideal.spec-style: ATX '# Title' immediately followed by a setext '===='
    # underline must count as ONE heading, not two.
    text = "# Checkout Flow\n===============\n\n## Happy Path\n* Do a thing\n"
    spec = gp.parse_spec_text("ideal.spec", text)
    assert spec.heading == "Checkout Flow"
    assert [s.title for s in spec.scenarios] == ["Happy Path"]


# ---------------- Real project integration ----------------
def test_load_real_project(project_root):
    proj = gp.load_project(project_root)
    assert len(proj.specs) >= 8
    # @step corpus restored on the activeadmin files + self-contained examples.
    step_texts = {i.step_text for i in proj.impls}
    assert "Login as name <name> and <password>" in step_texts
    assert "Sign up as <name> with email <email> and <password>" in step_texts
    assert "Add <a> and <b> to get <result>" in step_texts
    assert "The word <word> has <count> vowels" in step_texts
    # multiply is intentionally unmapped (no spec step) — still parsed as an impl.
    assert "Multiply <a> and <b> to get <result>" in step_texts
    assert len(proj.impls) >= 15


def test_real_placeorder_spec(project_root):
    spec = gp.parse_spec_file(os.path.join(project_root, "specs", "PlaceOrder.spec"))
    assert spec.heading == "Place an Order"
    titles = [s.title for s in spec.scenarios]
    assert "Buy a book" in titles
    buy = next(s for s in spec.scenarios if s.title == "Buy a book")
    assert buy.tags == ["customer"]
    assert any("Log in with customer name" in s.text for s in buy.steps)


def test_all_spec_steps_helper(project_root):
    proj = gp.load_project(project_root)
    triples = proj.all_spec_steps
    assert triples, "expected some (spec, scenario, step) triples"
    # every triple's step is a real Step with a line number
    for spec, scen, step in triples:
        assert isinstance(step, gp.Step)
        assert step.line_no >= 1
