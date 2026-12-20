"""Regression tests for five bugs found by checking every finding on the real
Gauge projects by hand (December 2026), plus the mapping tie-break they exposed.
Each case is taken from getgauge/gauge-tests or getgauge/taiko. Tests come in
pairs where possible: the false alarm is gone, the genuine case is still caught."""

import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import gauge_parser as gp
import smell_analysis as sa
from mapping_engine import MappingEngine


def smells(text, name):
    return [r for r in sa.analyze_text("t.spec", text) if r["smell"] == name]


def spec(*body):
    return "\n".join(["# Spec", "", "## Scenario", *body, ""])


# ---- 1. Missing Parameter: <name> inside quotes is literal text ----
def test_quoted_angle_brackets_are_not_parameters():
    text = spec('* Create concept "Concept <param>" with following steps',
                "   |steps|", "   |-----|", "   |one  |")
    assert smells(text, "Missing Parameter") == []


def test_unquoted_parameter_missing_from_table_is_still_reported():
    text = spec("* Submit the order <batch> for approval", "   |item|", "   |----|", "   |pen |")
    assert len(smells(text, "Missing Parameter")) == 1


# ---- 2. Duplicate Step (Within Scenario): quoted arguments are compared exactly ----
@pytest.mark.parametrize("first, second", [
    ('* Alert "Hello world!" and await accept', '* Alert "Hello World!" and await accept'),
    ('* Console should contain "could not resolve <file:abc>"',
     '* Console should contain "could not resolve <table:abc>"'),
])
def test_different_quoted_arguments_are_not_duplicates(first, second):
    assert smells(spec(first, second), "Duplicate Step (Within Scenario)") == []


@pytest.mark.parametrize("first, second", [
    ('* Press "Enter"', '* Press "Enter"'),
    ('* Press the  button "Save"', '* press the button "Save"'),
    ("* Log in as <user>", "* Log in as <name>"),
])
def test_same_step_is_still_a_duplicate(first, second):
    assert len(smells(spec(first, second), "Duplicate Step (Within Scenario)")) == 1


# ---- 3. Inconsistent Columns: \| is an escaped pipe ----
def test_escaped_pipe_is_cell_text():
    text = spec("* Run with flags", "   |flag|values|", "   |----|------|", r"   |retry-only|tag1\|tag2|")
    assert smells(text, "Inconsistent Columns") == []
    assert sa.split_table_cells(r"|retry-only|tag1\|tag2|") == ["retry-only", r"tag1\|tag2"]


def test_unescaped_extra_pipe_is_still_reported():
    text = spec("* Run with flags", "   |flag|values|", "   |----|------|", "   |retry-only|tag1|tag2|")
    assert len(smells(text, "Inconsistent Columns")) == 1


# ---- 4. Java: @Step( inside a string is not an annotation ----
def test_step_text_inside_a_java_string_is_not_an_implementation():
    java = r'''class A {
  StringBuilder t(String a) { return s.append("@Step({").append(a).append("})\n"); }
  @Step("Real step <a>") public void real(String a) { }
}'''
    assert [(i.step_text, i.function) for i in gp.parse_java_step_text(java)] == [("Real step <a>", "real")]


def test_comment_markers_inside_java_strings_do_not_hide_steps():
    java = '''class A {
  String z = "a//b"; @Step("after slashes") public void c() { }
  String g = "src/**"; @Step("after glob") public void d() { }  /* end */
  // @Step("commented out") public void e() { }
}'''
    assert [i.step_text for i in gp.parse_java_step_text(java)] == ["after slashes", "after glob"]


# ---- 5. Unused code: a concept is not used by its own sub-steps ----
def test_concept_is_not_used_by_its_own_sub_steps():
    impls = [gp.StepImpl(step_text="Fetch all steps from gauge", function="fetch"),
             gp.StepImpl(step_text="Verify all the steps are present <table>", function="(concept)",
                         kind="concept")]
    engine = MappingEngine(representation="tfidf")
    item = {"file": "a.spec", "text": "Fetch all steps from gauge", "match_text": "Fetch all steps from gauge"}
    near = ["Verify all the steps are present"]
    assert engine.map_steps([item], impls, usage_texts=near).unmapped_impls == []
    unused = engine.map_steps([item], impls, usage_texts=near, usage_owners=[1]).unmapped_impls
    assert [i.kind for i in unused] == ["concept"]


def test_concept_called_by_another_concept_is_used():
    project = gp.GaugeProject(root=".")
    project.impls = [gp.StepImpl(step_text="Open the shop", function="open_shop")]
    project.concepts = [gp.Concept(name="Checkout", sub_steps=["Open the shop"]),
                        gp.Concept(name="Place order", sub_steps=["Checkout"])]
    matrix = MappingEngine(representation="tfidf").map_project(project)
    assert [i.step_text for i in matrix.unmapped_impls] == ["Place order"]


# ---- Mapping tie-break: the implementation Gauge would run wins a tie ----
@pytest.mark.parametrize("reverse", [False, True])
def test_tied_implementations_follow_gauge(reverse):
    impls = [gp.StepImpl(step_text="Initialize a project named <p> with the example spec", function="with_"),
             gp.StepImpl(step_text="Initialize a project named <p> without the example spec", function="without")]
    if reverse:
        impls.reverse()
    items = [{"file": "a.spec", "text": t, "match_text": t}
             for t in ('Initialize a project named "x" with the example spec',
                       'Initialize a project named "x" without the example spec')]
    links = MappingEngine(representation="tfidf").map_steps(items, impls).links
    assert [l.matched_function for l in links] == ["with_", "without"]
