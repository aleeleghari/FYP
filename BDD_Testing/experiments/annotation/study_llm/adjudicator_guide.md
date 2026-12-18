# Adjudicator guide

Two independent annotators labelled BDD steps with the smell codes in
definitions.md. disagreements.csv lists every step where they differ. You are
the adjudicator: decide the correct answer for each row.

## Rules
- Read ONLY this guide, definitions.md, guide_A.md (the annotators' instructions,
  including the implementation list) and disagreements.csv. Do not open any other
  project file and do not run any program.
- The two answers are shown as "annotator 1" and "annotator 2" in random order;
  neither is more reliable. You may choose either answer or a different one.
- Apply the same principle the annotators were given: mark a smell only when a
  careful reviewer would agree it makes the step harder to read, trust or
  maintain, judging meaning rather than keywords.

## Output - write adjudication_decisions.csv
Header `id,final_codes,final_impl,reason`, one row per id in disagreements.csv:
- final_codes: codes separated by ';' or `none` (fill it for every row).
- final_impl: only where impl_disagrees is yes - the exact implementation text
  from the list, or `(no implementation)`; otherwise leave empty.
- reason: one short phrase.
