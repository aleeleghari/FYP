# Brief - seeded step-smell benchmark

You are writing a labelled test set for a tool that detects "smells" in Gauge
BDD specification steps. You have NOT seen the tool and must not look at it:
read ONLY this brief and `../annotation/study_llm/definitions.md` (the 34 smell
codes and their meanings). Do not open any other project file and do not run
any program. The benchmark must come from the definitions, not from the tool.

## What to write - `cases.json`
A JSON array. Each element:

```json
{"id": "H001", "text": "...", "kind": "positive", "planted": "S07", "expected": ["S07"]}
```

- `text`: one Gauge step, written as it would appear after the `* ` marker.
  Gauge parameters are written `<name>`, literal values in double quotes.
- `kind`: `positive` (the step was written to contain the `planted` smell),
  `near_miss` (it looks as if it might have the smell because of a surface word,
  but on a careful reading it does not; `planted` = the code it imitates), or
  `clean` (a well-written step with no smell; `planted` = null).
- `expected`: EVERY smell code a careful reviewer would say the step has - the
  planted one plus any others the wording unavoidably carries. Empty list for a
  truly clean step. Keep positives focused: avoid adding extra smells unless
  they are unavoidable, and if you add one, list it.

## How many
- For each of the 34 codes S01-S34: **4 positives** and **2 near-misses**.
- Plus **40 clean** steps.
- Total 244 cases, ids H001-H244.

## Quality rules
- Realistic steps from varied domains (banking, healthcare, travel, admin
  tools, APIs, mobile apps, e-commerce...), varied length and style.
- Positives should be clear cases of the definition, not borderline ones.
  Vary how the smell shows up: do not reuse the same trigger word four times.
- Near-misses must genuinely NOT have the smell (e.g. "Check if the order is
  shipped" is a check, not a conditional; a quoted value containing the word
  "maybe" is data, not vague wording).
- Clean steps: one action or one concrete check, parameters instead of
  literals, no UI widget names, no vague words.
- Write valid JSON (UTF-8). Mixed-language steps (S13) may contain non-ASCII
  letters; formatting-issue steps (S14) may contain irregular spaces.

