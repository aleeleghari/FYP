# Number Calculator - Subtraction

Companion to calculator.spec, mapping to subtract() in step_impl/calculator.py.

Subtraction needs its own spec file because a Gauge data table is spec-level: it
drives every scenario in the file. One (a, b, result) row cannot satisfy both
"a + b = result" and "a - b = result", so addition and subtraction each get a
spec of their own with the table placed directly under the heading.

   | a  | b | result |
   |----|---|--------|
   | 10 | 4 | 6      |

## Subtract two numbers
tags: math
* Subtract <b> from <a> to get <result>
