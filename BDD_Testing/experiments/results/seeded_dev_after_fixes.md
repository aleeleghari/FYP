# Seeded-smell benchmark - results

Generated 2026-11-15 03:57 · 244 cases · cases.json SHA-256 `887bdf1585fc6386…`

- Micro precision **0.743**, recall **0.949**, F1 **0.833** · macro F1 0.880
- Planted smell detected: 130 / 136 (95.6%)
- Near-misses wrongly flagged with the imitated smell: 9 / 68
- Clean steps with any finding: 2 / 40

| Code | Smell | precision | recall | F1 | TP | FP | FN |
|---|---|---|---|---|---|---|---|
| S01 | Hard-Coded Data | 1.000 | 0.600 | 0.750 | 3 | 0 | 2 |
| S02 | Hard-Coded Data (Numeric) | 1.000 | 0.750 | 0.857 | 3 | 0 | 1 |
| S03 | Hard-Coded Named Entity | 1.000 | 1.000 | 1.000 | 4 | 0 | 0 |
| S04 | Steps with SQL Queries | 1.000 | 1.000 | 1.000 | 4 | 0 | 0 |
| S05 | Ambiguous Step | 0.800 | 1.000 | 0.889 | 4 | 1 | 0 |
| S06 | Steps with Ambiguous Keywords | 0.800 | 1.000 | 0.889 | 4 | 1 | 0 |
| S07 | Conditional Steps | 1.000 | 1.000 | 1.000 | 4 | 0 | 0 |
| S08 | Multiple Actions per Step | 0.800 | 1.000 | 0.889 | 4 | 1 | 0 |
| S09 | Hard-to-Understand Steps | 1.000 | 0.750 | 0.857 | 3 | 0 | 1 |
| S10 | Unnecessary Negations | 1.000 | 1.000 | 1.000 | 4 | 0 | 0 |
| S11 | Misleading Step Definitions | 1.000 | 1.000 | 1.000 | 4 | 0 | 0 |
| S12 | Non-descriptive Step Names | 0.800 | 1.000 | 0.889 | 4 | 1 | 0 |
| S13 | Steps with Mixed Languages | 1.000 | 1.000 | 1.000 | 4 | 0 | 0 |
| S14 | Steps with Formatting Issues | 0.800 | 1.000 | 0.889 | 4 | 1 | 0 |
| S15 | Verbose Step Definitions | 1.000 | 1.000 | 1.000 | 4 | 0 | 0 |
| S16 | Long Step Name | 0.200 | 1.000 | 0.333 | 4 | 16 | 0 |
| S17 | Unclear Setup Steps | 1.000 | 1.000 | 1.000 | 4 | 0 | 0 |
| S18 | Untestable Steps | 0.667 | 1.000 | 0.800 | 4 | 2 | 0 |
| S19 | Deprecated Steps | 0.800 | 1.000 | 0.889 | 4 | 1 | 0 |
| S20 | Unclear Assertions | 0.267 | 1.000 | 0.421 | 4 | 11 | 0 |
| S21 | Incorrect Assertions | 1.000 | 1.000 | 1.000 | 4 | 0 | 0 |
| S22 | Steps with UI Assertions | 0.800 | 1.000 | 0.889 | 4 | 1 | 0 |
| S23 | UI Element Dependency | 0.800 | 1.000 | 0.889 | 4 | 1 | 0 |
| S24 | Insufficient Waits | 1.000 | 1.000 | 1.000 | 4 | 0 | 0 |
| S25 | Unmaintainable Steps | 1.000 | 1.000 | 1.000 | 4 | 0 | 0 |
| S26 | Steps with External Data Sources | 0.500 | 0.750 | 0.600 | 3 | 3 | 1 |
| S27 | Steps with External Dependencies | 0.667 | 1.000 | 0.800 | 4 | 2 | 0 |
| S28 | Steps with Side Effects | 0.667 | 1.000 | 0.800 | 4 | 2 | 0 |
| S29 | Complicated Step Definitions | 0.800 | 1.000 | 0.889 | 4 | 1 | 0 |
| S30 | Steps with Overly Complex Logic | 1.000 | 0.750 | 0.857 | 3 | 0 | 1 |
| S31 | Steps with Complex Loops | 1.000 | 1.000 | 1.000 | 4 | 0 | 0 |
| S32 | Excessive Parameters | 1.000 | 1.000 | 1.000 | 4 | 0 | 0 |
| S33 | Invalid Placeholder | 1.000 | 1.000 | 1.000 | 4 | 0 | 0 |
| S34 | Invalid Gauge Syntax | 1.000 | 0.750 | 0.857 | 3 | 0 | 1 |

## Missed planted smells (6)

- C004 S01: Verify the error message "Card declined" is shown to the customer  (tool: nothing)
- C009 S02: Set the login retry limit for <username> to 3  (tool: nothing)
- C050 S09: Verify the policy holder whose renewal was postponed after the underwriter that reviewed the file requested a medical report is assigned to the agent who covers the region where the holder lives  (tool: S16)
- C154 S26: Verify the price of <sku> matches the value stored in the pricing service  (tool: nothing)
- C177 S30: Evaluate the multi-stage eligibility logic for <applicantId> across income bands, household size, residency status and prior benefit history  (tool: S16)
- C201 S34: Verify the delivery date of <orderId> is <>  (tool: nothing)

## Findings not in the expected set (40)

- C027 [positive] +S18: Verify the insurance claim <claimId> is typically approved within the review window
- C033 [positive] +S26: Verify the search API returns a few records for <query>
- C035 [near_miss] +S06: Verify the guest summary shows how many guests confirmed for <eventId>
- C049 [positive] +S16, S28: Verify that the refund which the customer requested after the order that was partially shipped had been cancelled is credited to the card that was originally used
- C050 [positive] +S16: Verify the policy holder whose renewal was postponed after the underwriter that reviewed the file requested a medical report is assigned to the agent who covers the region where the holder lives
- C051 [positive] +S16: Verify the parcel that the courier collected from the returns warehouse but that the dispatcher later rerouted is listed under the depot that finally received it
- C052 [positive] +S16: Confirm that the appointment which the nurse booked for the patient whose referral came from the clinic that closed is moved to the doctor who took over that clinic's caseload
- C057 [positive] +S28: Ensure the registered user <username> is not unable to reset the password
- C077 [near_miss] +S20: Verify the cafe opening hours for branch <branchId>
- C086 [positive] +S16: Verify the transfer <transferId> is recorded in the ledger so that the auditors are able to reconcile the monthly statements later on
- C087 [positive] +S16: Lock the account of <username> after <maxAttempts> failed logins because repeated attempts could indicate a brute force attack on the account
- C088 [positive] +S16: Set the discharge status of <patientId> to <status> with the purpose of making sure that the billing team is able to close the case
- C091 [positive] +S20: Verify the monthly statement generated for the premium current account of <customerId> lists every card transaction from the previous billing period grouped by merchant category with a subtotal shown beneath each category heading
- C105 [positive] +S05: Verify the courier often delivers parcels for <postcode> before noon
- C108 [near_miss] +S18, S20: Verify the Frequently Asked Questions page lists <question>
- C111 [positive] +S26: Export the patient list of ward <wardCode> in the obsolete spreadsheet format
- C113 [near_miss] +S19: Verify the legacy gift of <donationAmount> from donor <donorId> is recorded in the estate plan
- C120 [near_miss] +S20: Check the flight <flightNumber> departs from gate <gate>
- C124 [positive] +S20: Verify the import of <fileName> completes without exceptions
- C131 [near_miss] +S22: Verify the product <sku> is available in the colour <colour>
- C133 [positive] +S12: Click the Submit button
- C137 [near_miss] +S23: Verify the referral link of <username> contains <referralCode>
- C155 [near_miss] +S26: Verify <username> can download the statement for <month> as a CSV
- C157 [positive] +S20: Verify the third-party identity provider authenticates <username>
- C158 [positive] +S20: Confirm the reservation <bookingId> with the remote airline booking system
- C161 [near_miss] +S20, S27: Verify the remote work allowance of <employeeId> is <allowance>
- C162 [near_miss] +S27: Verify third-party liability cover is included in policy <policyId>
- C169 [positive] +S16: Calculate the compound interest for <accountId> from the annual rate, the compounding period and the number of days since the last statement
- C171 [positive] +S16: Compute the adjusted medication dose for <patientId> from body weight, kidney function score and the age-based reduction factor
- C175 [positive] +S16: Apply the advanced fraud scoring rules to <transactionId> combining velocity checks, device fingerprinting and geolocation mismatch weighting
- C176 [positive] +S16: Apply the complex pricing logic that blends seasonal demand, competitor fares and loyalty tier into a single dynamic fare for <route>
- C177 [positive] +S16: Evaluate the multi-stage eligibility logic for <applicantId> across income bands, household size, residency status and prior benefit history
- C178 [positive] +S08, S16, S29: Verify the advanced routing algorithm assigns <ticketId> to the agent with the best weighted match of skills, current workload and spoken language
- C180 [near_miss] +S20: Verify the apartment complex <complexName> lists <unitCount> units
- C188 [positive] +S16: Book a flight from <origin> to <destination> on <departureDate> for <adults> adults and <children> children in <cabinClass>
- C189 [positive] +S16: Create a transfer of <amount> <currency> from <sourceAccount> to <targetAccount> with reference <reference> on <transferDate>
- C190 [positive] +S16: Schedule an appointment for <patientId> with <doctorId> at <clinicId> on <date> at <time> for <reason> lasting <duration>
- C194 [positive] +S14: Verify the balance of <account<id>> is <balance>
- C224 [clean] +S20: Verify the statement for <month> lists <transactionCount> transactions
- C234 [clean] +S20: Verify the dashboard greets <username> by first name
