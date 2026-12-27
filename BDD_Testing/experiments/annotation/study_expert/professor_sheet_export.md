# Sheet: Start here

Judgement smell annotation: gauge-tests
Annotator name
Role and years of experience
Date finished
Steps done (of 75)
Scenarios done (of 116)
1 | Read the Smell list tab first. It says when to mark each of the 28 smells and when not to.
2 | Steps tab: pick a smell in Smell 1 for each step. Pick None if the step has no smell. Use Smell 2 and Smell 3 only if it has more than one.
3 | Scenarios tab: read the steps in order, then pick Yes or No for each of the three smells.
4 | Fill only the yellow cells. Open the GitHub link when you need to see the full spec file.
5 | Work alone. Do not discuss answers with the other annotator, and do not look at the tool's results before you finish.
6 | If you are unsure, pick the closest answer and write why in Comment.
7 | Last, open the Result per smell tab. For each of the 28 smells, pick Yes, No or Not sure and add a comment. The Times found column counts your answers by itself.

# Sheet: Steps

## S01
**Step:** Initialize a project named "continueOnFailure" without example spec
**Data table under the step:** 
**Smell 1:** None
**Smell 2 (if any):** 
**Smell 3 (if any):** 
**Comment:** 
**Times used:** 50
**Open on GitHub:** advanced_topics/continue_on_failure/continue_on_failure.spec line 6 (https://github.com/getgauge/gauge-tests/blob/00a5bdc40d2fbda7e8f346e6629f63239e714d1c/specs/advanced_topics/continue_on_failure/continue_on_failure.spec)

## S02
**Step:** Create a specification "continueOnFailureSpec" with the following contexts
**Data table under the step:**
| step text | implementation |
| First step | "inside first step" |
**Smell 1:** None
**Smell 2 (if any):** 
**Smell 3 (if any):** 
**Comment:** 
**Times used:** 17
**Open on GitHub:** advanced_topics/continue_on_failure/continue_on_failure.spec line 8 (https://github.com/getgauge/gauge-tests/blob/00a5bdc40d2fbda7e8f346e6629f63239e714d1c/specs/advanced_topics/continue_on_failure/continue_on_failure.spec)

## S03
**Step:** Create a scenario "continueOnFailureScenario" in specification "continueOnFailureSpec" with the following steps with implementation
**Data table under the step:**
| step text | implementation | continue on failure | error type |
| Second step | throw exception | true |  |
| Third step | "inside third step" | false |  |
| fourth step | throw exception | true |  |
**Smell 1:** None
**Smell 2 (if any):** 
**Smell 3 (if any):** 
**Comment:** 
**Times used:** 135
**Open on GitHub:** advanced_topics/continue_on_failure/continue_on_failure.spec line 19 (https://github.com/getgauge/gauge-tests/blob/00a5bdc40d2fbda7e8f346e6629f63239e714d1c/specs/advanced_topics/continue_on_failure/continue_on_failure.spec)

## S04
**Step:** Execute the current project and ensure failure
**Data table under the step:** 
**Smell 1:** None
**Smell 2 (if any):** 
**Smell 3 (if any):** 
**Comment:** 
**Times used:** 18
**Open on GitHub:** advanced_topics/continue_on_failure/continue_on_failure.spec line 27 (https://github.com/getgauge/gauge-tests/blob/00a5bdc40d2fbda7e8f346e6629f63239e714d1c/specs/advanced_topics/continue_on_failure/continue_on_failure.spec)

## S05
**Step:** Console should contain following lines in order
**Data table under the step:**
| console output |
| inside first step |
| Failed Step: Second step |
| inside third step |
| Failed Step: fourth step |
**Smell 1:** None
**Smell 2 (if any):** 
**Smell 3 (if any):** 
**Comment:** 
**Times used:** 81
**Open on GitHub:** advanced_topics/continue_on_failure/continue_on_failure.spec line 28 (https://github.com/getgauge/gauge-tests/blob/00a5bdc40d2fbda7e8f346e6629f63239e714d1c/specs/advanced_topics/continue_on_failure/continue_on_failure.spec)

## S06
**Step:** Statistics generated should have
**Data table under the step:**
| Statistics name | executed | passed | failed | skipped |
| Specifications | 1 | 0 | 1 | 0 |
| Scenarios | 1 | 0 | 1 | 0 |
**Smell 1:** None
**Smell 2 (if any):** 
**Smell 3 (if any):** 
**Comment:** 
**Times used:** 97
**Open on GitHub:** advanced_topics/continue_on_failure/continue_on_failure.spec line 37 (https://github.com/getgauge/gauge-tests/blob/00a5bdc40d2fbda7e8f346e6629f63239e714d1c/specs/advanced_topics/continue_on_failure/continue_on_failure.spec)

## S07
**Step:** Console should contain "Successfully generated html-report to =>"
**Data table under the step:** 
**Smell 1:** None
**Smell 2 (if any):** 
**Smell 3 (if any):** 
**Comment:** 
**Times used:** 105
**Open on GitHub:** advanced_topics/continue_on_failure/continue_on_failure.spec line 44 (https://github.com/getgauge/gauge-tests/blob/00a5bdc40d2fbda7e8f346e6629f63239e714d1c/specs/advanced_topics/continue_on_failure/continue_on_failure.spec)

## S08
**Step:** verify statistics in html with
**Data table under the step:**
| totalCount | passCount | failCount | skippedCount |
| 1 | 0 | 1 | 0 |
**Smell 1:** None
**Smell 2 (if any):** 
**Smell 3 (if any):** 
**Comment:** 
**Times used:** 59
**Open on GitHub:** advanced_topics/continue_on_failure/continue_on_failure.spec line 46 (https://github.com/getgauge/gauge-tests/blob/00a5bdc40d2fbda7e8f346e6629f63239e714d1c/specs/advanced_topics/continue_on_failure/continue_on_failure.spec)

## S09
**Step:** Console should not contain following lines
**Data table under the step:**
| console output |
| Failed Step: Fifth step |
| inside next step |
**Smell 1:** None
**Smell 2 (if any):** 
**Smell 3 (if any):** 
**Comment:** 
**Times used:** 27
**Open on GitHub:** advanced_topics/continue_on_failure/continue_on_failure.spec line 77 (https://github.com/getgauge/gauge-tests/blob/00a5bdc40d2fbda7e8f346e6629f63239e714d1c/specs/advanced_topics/continue_on_failure/continue_on_failure.spec)

## S10
**Step:** Create concept "concept with continue on failure steps" with following steps
**Data table under the step:**
| concept steps |
| say hello |
| Step that throws an exception |
| say hello again |
**Smell 1:** None
**Smell 2 (if any):** 
**Smell 3 (if any):** 
**Comment:** 
**Times used:** 26
**Open on GitHub:** advanced_topics/continue_on_failure/continue_on_failure_in_concepts.spec line 11 (https://github.com/getgauge/gauge-tests/blob/00a5bdc40d2fbda7e8f346e6629f63239e714d1c/specs/advanced_topics/continue_on_failure/continue_on_failure_in_concepts.spec)

## S11
**Step:** Create step implementations
**Data table under the step:**
| step text | implementation | continue on failure |
| say hello | "hello world" | false |
| Step that throws an exception | throw exception | true |
| say hello again | "hello universe" | false |
**Smell 1:** None
**Smell 2 (if any):** 
**Smell 3 (if any):** 
**Comment:** 
**Times used:** 6
**Open on GitHub:** advanced_topics/continue_on_failure/continue_on_failure_in_concepts.spec line 19 (https://github.com/getgauge/gauge-tests/blob/00a5bdc40d2fbda7e8f346e6629f63239e714d1c/specs/advanced_topics/continue_on_failure/continue_on_failure_in_concepts.spec)

## S12
**Step:** Create a scenario "continue on failure even the failure in concept" in specification "Spec with concepts" with the following steps
**Data table under the step:**
| step text |
| say hello |
| concept with continue on failure steps |
| say hello |
**Smell 1:** Multiple Actions per Step
**Smell 2 (if any):** 
**Smell 3 (if any):** 
**Comment:** 
**Times used:** 9
**Open on GitHub:** advanced_topics/continue_on_failure/continue_on_failure_in_concepts.spec line 27 (https://github.com/getgauge/gauge-tests/blob/00a5bdc40d2fbda7e8f346e6629f63239e714d1c/specs/advanced_topics/continue_on_failure/continue_on_failure_in_concepts.spec)

## S13
**Step:** Execute the spec "Spec with concepts" and ensure failure
**Data table under the step:** 
**Smell 1:** None
**Smell 2 (if any):** 
**Smell 3 (if any):** 
**Comment:** 
**Times used:** 15
**Open on GitHub:** advanced_topics/continue_on_failure/continue_on_failure_in_concepts.spec line 35 (https://github.com/getgauge/gauge-tests/blob/00a5bdc40d2fbda7e8f346e6629f63239e714d1c/specs/advanced_topics/continue_on_failure/continue_on_failure_in_concepts.spec)

## S14
**Step:** Add the following teardown steps in specification "continueOnFailureSpec"
**Data table under the step:**
| step text |
| step 2 continue on failure |
| normal step1 |
| step 3 continue on failure |
| normal step2 |
**Smell 1:** None
**Smell 2 (if any):** 
**Smell 3 (if any):** 
**Comment:** 
**Times used:** 9
**Open on GitHub:** advanced_topics/continue_on_failure/continue_on_failure_in_setup_teardown.spec line 27 (https://github.com/getgauge/gauge-tests/blob/00a5bdc40d2fbda7e8f346e6629f63239e714d1c/specs/advanced_topics/continue_on_failure/continue_on_failure_in_setup_teardown.spec)

## S15
**Step:** Configure project to take custom screenshot and return "some_screenshot.png" as screenshot file
**Data table under the step:** 
**Smell 1:** None
**Smell 2 (if any):** 
**Smell 3 (if any):** 
**Comment:** 
**Times used:** 2
**Open on GitHub:** advanced_topics/custom_screenshot/custom_screenshot.spec line 9 (https://github.com/getgauge/gauge-tests/blob/00a5bdc40d2fbda7e8f346e6629f63239e714d1c/specs/advanced_topics/custom_screenshot/custom_screenshot.spec)

## S16
**Step:** Generated html report should have "some_screenshot.png" file in spec "custom_screenshot" for
**Data table under the step:**
| step text |
| Second step |
**Smell 1:** None
**Smell 2 (if any):** 
**Smell 3 (if any):** 
**Comment:** 
**Times used:** 2
**Open on GitHub:** advanced_topics/custom_screenshot/custom_screenshot.spec line 25 (https://github.com/getgauge/gauge-tests/blob/00a5bdc40d2fbda7e8f346e6629f63239e714d1c/specs/advanced_topics/custom_screenshot/custom_screenshot.spec)

## S17
**Step:** Execute the current project and ensure success
**Data table under the step:** 
**Smell 1:** None
**Smell 2 (if any):** 
**Smell 3 (if any):** 
**Comment:** 
**Times used:** 24
**Open on GitHub:** advanced_topics/custom_screenshot/custom_screenshot.spec line 51 (https://github.com/getgauge/gauge-tests/blob/00a5bdc40d2fbda7e8f346e6629f63239e714d1c/specs/advanced_topics/custom_screenshot/custom_screenshot.spec)

## S18
**Step:** Create a specification "data table driven parallel execution" with the following datatable
**Data table under the step:**
| id | name | phone |
| 1 | vishnu | 999 |
| 2 | prateek | 007 |
| 3 | nava | 100 |
**Smell 1:** None
**Smell 2 (if any):** 
**Smell 3 (if any):** 
**Comment:** 
**Times used:** 10
**Open on GitHub:** advanced_topics/data_driven_execution/datatable_driven_parallel_execution.spec line 8 (https://github.com/getgauge/gauge-tests/blob/00a5bdc40d2fbda7e8f346e6629f63239e714d1c/specs/advanced_topics/data_driven_execution/datatable_driven_parallel_execution.spec)

## S19
**Step:** Execute the current project in parallel in "4" streams and ensure success
**Data table under the step:** 
**Smell 1:** None
**Smell 2 (if any):** 
**Smell 3 (if any):** 
**Comment:** 
**Times used:** 5
**Open on GitHub:** advanced_topics/data_driven_execution/datatable_driven_parallel_execution.spec line 24 (https://github.com/getgauge/gauge-tests/blob/00a5bdc40d2fbda7e8f346e6629f63239e714d1c/specs/advanced_topics/data_driven_execution/datatable_driven_parallel_execution.spec)

## S20
**Step:** Create "spec" level "before" hook with implementation "inside before spec"
**Data table under the step:** 
**Smell 1:** None
**Smell 2 (if any):** 
**Smell 3 (if any):** 
**Comment:** 
**Times used:** 9
**Open on GitHub:** advanced_topics/data_driven_execution/datatable_driven_parallel_execution.spec line 97 (https://github.com/getgauge/gauge-tests/blob/00a5bdc40d2fbda7e8f346e6629f63239e714d1c/specs/advanced_topics/data_driven_execution/datatable_driven_parallel_execution.spec)

## S21
**Step:** Console should contain "inside before spec" "3" times
**Data table under the step:** 
**Smell 1:** None
**Smell 2 (if any):** 
**Smell 3 (if any):** 
**Comment:** 
**Times used:** 22
**Open on GitHub:** advanced_topics/data_driven_execution/datatable_driven_parallel_execution.spec line 111 (https://github.com/getgauge/gauge-tests/blob/00a5bdc40d2fbda7e8f346e6629f63239e714d1c/specs/advanced_topics/data_driven_execution/datatable_driven_parallel_execution.spec)

## S22
**Step:** Create "spec" level "before" hook with exception
**Data table under the step:** 
**Smell 1:** None
**Smell 2 (if any):** 
**Smell 3 (if any):** 
**Comment:** 
**Times used:** 5
**Open on GitHub:** advanced_topics/data_driven_execution/datatable_driven_parallel_execution.spec line 126 (https://github.com/getgauge/gauge-tests/blob/00a5bdc40d2fbda7e8f346e6629f63239e714d1c/specs/advanced_topics/data_driven_execution/datatable_driven_parallel_execution.spec)

## S23
**Step:** Execute the current project in parallel in "4" streams and ensure failure
**Data table under the step:** 
**Smell 1:** None
**Smell 2 (if any):** 
**Smell 3 (if any):** 
**Comment:** 
**Times used:** 1
**Open on GitHub:** advanced_topics/data_driven_execution/datatable_driven_parallel_execution.spec line 135 (https://github.com/getgauge/gauge-tests/blob/00a5bdc40d2fbda7e8f346e6629f63239e714d1c/specs/advanced_topics/data_driven_execution/datatable_driven_parallel_execution.spec)

## S24
**Step:** Execute the spec "basic data table execution" and ensure success
**Data table under the step:** 
**Smell 1:** None
**Smell 2 (if any):** 
**Smell 3 (if any):** 
**Comment:** 
**Times used:** 21
**Open on GitHub:** advanced_topics/data_driven_execution/datatable_execution.spec line 25 (https://github.com/getgauge/gauge-tests/blob/00a5bdc40d2fbda7e8f346e6629f63239e714d1c/specs/advanced_topics/data_driven_execution/datatable_execution.spec)

## S25
**Step:** Execute the spec "row range data table execution" with row range "2" and ensure success
**Data table under the step:** 
**Smell 1:** None
**Smell 2 (if any):** 
**Smell 3 (if any):** 
**Comment:** 
**Times used:** 3
**Open on GitHub:** advanced_topics/data_driven_execution/datatable_row_range_execution.spec line 24 (https://github.com/getgauge/gauge-tests/blob/00a5bdc40d2fbda7e8f346e6629f63239e714d1c/specs/advanced_topics/data_driven_execution/datatable_row_range_execution.spec)

## S26
**Step:** Create a scenario "newScenario" in specification "newSpec" with steps to read and write to datastore
**Data table under the step:**
| step text | key | value | datastore type |
| Store in scenario datastore | gauge_test | Some temporary datastore value | Scenario |
| Read from scenario datastore | gauge_test |  | Scenario |
**Smell 1:** Misleading Step Definitions
**Smell 2 (if any):** 
**Smell 3 (if any):** 
**Comment:** 
**Times used:** 1
**Open on GitHub:** advanced_topics/data_store.spec line 17 (https://github.com/getgauge/gauge-tests/blob/00a5bdc40d2fbda7e8f346e6629f63239e714d1c/specs/advanced_topics/data_store.spec)

## S27
**Step:** Add tags "hadjka" to specification "newspec"
**Data table under the step:** 
**Smell 1:** None
**Smell 2 (if any):** 
**Smell 3 (if any):** 
**Comment:** 
**Times used:** 17
**Open on GitHub:** advanced_topics/data_store.spec line 51 (https://github.com/getgauge/gauge-tests/blob/00a5bdc40d2fbda7e8f346e6629f63239e714d1c/specs/advanced_topics/data_store.spec)

## S28
**Step:** Create a scenario "writeScenario" in specification "newSpec" with step to write to datastore
**Data table under the step:**
| step text | key | value | datastore type |
| Store in spec datastore | gauge_test | Some temporary datastore value | Spec |
**Smell 1:** None
**Smell 2 (if any):** 
**Smell 3 (if any):** 
**Comment:** 
**Times used:** 2
**Open on GitHub:** advanced_topics/data_store.spec line 52 (https://github.com/getgauge/gauge-tests/blob/00a5bdc40d2fbda7e8f346e6629f63239e714d1c/specs/advanced_topics/data_store.spec)

## S29
**Step:** Create a scenario "readScenario" in specification "newSpec" with step to read from datastore
**Data table under the step:**
| step text | key | value | datastore type |
| Read spec datastore | gauge_test |  | Spec |
**Smell 1:** None
**Smell 2 (if any):** 
**Smell 3 (if any):** 
**Comment:** 
**Times used:** 2
**Open on GitHub:** advanced_topics/data_store.spec line 58 (https://github.com/getgauge/gauge-tests/blob/00a5bdc40d2fbda7e8f346e6629f63239e714d1c/specs/advanced_topics/data_store.spec)

## S30
**Step:** Execute the following specs in order and ensure success
**Data table under the step:**
| Spec name |
| first write spec |
| second read spec |
**Smell 1:** None
**Smell 2 (if any):** 
**Smell 3 (if any):** 
**Comment:** 
**Times used:** 1
**Open on GitHub:** advanced_topics/data_store.spec line 109 (https://github.com/getgauge/gauge-tests/blob/00a5bdc40d2fbda7e8f346e6629f63239e714d1c/specs/advanced_topics/data_store.spec)

## S31
**Step:** Generated html report should have screenshot in spec "01 Hooks Spec" for element "SCENARIO"
**Data table under the step:**
| Element Name | Type | Error In |
| New scenario | scenario | before |
| New scenario | scenario | after |
**Smell 1:** None
**Smell 2 (if any):** 
**Smell 3 (if any):** 
**Comment:** 
**Times used:** 1
**Open on GitHub:** advanced_topics/hooks/execution_hooks_failing.spec line 114 (https://github.com/getgauge/gauge-tests/blob/00a5bdc40d2fbda7e8f346e6629f63239e714d1c/specs/advanced_topics/hooks/execution_hooks_failing.spec)

## S32
**Step:** Create "suite" level hooks with implementations "inside before suite hook" for before and "inside after suite hook" for after hook
**Data table under the step:** 
**Smell 1:** Hard-to-Understand Steps
**Smell 2 (if any):** 
**Smell 3 (if any):** 
**Comment:** 
**Times used:** 8
**Open on GitHub:** advanced_topics/hooks/execution_hooks_passing.spec line 31 (https://github.com/getgauge/gauge-tests/blob/00a5bdc40d2fbda7e8f346e6629f63239e714d1c/specs/advanced_topics/hooks/execution_hooks_passing.spec)

## S33
**Step:** Execute the specs in order and ensure success
**Data table under the step:** 
**Smell 1:** None
**Smell 2 (if any):** 
**Smell 3 (if any):** 
**Comment:** 
**Times used:** 1
**Open on GitHub:** advanced_topics/hooks/execution_hooks_passing.spec line 33 (https://github.com/getgauge/gauge-tests/blob/00a5bdc40d2fbda7e8f346e6629f63239e714d1c/specs/advanced_topics/hooks/execution_hooks_passing.spec)

## S34
**Step:** Execute the current project in parallel and ensure success
**Data table under the step:** 
**Smell 1:** None
**Smell 2 (if any):** 
**Smell 3 (if any):** 
**Comment:** 
**Times used:** 1
**Open on GitHub:** advanced_topics/parallel_execution.spec line 46 (https://github.com/getgauge/gauge-tests/blob/00a5bdc40d2fbda7e8f346e6629f63239e714d1c/specs/advanced_topics/parallel_execution.spec)

## S35
**Step:** Rerun failed scenarios and ensure failure
**Data table under the step:** 
**Smell 1:** None
**Smell 2 (if any):** 
**Smell 3 (if any):** 
**Comment:** 
**Times used:** 4
**Open on GitHub:** advanced_topics/rerun/rerun_failed_specs.spec line 42 (https://github.com/getgauge/gauge-tests/blob/00a5bdc40d2fbda7e8f346e6629f63239e714d1c/specs/advanced_topics/rerun/rerun_failed_specs.spec)

## S36
**Step:** Update scenario "Sample scenario" in specification "Basic_spec_execution" with the following steps unimplemented
**Data table under the step:**
| step text |
| First step |
**Smell 1:** Ambiguous Step
**Smell 2 (if any):** 
**Smell 3 (if any):** 
**Comment:** 
**Times used:** 3
**Open on GitHub:** advanced_topics/rerun/rerun_failed_specs.spec line 103 (https://github.com/getgauge/gauge-tests/blob/00a5bdc40d2fbda7e8f346e6629f63239e714d1c/specs/advanced_topics/rerun/rerun_failed_specs.spec)

## S37
**Step:** Rerun failed scenarios and ensure success
**Data table under the step:** 
**Smell 1:** Ambiguous Step
**Smell 2 (if any):** 
**Smell 3 (if any):** 
**Comment:** 
**Times used:** 2
**Open on GitHub:** advanced_topics/rerun/rerun_failed_specs.spec line 109 (https://github.com/getgauge/gauge-tests/blob/00a5bdc40d2fbda7e8f346e6629f63239e714d1c/specs/advanced_topics/rerun/rerun_failed_specs.spec)

## S38
**Step:** Rerun failed scenarios with log level debug
**Data table under the step:** 
**Smell 1:** None
**Smell 2 (if any):** 
**Smell 3 (if any):** 
**Comment:** 
**Times used:** 1
**Open on GitHub:** advanced_topics/rerun/rerun_failed_specs.spec line 204 (https://github.com/getgauge/gauge-tests/blob/00a5bdc40d2fbda7e8f346e6629f63239e714d1c/specs/advanced_topics/rerun/rerun_failed_specs.spec)

## S39
**Step:** Rerun failed scenarios with specific directory
**Data table under the step:** 
**Smell 1:** None
**Smell 2 (if any):** 
**Smell 3 (if any):** 
**Comment:** 
**Times used:** 1
**Open on GitHub:** advanced_topics/rerun/rerun_failed_specs.spec line 233 (https://github.com/getgauge/gauge-tests/blob/00a5bdc40d2fbda7e8f346e6629f63239e714d1c/specs/advanced_topics/rerun/rerun_failed_specs.spec)

## S40
**Step:** Repeat last run and ensure "FAILURE"
**Data table under the step:** 
**Smell 1:** None
**Smell 2 (if any):** 
**Smell 3 (if any):** 
**Comment:** 
**Times used:** 3
**Open on GitHub:** advanced_topics/rerun/rerun_last.spec line 41 (https://github.com/getgauge/gauge-tests/blob/00a5bdc40d2fbda7e8f346e6629f63239e714d1c/specs/advanced_topics/rerun/rerun_last.spec)

## S41
**Step:** Repeat last run with log level debug and ensure success
**Data table under the step:** 
**Smell 1:** None
**Smell 2 (if any):** 
**Smell 3 (if any):** 
**Comment:** 
**Times used:** 1
**Open on GitHub:** advanced_topics/rerun/rerun_last.spec line 213 (https://github.com/getgauge/gauge-tests/blob/00a5bdc40d2fbda7e8f346e6629f63239e714d1c/specs/advanced_topics/rerun/rerun_last.spec)

## S42
**Step:** Repeat last run with specific directory
**Data table under the step:** 
**Smell 1:** None
**Smell 2 (if any):** 
**Smell 3 (if any):** 
**Comment:** 
**Times used:** 1
**Open on GitHub:** advanced_topics/rerun/rerun_last.spec line 242 (https://github.com/getgauge/gauge-tests/blob/00a5bdc40d2fbda7e8f346e6629f63239e714d1c/specs/advanced_topics/rerun/rerun_last.spec)

## S43
**Step:** Execute current project with failed and repeat flags
**Data table under the step:** 
**Smell 1:** None
**Smell 2 (if any):** 
**Smell 3 (if any):** 
**Comment:** 
**Times used:** 1
**Open on GitHub:** advanced_topics/rerun/rerun_last.spec line 258 (https://github.com/getgauge/gauge-tests/blob/00a5bdc40d2fbda7e8f346e6629f63239e714d1c/specs/advanced_topics/rerun/rerun_last.spec)

## S44
**Step:** Execute specs with tags "parallelizable" in "2" parallel streams and other specs serially
**Data table under the step:** 
**Smell 1:** None
**Smell 2 (if any):** 
**Smell 3 (if any):** 
**Comment:** 
**Times used:** 2
**Open on GitHub:** advanced_topics/run_specs_before_parallel_execution.spec line 50 (https://github.com/getgauge/gauge-tests/blob/00a5bdc40d2fbda7e8f346e6629f63239e714d1c/specs/advanced_topics/run_specs_before_parallel_execution.spec)

## S45
**Step:** Add tags "tag1" to scenario "failing scenario" in specification "retry_on_failure_spec"
**Data table under the step:** 
**Smell 1:** None
**Smell 2 (if any):** 
**Smell 3 (if any):** 
**Comment:** 
**Times used:** 15
**Open on GitHub:** advanced_topics/tags/scenario_retry.spec line 12 (https://github.com/getgauge/gauge-tests/blob/00a5bdc40d2fbda7e8f346e6629f63239e714d1c/specs/advanced_topics/tags/scenario_retry.spec)

## S46
**Step:** Execute spec "retry_on_failure_spec" with following flags ensure failure
**Data table under the step:** 
**Smell 1:** Verbose Step Definitions
**Smell 2 (if any):** 
**Smell 3 (if any):** 
**Comment:** 
**Times used:** 3
**Open on GitHub:** advanced_topics/tags/scenario_retry.spec line 31 (https://github.com/getgauge/gauge-tests/blob/00a5bdc40d2fbda7e8f346e6629f63239e714d1c/specs/advanced_topics/tags/scenario_retry.spec)

## S47
**Step:** Console should contain following output for "3" times
**Data table under the step:**
| console output |
| Failed Step: Failing Scenario step |
**Smell 1:** None
**Smell 2 (if any):** 
**Smell 3 (if any):** 
**Comment:** 
**Times used:** 3
**Open on GitHub:** advanced_topics/tags/scenario_retry.spec line 36 (https://github.com/getgauge/gauge-tests/blob/00a5bdc40d2fbda7e8f346e6629f63239e714d1c/specs/advanced_topics/tags/scenario_retry.spec)

## S48
**Step:** Execute the tags "tag1 & tag2" in spec "tags_expression_execution" and ensure success
**Data table under the step:** 
**Smell 1:** None
**Smell 2 (if any):** 
**Smell 3 (if any):** 
**Comment:** 
**Times used:** 11
**Open on GitHub:** advanced_topics/tags/scenario_tagged_expression_execution.spec line 39 (https://github.com/getgauge/gauge-tests/blob/00a5bdc40d2fbda7e8f346e6629f63239e714d1c/specs/advanced_topics/tags/scenario_tagged_expression_execution.spec)

## S49
**Step:** Create "scenario" level "before" hook with implementation "inside before scenario hook" with "AND" aggregated tags
**Data table under the step:**
| tags |
| tag1 |
| tag2 |
| tag4 |
**Smell 1:** Hard-to-Understand Steps
**Smell 2 (if any):** 
**Smell 3 (if any):** 
**Comment:** 
**Times used:** 13
**Open on GitHub:** advanced_topics/tags/tagged_hooks_scenario_level.spec line 43 (https://github.com/getgauge/gauge-tests/blob/00a5bdc40d2fbda7e8f346e6629f63239e714d1c/specs/advanced_topics/tags/tagged_hooks_scenario_level.spec)

## S50
**Step:** Ensure success while executing current project with environment variables
**Data table under the step:**
| Environment Variable | Value |
| gauge_custom_compile_dir | test/java |
**Smell 1:** None
**Smell 2 (if any):** 
**Smell 3 (if any):** 
**Comment:** 
**Times used:** 4
**Open on GitHub:** langauge_specific/java/custom_compile_dir.spec line 15 (https://github.com/getgauge/gauge-tests/blob/00a5bdc40d2fbda7e8f346e6629f63239e714d1c/specs/langauge_specific/java/custom_compile_dir.spec)

## S51
**Step:** Initialize a project named "init_proj" with the example specs
**Data table under the step:** 
**Smell 1:** None
**Smell 2 (if any):** 
**Smell 3 (if any):** 
**Comment:** 
**Times used:** 2
**Open on GitHub:** project_initialization.spec line 13 (https://github.com/getgauge/gauge-tests/blob/00a5bdc40d2fbda7e8f346e6629f63239e714d1c/specs/project_initialization.spec)

## S52
**Step:** The following file structure should be created
**Data table under the step:**
| name | type |
| manifest.json | file |
| specs | dir |
| specs/example.spec | file |
| env | dir |
… 2 more rows
**Smell 1:** Verbose Step Definitions
**Smell 2 (if any):** 
**Smell 3 (if any):** 
**Comment:** 
**Times used:** 2
**Open on GitHub:** project_initialization.spec line 14 (https://github.com/getgauge/gauge-tests/blob/00a5bdc40d2fbda7e8f346e6629f63239e714d1c/specs/project_initialization.spec)

## S53
**Step:** Verify language specific files are created
**Data table under the step:** 
**Smell 1:** Unclear Assertions
**Smell 2 (if any):** 
**Smell 3 (if any):** 
**Comment:** 
**Times used:** 2
**Open on GitHub:** project_initialization.spec line 25 (https://github.com/getgauge/gauge-tests/blob/00a5bdc40d2fbda7e8f346e6629f63239e714d1c/specs/project_initialization.spec)

## S54
**Step:** Verify language specific .gitignore is created
**Data table under the step:** 
**Smell 1:** None
**Smell 2 (if any):** 
**Smell 3 (if any):** 
**Comment:** 
**Times used:** 1
**Open on GitHub:** project_initialization.spec line 47 (https://github.com/getgauge/gauge-tests/blob/00a5bdc40d2fbda7e8f346e6629f63239e714d1c/specs/project_initialization.spec)

## S55
**Step:** In an empty directory, use default initialization of a project named "init_proj_unknown" in language "unknown"
**Data table under the step:** 
**Smell 1:** None
**Smell 2 (if any):** 
**Smell 3 (if any):** 
**Comment:** 
**Times used:** 1
**Open on GitHub:** project_initialization.spec line 54 (https://github.com/getgauge/gauge-tests/blob/00a5bdc40d2fbda7e8f346e6629f63239e714d1c/specs/project_initialization.spec)

## S56
**Step:** Directory "init_proj_unknown" should be empty
**Data table under the step:** 
**Smell 1:** None
**Smell 2 (if any):** 
**Smell 3 (if any):** 
**Comment:** 
**Times used:** 1
**Open on GitHub:** project_initialization.spec line 61 (https://github.com/getgauge/gauge-tests/blob/00a5bdc40d2fbda7e8f346e6629f63239e714d1c/specs/project_initialization.spec)

## S57
**Step:** Create "resolve concept" in "concept" within sub folder "specs/subfolder" with the following steps
**Data table under the step:**
| step text |
| sample_concept |
**Smell 1:** None
**Smell 2 (if any):** 
**Smell 3 (if any):** 
**Comment:** 
**Times used:** 6
**Open on GitHub:** terminologies/concepts/concept_execution.spec line 17 (https://github.com/getgauge/gauge-tests/blob/00a5bdc40d2fbda7e8f346e6629f63239e714d1c/specs/terminologies/concepts/concept_execution.spec)

## S58
**Step:** Execute the spec "concept" from folder "specs/subfolder/" and ensure success
**Data table under the step:** 
**Smell 1:** None
**Smell 2 (if any):** 
**Smell 3 (if any):** 
**Comment:** 
**Times used:** 1
**Open on GitHub:** terminologies/concepts/concept_execution.spec line 23 (https://github.com/getgauge/gauge-tests/blob/00a5bdc40d2fbda7e8f346e6629f63239e714d1c/specs/terminologies/concepts/concept_execution.spec)

## S59
**Step:** Create a scenario "Concept Testing" in specification "Spec 1" with the following steps unimplemented
**Data table under the step:**
| step text |
| concept with "abc" and "xyz" |
| Tell "HI" to "Gauge" |
**Smell 1:** None
**Smell 2 (if any):** 
**Smell 3 (if any):** 
**Comment:** 
**Times used:** 16
**Open on GitHub:** terminologies/concepts/concept_failing.spec line 25 (https://github.com/getgauge/gauge-tests/blob/00a5bdc40d2fbda7e8f346e6629f63239e714d1c/specs/terminologies/concepts/concept_failing.spec)

## S60
**Step:** Console should contain "2" duplicate concept definition list "concept"
**Data table under the step:** 
**Smell 1:** None
**Smell 2 (if any):** 
**Smell 3 (if any):** 
**Comment:** 
**Times used:** 1
**Open on GitHub:** terminologies/concepts/duplicate_concept_definition.spec line 41 (https://github.com/getgauge/gauge-tests/blob/00a5bdc40d2fbda7e8f346e6629f63239e714d1c/specs/terminologies/concepts/duplicate_concept_definition.spec)

## S61
**Step:** Step "First context" should appear in "basic context execution" "2" times in the report
**Data table under the step:** 
**Smell 1:** None
**Smell 2 (if any):** 
**Smell 3 (if any):** 
**Comment:** 
**Times used:** 2
**Open on GitHub:** terminologies/html_report_context_teardown.spec line 56 (https://github.com/getgauge/gauge-tests/blob/00a5bdc40d2fbda7e8f346e6629f63239e714d1c/specs/terminologies/html_report_context_teardown.spec)

## S62
**Step:** Create a csv file "abc" with "header\none\ntwo"
**Data table under the step:** 
**Smell 1:** None
**Smell 2 (if any):** 
**Smell 3 (if any):** 
**Comment:** 
**Times used:** 1
**Open on GitHub:** terminologies/parameters/data_table.spec line 45 (https://github.com/getgauge/gauge-tests/blob/00a5bdc40d2fbda7e8f346e6629f63239e714d1c/specs/terminologies/parameters/data_table.spec)

## S63
**Step:** Execute the spec "specWithMultipleScenarios" with scenario at "6" and ensure success
**Data table under the step:** 
**Smell 1:** None
**Smell 2 (if any):** 
**Smell 3 (if any):** 
**Comment:** 
**Times used:** 1
**Open on GitHub:** terminologies/scenarios/scenario_execution.spec line 29 (https://github.com/getgauge/gauge-tests/blob/00a5bdc40d2fbda7e8f346e6629f63239e714d1c/specs/terminologies/scenarios/scenario_execution.spec)

## S64
**Step:** Check for validation errors in the project and ensure failure
**Data table under the step:** 
**Smell 1:** Misleading Step Definitions
**Smell 2 (if any):** 
**Smell 3 (if any):** 
**Comment:** 
**Times used:** 5
**Open on GitHub:** terminologies/scenarios/validation.spec line 18 (https://github.com/getgauge/gauge-tests/blob/00a5bdc40d2fbda7e8f346e6629f63239e714d1c/specs/terminologies/scenarios/validation.spec)

## S65
**Step:** Check for validation errors in the project and ensure success
**Data table under the step:** 
**Smell 1:** None
**Smell 2 (if any):** 
**Smell 3 (if any):** 
**Comment:** 
**Times used:** 1
**Open on GitHub:** terminologies/scenarios/validation.spec line 38 (https://github.com/getgauge/gauge-tests/blob/00a5bdc40d2fbda7e8f346e6629f63239e714d1c/specs/terminologies/scenarios/validation.spec)

## S66
**Step:** Verify Console Details <table:resources/terminologies/specifications/basic_steps/one_scenario_passing/console_statistics.csv><table:resources/terminologies/specifications/basic_steps/one_scenario_passing/console_output.csv>
**Data table under the step:** 
**Smell 1:** Ambiguous Step
**Smell 2 (if any):** 
**Smell 3 (if any):** 
**Comment:** 
**Times used:** 3
**Open on GitHub:** terminologies/specifications/basic_specs.spec line 22 (https://github.com/getgauge/gauge-tests/blob/00a5bdc40d2fbda7e8f346e6629f63239e714d1c/specs/terminologies/specifications/basic_specs.spec)

## S67
**Step:** Verify HTML Details <table:resources/terminologies/specifications/basic_steps/one_scenario_passing/html_statistics.csv><table:resources/terminologies/specifications/basic_steps/one_scenario_passing/html_scenario.csv>
**Data table under the step:** 
**Smell 1:** Ambiguous Step
**Smell 2 (if any):** 
**Smell 3 (if any):** 
**Comment:** 
**Times used:** 3
**Open on GitHub:** terminologies/specifications/basic_specs.spec line 24 (https://github.com/getgauge/gauge-tests/blob/00a5bdc40d2fbda7e8f346e6629f63239e714d1c/specs/terminologies/specifications/basic_specs.spec)

## S68
**Step:** Execute the current project in fail-safe mode and ensure success
**Data table under the step:** 
**Smell 1:** None
**Smell 2 (if any):** 
**Smell 3 (if any):** 
**Comment:** 
**Times used:** 1
**Open on GitHub:** terminologies/specifications/fail_safe.spec line 32 (https://github.com/getgauge/gauge-tests/blob/00a5bdc40d2fbda7e8f346e6629f63239e714d1c/specs/terminologies/specifications/fail_safe.spec)

## S69
**Step:** Format specs and ensure failure
**Data table under the step:** 
**Smell 1:** None
**Smell 2 (if any):** 
**Smell 3 (if any):** 
**Comment:** 
**Times used:** 2
**Open on GitHub:** terminologies/specifications/formating.spec line 28 (https://github.com/getgauge/gauge-tests/blob/00a5bdc40d2fbda7e8f346e6629f63239e714d1c/specs/terminologies/specifications/formating.spec)

## S70
**Step:** Spec "spec formatting" should not be formatted
**Data table under the step:** 
**Smell 1:** None
**Smell 2 (if any):** 
**Smell 3 (if any):** 
**Comment:** 
**Times used:** 2
**Open on GitHub:** terminologies/specifications/formating.spec line 36 (https://github.com/getgauge/gauge-tests/blob/00a5bdc40d2fbda7e8f346e6629f63239e714d1c/specs/terminologies/specifications/formating.spec)

## S71
**Step:** Execute the spec folder "specs1/" and ensure success
**Data table under the step:** 
**Smell 1:** None
**Smell 2 (if any):** 
**Smell 3 (if any):** 
**Comment:** 
**Times used:** 3
**Open on GitHub:** terminologies/specifications/multiple_specs_in_a_folder.spec line 33 (https://github.com/getgauge/gauge-tests/blob/00a5bdc40d2fbda7e8f346e6629f63239e714d1c/specs/terminologies/specifications/multiple_specs_in_a_folder.spec)

## S72
**Step:** Create a specification "Basic spec execution" with the following unimplemented contexts
**Data table under the step:**
| step text |
| First context |
**Smell 1:** None
**Smell 2 (if any):** 
**Smell 3 (if any):** 
**Comment:** 
**Times used:** 4
**Open on GitHub:** terminologies/specifications/validation.spec line 55 (https://github.com/getgauge/gauge-tests/blob/00a5bdc40d2fbda7e8f346e6629f63239e714d1c/specs/terminologies/specifications/validation.spec)

## S73
**Step:** Add the following unimplemented teardown steps in specification "Basic spec execution"
**Data table under the step:**
| step text |
| tear down unimplemented step |
**Smell 1:** None
**Smell 2 (if any):** 
**Smell 3 (if any):** 
**Comment:** 
**Times used:** 2
**Open on GitHub:** terminologies/specifications/validationSuggestion.spec line 122 (https://github.com/getgauge/gauge-tests/blob/00a5bdc40d2fbda7e8f346e6629f63239e714d1c/specs/terminologies/specifications/validationSuggestion.spec)

## S74
**Step:** Add xml report plugin in manifest.json
**Data table under the step:** 
**Smell 1:** None
**Smell 2 (if any):** 
**Smell 3 (if any):** 
**Comment:** 
**Times used:** 1
**Open on GitHub:** terminologies/xml_report_context_teardown.spec line 7 (https://github.com/getgauge/gauge-tests/blob/00a5bdc40d2fbda7e8f346e6629f63239e714d1c/specs/terminologies/xml_report_context_teardown.spec)

## S75
**Step:** verify statistics in xml with
**Data table under the step:**
| totalCount | scenarioCount | failCount | skippedCount |
| 1 | 2 | 0 | 0 |
**Smell 1:** None
**Smell 2 (if any):** 
**Smell 3 (if any):** 
**Comment:** 
**Times used:** 2
**Open on GitHub:** terminologies/xml_report_context_teardown.spec line 51 (https://github.com/getgauge/gauge-tests/blob/00a5bdc40d2fbda7e8f346e6629f63239e714d1c/specs/terminologies/xml_report_context_teardown.spec)


# Sheet: Dropdown options

Hard-Coded Data | Yes | Yes
Hard-Coded Named Entity | No | No
Ambiguous Step |  | Not sure
Ambiguous Step (Table Row)
Steps with Ambiguous Keywords
Conditional Steps
Multiple Actions per Step
Hard-to-Understand Steps
Unnecessary Negations
Misleading Step Definitions
Non-descriptive Step Names
Verbose Step Definitions
Unclear Setup Steps
Untestable Steps
Unclear Assertions
Incorrect Assertions
Steps with UI Assertions
UI Element Dependency
Insufficient Waits
Steps with External Data Sources
Steps with External Dependencies
Steps with Side Effects
Complicated Step Definitions
Steps with Overly Complex Logic
Steps with Complex Loops
None
