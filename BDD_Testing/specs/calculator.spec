# Number Calculator

Self-contained arithmetic example that maps cleanly to step_impl/calculator.py.

The data table sits directly under the spec heading so Gauge resolves the step
parameters as dynamic values from its columns. A table written after a step is
instead passed to that step as one table argument, which changes the step
signature and stops it matching the @step definition.

Subtraction lives in calculator_subtract.spec: a Gauge data table is
spec-level, so it applies to every scenario in the file, and no single row can
satisfy both addition and subtraction of the same three columns.

   | a  | b  | result |
   |----|----|--------|
   | 3  | 5  | 8      |
   | 10 | 20 | 30     |

## Add two numbers
tags: math, smoke
* Add <a> and <b> to get <result>
