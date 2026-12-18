# Seeded-smell benchmark - results

Generated 2026-11-15 03:21 · 244 cases · cases.json SHA-256 `887bdf1585fc6386…`

- Micro precision **0.570**, recall **0.774**, F1 **0.656** · macro F1 0.726
- Planted smell detected: 106 / 136 (77.9%)
- Near-misses wrongly flagged with the imitated smell: 12 / 68
- Clean steps with any finding: 4 / 40

| Code | Smell | precision | recall | F1 | TP | FP | FN |
|---|---|---|---|---|---|---|---|
| S01 | Hard-Coded Data | 1.000 | 0.400 | 0.571 | 2 | 0 | 3 |
| S02 | Hard-Coded Data (Numeric) | 0.750 | 0.750 | 0.750 | 3 | 1 | 1 |
| S03 | Hard-Coded Named Entity | 1.000 | 1.000 | 1.000 | 4 | 0 | 0 |
| S04 | Steps with SQL Queries | 1.000 | 1.000 | 1.000 | 4 | 0 | 0 |
| S05 | Ambiguous Step | 0.800 | 1.000 | 0.889 | 4 | 1 | 0 |
| S06 | Steps with Ambiguous Keywords | 0.750 | 0.750 | 0.750 | 3 | 1 | 1 |
| S07 | Conditional Steps | 1.000 | 1.000 | 1.000 | 4 | 0 | 0 |
| S08 | Multiple Actions per Step | 0.750 | 0.750 | 0.750 | 3 | 1 | 1 |
| S09 | Hard-to-Understand Steps | 1.000 | 0.750 | 0.857 | 3 | 0 | 1 |
| S10 | Unnecessary Negations | 0.500 | 1.000 | 0.667 | 4 | 4 | 0 |
| S11 | Misleading Step Definitions | 1.000 | 1.000 | 1.000 | 4 | 0 | 0 |
| S12 | Non-descriptive Step Names | 1.000 | 1.000 | 1.000 | 4 | 0 | 0 |
| S13 | Steps with Mixed Languages | 1.000 | 1.000 | 1.000 | 4 | 0 | 0 |
| S14 | Steps with Formatting Issues | 1.000 | 0.500 | 0.667 | 2 | 0 | 2 |
| S15 | Verbose Step Definitions | 1.000 | 0.750 | 0.857 | 3 | 0 | 1 |
| S16 | Long Step Name | 0.191 | 1.000 | 0.320 | 4 | 17 | 0 |
| S17 | Unclear Setup Steps | 1.000 | 0.250 | 0.400 | 1 | 0 | 3 |
| S18 | Untestable Steps | 0.750 | 0.750 | 0.750 | 3 | 1 | 1 |
| S19 | Deprecated Steps | 0.800 | 1.000 | 0.889 | 4 | 1 | 0 |
| S20 | Unclear Assertions | 0.068 | 0.750 | 0.125 | 3 | 41 | 1 |
| S21 | Incorrect Assertions | 0.000 | 0.000 | 0.000 | 0 | 0 | 4 |
| S22 | Steps with UI Assertions | 0.667 | 0.500 | 0.571 | 2 | 1 | 2 |
| S23 | UI Element Dependency | 0.800 | 1.000 | 0.889 | 4 | 1 | 0 |
| S24 | Insufficient Waits | 1.000 | 0.250 | 0.400 | 1 | 0 | 3 |
| S25 | Unmaintainable Steps | 1.000 | 1.000 | 1.000 | 4 | 0 | 0 |
| S26 | Steps with External Data Sources | 0.571 | 1.000 | 0.727 | 4 | 3 | 0 |
| S27 | Steps with External Dependencies | 0.667 | 1.000 | 0.800 | 4 | 2 | 0 |
| S28 | Steps with Side Effects | 0.667 | 0.500 | 0.571 | 2 | 1 | 2 |
| S29 | Complicated Step Definitions | 0.800 | 1.000 | 0.889 | 4 | 1 | 0 |
| S30 | Steps with Overly Complex Logic | 1.000 | 0.750 | 0.857 | 3 | 0 | 1 |
| S31 | Steps with Complex Loops | 0.571 | 1.000 | 0.727 | 4 | 3 | 0 |
| S32 | Excessive Parameters | 1.000 | 1.000 | 1.000 | 4 | 0 | 0 |
| S33 | Invalid Placeholder | 1.000 | 1.000 | 1.000 | 4 | 0 | 0 |
| S34 | Invalid Gauge Syntax | 0.000 | 0.000 | 0.000 | 0 | 0 | 4 |

## Missed planted smells (30)

- C003 S01: Upload the claim document "C:/data/claims/claim_form.pdf"  (tool: nothing)
- C004 S01: Verify the error message "Card declined" is shown to the customer  (tool: nothing)
- C009 S02: Set the login retry limit for <username> to 3  (tool: nothing)
- C034 S06: Upload numerous supporting documents to the claim <claimId>  (tool: nothing)
- C045 S08: Search for hotels in <city>, then reserve the cheapest room  (tool: nothing)
- C050 S09: Verify the policy holder whose renewal was postponed after the underwriter that reviewed the file requested a medical report is assigned to the agent who covers the region where the holder lives  (tool: S16)
- C080 S14: Log in as <username>	with password <password>  (tool: nothing)
- C081 S14: Verify the order<orderId> has status <status>  (tool: nothing)
- C088 S15: Set the discharge status of <patientId> to <status> with the purpose of making sure that the billing team is able to close the case  (tool: S16)
- C097 S17: Given the system is ready  (tool: nothing)
- C099 S17: Given the environment is set up properly  (tool: nothing)
- C100 S17: Given the test data is in place  (tool: nothing)
- C105 S18: Verify the courier often delivers parcels for <postcode> before noon  (tool: S05, S20)
- C118 S20: Validate the hotel search results for <city>  (tool: nothing)
- C121 S21: Verify the transfer to <targetAccount> does not fail  (tool: S10, S20)
- C122 S21: Verify uploading <documentPath> raises no error  (tool: S10, S20)
- C123 S21: The app should not crash after login  (tool: S10)
- C124 S21: Verify the import of <fileName> completes without exceptions  (tool: S10, S20)
- C127 S22: Verify the overdue amount is shown in red  (tool: nothing)
- C129 S22: Verify the clinic logo is <logoWidth> pixels wide  (tool: nothing)
- C140 S24: Sleep for <delaySeconds> seconds  (tool: nothing)
- C141 S24: Pause briefly after submitting the transfer  (tool: nothing)
- C142 S24: Wait ten seconds before refreshing the dashboard  (tool: nothing)
- C165 S28: Charge <amount> to the stored card of <customerId>  (tool: nothing)
- C166 S28: Purge the shared order queue  (tool: nothing)
- C177 S30: Evaluate the multi-stage eligibility logic for <applicantId> across income bands, household size, residency status and prior benefit history  (tool: S16)
- C199 S34: * Verify the account balance is <balance>  (tool: nothing)
- C200 S34: # Checkout scenario  (tool: nothing)
- C201 S34: Verify the delivery date of <orderId> is <>  (tool: nothing)
- C202 S34: Verify the order <orderId> is shipped"  (tool: nothing)

## Findings not in the expected set (71)

- C010 [positive] +S20: Verify the heart rate of <patientId> stays below 120
- C011 [near_miss] +S02: Verify the patient <patientId> is enrolled in the COVID-19 vaccination programme
- C020 [positive] +S20: Verify the query SELECT status FROM payments WHERE id = <paymentId> returns <status>
- C021 [positive] +S20: Verify SELECT COUNT(*) FROM appointments WHERE doctor_id = <doctorId> returns <expectedCount>
- C022 [positive] +S20: Verify SELECT p.name FROM patients p JOIN wards w ON p.ward_id = w.id WHERE w.code = <wardCode> lists <patientName>
- C027 [positive] +S18: Verify the insurance claim <claimId> is typically approved within the review window
- C033 [positive] +S20, S26: Verify the search API returns a few records for <query>
- C035 [near_miss] +S06, S20: Verify the guest summary shows how many guests confirmed for <eventId>
- C042 [near_miss] +S20: Verify the customer can modify the delivery date of <orderId>
- C047 [near_miss] +S20: Verify the profile shows the name and address of <customerId>
- C049 [positive] +S16: Verify that the refund which the customer requested after the order that was partially shipped had been cancelled is credited to the card that was originally used
- C050 [positive] +S16: Verify the policy holder whose renewal was postponed after the underwriter that reviewed the file requested a medical report is assigned to the agent who covers the region where the holder lives
- C051 [positive] +S16: Verify the parcel that the courier collected from the returns warehouse but that the dispatcher later rerouted is listed under the depot that finally received it
- C052 [positive] +S16: Confirm that the appointment which the nurse booked for the patient whose referral came from the clinic that closed is moved to the doctor who took over that clinic's caseload
- C057 [positive] +S28: Ensure the registered user <username> is not unable to reset the password
- C077 [near_miss] +S20: Verify the cafe opening hours for branch <branchId>
- C086 [positive] +S16: Verify the transfer <transferId> is recorded in the ledger so that the auditors are able to reconcile the monthly statements later on
- C087 [positive] +S16: Lock the account of <username> after <maxAttempts> failed logins because repeated attempts could indicate a brute force attack on the account
- C088 [positive] +S16: Set the discharge status of <patientId> to <status> with the purpose of making sure that the billing team is able to close the case
- C091 [positive] +S20: Verify the monthly statement generated for the premium current account of <customerId> lists every card transaction from the previous billing period grouped by merchant category with a subtotal shown beneath each category heading
- C093 [positive] +S20: Verify the boarding pass issued to <passenger> for the connecting flight shows the departure gate, boarding group, seat number, frequent flyer tier, checked baggage allowance, meal preference and the final destination airport code
- C094 [positive] +S20: Verify the audit log entry written for the role change performed by <adminId> on the account of <employeeId> records the previous role, the new role, the exact timestamp of the change and the justification supplied by the administrator
- C095 [near_miss] +S20: Verify the long-term savings account <accountId> accrues interest
- C096 [near_miss] +S20: Verify the product description of <sku> accepts up to <maxLength> characters
- C103 [positive] +S20: Verify the dashboard usually loads the latest transactions
- C104 [positive] +S20: Verify the photo sync job sometimes retries failed uploads
- C105 [positive] +S05, S20: Verify the courier often delivers parcels for <postcode> before noon
- C106 [positive] +S20: Verify the mobile app occasionally prompts <username> to rate it
- C108 [near_miss] +S20: Verify the Frequently Asked Questions page lists <question>
- C110 [positive] +S20: Verify the quarterly report for <fiscalQuarter> uses the deprecated tax rules
- C113 [near_miss] +S19: Verify the legacy gift of <donationAmount> from donor <donorId> is recorded in the estate plan
- C120 [near_miss] +S20: Check the flight <flightNumber> departs from gate <gate>
- C121 [positive] +S10, S20: Verify the transfer to <targetAccount> does not fail
- C122 [positive] +S10, S20: Verify uploading <documentPath> raises no error
- C123 [positive] +S10: The app should not crash after login
- C124 [positive] +S10, S20: Verify the import of <fileName> completes without exceptions
- C128 [positive] +S20: Verify the order summary heading uses a bold font
- C130 [positive] +S20: Verify the low balance warning has a yellow background
- C131 [near_miss] +S22: Verify the product <sku> is available in the colour <colour>
- C137 [near_miss] +S23: Verify the referral link of <username> contains <referralCode>
- C138 [near_miss] +S20: Verify the shirt <sku> has <buttonCount> buttons
- C139 [positive] +S31: Wait for a while
- C146 [positive] +S20: Verify By.id(order-total) shows <expectedTotal>
- C155 [near_miss] +S20, S26: Verify <username> can download the statement for <month> as a CSV
- C156 [near_miss] +S26: Verify the service fee of <orderId> is <fee>
- C157 [positive] +S20: Verify the third-party identity provider authenticates <username>
- C158 [positive] +S20: Confirm the reservation <bookingId> with the remote airline booking system
- C159 [positive] +S20: Wait for the upstream inventory system to confirm stock for <sku>
- C160 [positive] +S20: Verify the external courier partner accepts the shipment <shipmentId>
- C161 [near_miss] +S27: Verify the remote work allowance of <employeeId> is <allowance>
- C162 [near_miss] +S27: Verify third-party liability cover is included in policy <policyId>
- C169 [positive] +S16: Calculate the compound interest for <accountId> from the annual rate, the compounding period and the number of days since the last statement
- C170 [positive] +S16: Transform the raw sensor readings from <deviceId> into hourly averages adjusted by the calibration offset of the device
- C171 [positive] +S16: Compute the adjusted medication dose for <patientId> from body weight, kidney function score and the age-based reduction factor
- C175 [positive] +S16: Apply the advanced fraud scoring rules to <transactionId> combining velocity checks, device fingerprinting and geolocation mismatch weighting
- C176 [positive] +S16: Apply the complex pricing logic that blends seasonal demand, competitor fares and loyalty tier into a single dynamic fare for <route>
- C177 [positive] +S16: Evaluate the multi-stage eligibility logic for <applicantId> across income bands, household size, residency status and prior benefit history
- C178 [positive] +S08, S16, S29: Verify the advanced routing algorithm assigns <ticketId> to the agent with the best weighted match of skills, current workload and spoken language
- C179 [near_miss] +S20: Verify <username> can enable advanced search
- C180 [near_miss] +S20: Verify the apartment complex <complexName> lists <unitCount> units
- C185 [near_miss] +S31: Verify the repeat prescription for <patientId> is issued
- C186 [near_miss] +S31: Verify the account <accountId> is locked until <unlockDate>
- C188 [positive] +S16: Book a flight from <origin> to <destination> on <departureDate> for <adults> adults and <children> children in <cabinClass>
- C189 [positive] +S16: Create a transfer of <amount> <currency> from <sourceAccount> to <targetAccount> with reference <reference> on <transferDate>
- C190 [positive] +S16: Schedule an appointment for <patientId> with <doctorId> at <clinicId> on <date> at <time> for <reason> lasting <duration>
- C192 [near_miss] +S20: Verify the contact card shows <firstName>, <lastName>, <email>, <phone> and <city>
- C203 [near_miss] +S20: Verify the post tagged with <hashtag> appears in the search results
- C208 [clean] +S20: Verify the order <orderId> has status <expectedStatus>
- C217 [clean] +S20: Verify the user <username> has the role <role>
- C224 [clean] +S20: Verify the statement for <month> lists <transactionCount> transactions
- C234 [clean] +S20: Verify the dashboard greets <username> by first name
