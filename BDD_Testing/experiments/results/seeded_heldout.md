# Seeded-smell benchmark - results

Generated 2026-11-15 04:01 · 244 cases · cases.json SHA-256 `bd3d5560d4f360d0…`

- Micro precision **0.725**, recall **0.883**, F1 **0.796** · macro F1 0.840
- Planted smell detected: 121 / 136 (89.0%)
- Near-misses wrongly flagged with the imitated smell: 9 / 68
- Clean steps with any finding: 3 / 40

| Code | Smell | precision | recall | F1 | TP | FP | FN |
|---|---|---|---|---|---|---|---|
| S01 | Hard-Coded Data | 1.000 | 0.500 | 0.667 | 2 | 0 | 2 |
| S02 | Hard-Coded Data (Numeric) | 1.000 | 0.600 | 0.750 | 3 | 0 | 2 |
| S03 | Hard-Coded Named Entity | 1.000 | 0.750 | 0.857 | 3 | 0 | 1 |
| S04 | Steps with SQL Queries | 1.000 | 1.000 | 1.000 | 4 | 0 | 0 |
| S05 | Ambiguous Step | 0.600 | 0.750 | 0.667 | 3 | 2 | 1 |
| S06 | Steps with Ambiguous Keywords | 0.750 | 0.750 | 0.750 | 3 | 1 | 1 |
| S07 | Conditional Steps | 0.750 | 0.750 | 0.750 | 3 | 1 | 1 |
| S08 | Multiple Actions per Step | 0.300 | 0.750 | 0.429 | 3 | 7 | 1 |
| S09 | Hard-to-Understand Steps | 0.800 | 1.000 | 0.889 | 4 | 1 | 0 |
| S10 | Unnecessary Negations | 1.000 | 1.000 | 1.000 | 4 | 0 | 0 |
| S11 | Misleading Step Definitions | 1.000 | 1.000 | 1.000 | 4 | 0 | 0 |
| S12 | Non-descriptive Step Names | 1.000 | 1.000 | 1.000 | 4 | 0 | 0 |
| S13 | Steps with Mixed Languages | 1.000 | 1.000 | 1.000 | 4 | 0 | 0 |
| S14 | Steps with Formatting Issues | 0.800 | 1.000 | 0.889 | 4 | 1 | 0 |
| S15 | Verbose Step Definitions | 1.000 | 1.000 | 1.000 | 4 | 0 | 0 |
| S16 | Long Step Name | 0.222 | 1.000 | 0.364 | 4 | 14 | 0 |
| S17 | Unclear Setup Steps | 1.000 | 0.750 | 0.857 | 3 | 0 | 1 |
| S18 | Untestable Steps | 1.000 | 1.000 | 1.000 | 4 | 0 | 0 |
| S19 | Deprecated Steps | 0.800 | 1.000 | 0.889 | 4 | 1 | 0 |
| S20 | Unclear Assertions | 0.250 | 0.750 | 0.375 | 3 | 9 | 1 |
| S21 | Incorrect Assertions | 1.000 | 0.750 | 0.857 | 3 | 0 | 1 |
| S22 | Steps with UI Assertions | 0.800 | 1.000 | 0.889 | 4 | 1 | 0 |
| S23 | UI Element Dependency | 0.571 | 1.000 | 0.727 | 4 | 3 | 0 |
| S24 | Insufficient Waits | 1.000 | 0.750 | 0.857 | 3 | 0 | 1 |
| S25 | Unmaintainable Steps | 1.000 | 1.000 | 1.000 | 4 | 0 | 0 |
| S26 | Steps with External Data Sources | 0.800 | 1.000 | 0.889 | 4 | 1 | 0 |
| S27 | Steps with External Dependencies | 1.000 | 1.000 | 1.000 | 4 | 0 | 0 |
| S28 | Steps with Side Effects | 0.500 | 0.750 | 0.600 | 3 | 3 | 1 |
| S29 | Complicated Step Definitions | 0.800 | 1.000 | 0.889 | 4 | 1 | 0 |
| S30 | Steps with Overly Complex Logic | 1.000 | 0.750 | 0.857 | 3 | 0 | 1 |
| S31 | Steps with Complex Loops | 1.000 | 0.750 | 0.857 | 3 | 0 | 1 |
| S32 | Excessive Parameters | 1.000 | 1.000 | 1.000 | 4 | 0 | 0 |
| S33 | Invalid Placeholder | 1.000 | 1.000 | 1.000 | 4 | 0 | 0 |
| S34 | Invalid Gauge Syntax | 1.000 | 1.000 | 1.000 | 4 | 0 | 0 |

## Missed planted smells (15)

- H002 S01: Apply the promo code "SPRINGSALE" to the basket of <customer>  (tool: nothing)
- H004 S01: Set the authorization header to "live-key-abcdef" for <client>  (tool: nothing)
- H009 S02: Book 7 nights at <hotel> for <guest>  (tool: nothing)
- H015 S03: Transfer <amount> to the HSBC account of <payee>  (tool: nothing)
- H028 S05: Set the pickup time to roughly <time> for <ride_request>  (tool: nothing)
- H034 S06: Upload a large number of supporting documents to claim <claim_id>  (tool: nothing)
- H040 S07: When the patient is under <age_limit> request guardian consent, else skip the consent step  (tool: nothing)
- H046 S08: Upload <document> to the claim and submit it for review afterwards  (tool: nothing)
- H100 S17: Given the data is there  (tool: nothing)
- H117 S20: Ensure the order details are correct for <order_id>  (tool: nothing)
- H123 S21: The nightly sync for <branch> should finish with zero failures  (tool: nothing)
- H141 S24: Sleep for <duration> after submitting the claim  (tool: nothing)
- H163 S28: Delete all expired vouchers for <merchant>  (tool: nothing)
- H178 S30: Trigger the multi-stage triage logic that ranks patients by acuity, waiting time and comorbidity score before assigning <bed>  (tool: S16)
- H184 S31: Retry the payment for <order_id> up to <max_attempts> times  (tool: nothing)

## Findings not in the expected set (35)

- H008 [positive] +S20: Verify the search results for <query> load in under 300 milliseconds
- H029 [near_miss] +S05: Verify the configuration file under /etc/app is readable by <service_user>
- H030 [near_miss] +S05: Choose the Maybe response to the event invitation <invitation_id>
- H036 [near_miss] +S06, S08, S23: Verify the many-to-many link between <course> and <student> is saved
- H042 [near_miss] +S07: Verify the response for <resource> includes the If-None-Match header
- H049 [positive] +S08, S16, S28: Verify that the refund which was requested by the customer whose account was opened before <date> and whose balance is below <limit> is routed to manual review
- H050 [positive] +S08, S16: Ensure the booking which the agent created for the traveller who holds a gold card and who travels in <fare_class> but whose passport expires before <expiry_date> is marked for review
- H051 [positive] +S08, S16: Verify the prescription that the doctor who saw <patient> issued, which contains a controlled drug and which lacks a countersignature, appears in the pharmacist queue
- H052 [positive] +S08, S16: Check that the ticket raised by the user whose subscription lapsed but whose grace period, which started on <start_date>, is still running is assigned to <team>
- H083 [near_miss] +S20: Verify the formatted address for <customer> matches <expected_address>
- H085 [positive] +S16: Log in as <user> in order to make sure that the dashboard is reachable, because the following steps need an authenticated session
- H086 [positive] +S09, S16: Open the claims history for <policy> so that we can later confirm that the previous claim was already settled by the insurer
- H087 [positive] +S16: Enable sandbox mode for <merchant>, which is needed because the scenario has to avoid real card charges in the test environment
- H088 [positive] +S16: Clear the basket of <customer> first, for the purpose of making sure that the totals in the next step start from an empty state
- H094 [positive] +S20: Verify the onboarding checklist shown to the new hire <employee> on the first working day includes the laptop collection appointment, the security badge request, the payroll registration form, the mandatory compliance training modules, the team introduction meeting and the probation review date
- H113 [near_miss] +S19: Record a legacy gift of <amount> from <donor> to the charity fund
- H121 [positive] +S20: Verify the import of <file> completes without errors
- H125 [near_miss] +S20: Verify the failed login counter for <user> increases to <expected_count>
- H131 [near_miss] +S22: Verify the colour option <colour> is added to <product>
- H138 [near_miss] +S08, S23: Verify the share link for <document> grants read access to <colleague>
- H147 [positive] +S23: Tap the element By.id(checkoutSubmit) on the payment screen
- H155 [near_miss] +S26: Download the statement for <account> as a CSV file
- H157 [positive] +S28: Send the booking <booking_ref> to the third-party airline reservation system
- H158 [positive] +S20: Verify the upstream identity provider issues a token for <user>
- H168 [near_miss] +S28: Verify the payment summary shows the charge for <order_id>
- H170 [positive] +S16: Transform the raw sensor readings from <device> into hourly averages by converting the timestamps to UTC and discarding outliers beyond <threshold>
- H172 [positive] +S16: Convert the basket total for <order_id> from <source_currency> to <target_currency> using the mid-market rate with banker's rounding
- H175 [positive] +S16: Apply the advanced fraud-scoring rules that combine velocity, geolocation mismatch and device fingerprint weighting to transaction <transaction_id>
- H176 [positive] +S16: Evaluate the complex eligibility logic that weighs income, existing debt, employment history and credit utilisation to set the loan limit for <applicant>
- H177 [positive] +S08, S16, S29: Apply the sophisticated pricing algorithm that adjusts fares by demand, seasonality, competitor prices and booking window to <route>
- H178 [positive] +S16: Trigger the multi-stage triage logic that ranks patients by acuity, waiting time and comorbidity score before assigning <bed>
- H194 [positive] +S14: Search the catalogue for <product<name>>
- H223 [clean] +S20: Verify the prescription for <patient> lists <medication>
- H226 [clean] +S20: Check in <passenger> for flight <flight_number>
- H233 [clean] +S20: Verify the order history of <customer> lists <order_id>
