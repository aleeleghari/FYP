# Vowel Counting

Self-contained example that maps cleanly to step_impl/vowel_counter.py.

The data table below sits directly under the spec heading. That placement is
what makes Gauge resolve the step parameters as dynamic values from the table.
A table written after a step is instead handed to that step as one table
argument, which changes the step signature and stops it matching the @step
definition, breaking both "gauge run" and go-to-definition in the editor.

   | word   | count | vowels |
   |--------|-------|--------|
   | gauge  | 3     | aeiou  |
   | mingle | 2     | aeiou  |
   | rhythm | 0     | aeiou  |

## Count vowels in a single word
tags: vowels, smoke
* The word <word> has <count> vowels

## Vowels in the English language
tags: vowels
* The vowels in English are <vowels>
