# QA Table Validation Fixtures
==============================

Specs used by automated tests for empty cells, type mismatches, and broken tables.

## Numeric sum with bad text value
* Sum of <a> and <b> is <c>
   | a  | b   | c   |
   |----|-----|-----|
   | we | 500 | 700 |

## Empty cells
* Sum of <a> and <b> is <c>
   | a | b | c |
   |---|---|---|
   |   |   |   |

## Wrong column count
* Sum of <a> and <b> is <c>
   | a | b | c |
   |---|---|---|
   | w | e |
