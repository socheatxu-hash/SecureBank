# Student lab: SecureBank incident and secure coding

**Duration:** 2–3 hours. **Environment:** instructor's isolated local lab. Do not use real accounts or third-party banking apps. All figures are fictional whole Khmer riel (KHR).

## Part A — APK analysis (20 marks)
Using JADX or APKTool on the instructor-built APK, document:
1. Application ID, minimum supported SDK, network permission and allowed server hostname.
2. List the APIs found in application code. Group them by authentication, account, transfer, withdrawal and evidence.
3. Draw the mobile client → API → ledger and virtual ATM workflow.
4. Identify how the client represents transaction amounts and where server-side validation should occur.

## Part B — Functional workflow (20 marks)
1. Sign in to Sok Dara, record opening balance and transfer 200,000 KHR to Chan Sophea using review and confirmation.
2. Verify Sok Dara and Chan Sophea individually; demonstrate the sum of their balances is constant after the transfer.
3. Reserve 80,000 KHR with Sok Dara for a virtual ATM withdrawal. Record the reservation reference and balance.
4. Redeem the voucher once in the virtual ATM. Verify the receipt. Explain why this is not a second debit to the customer's balance.
5. Compare a cancelled unused voucher with a dispensed voucher; explain why the state changes must be different.

## Part C — Incident investigation (30 marks)
Read only the synthetic archive `fixtures/incident.json` (also exposed in the app's evidence screen). Build a chronological timeline with event references, state and accounting effects.
1. Compute the total balance at opening and closing, including cash escrow and dispensed pockets.
2. Find the first event that violates conservation. Give the event ID and amount.
3. Identify the missing accounting entry.
4. Determine how much simulated value was ultimately dispensed and explain why success at login and authorization is insufficient evidence of correct settlement.
5. Run the offline reconciler; compare its output with your manual calculation and explain any discrepancy.
6. Write a short incident conclusion: symptom, underlying invariant violated, financial impact, missing evidence/uncertainty and corrective control. Do not infer a specific trigger or perpetrator where the archive lacks evidence.

## Part D — Secure coding and regression tests (30 marks)
Inspect `backend/bank.py` and `backend/db.py` only after the APK analysis.
1. Identify the functions responsible for immutable review, ownership, expiry, PIN confirmation and ledger posting.
2. Explain why amount and recipient are obtained from the server review instead of being accepted again at confirmation.
3. Explain the database serialization and rollback guarantees and the scaling downside of a global mutex.
4. Run the supplied test suite and report outcomes. Identify which tests validate authorization, replay safety, concurrency and atomicity.
5. Add a new regression test for one boundary condition (e.g. cancellation after dispense, expired session, invalid recipient, or concurrent reservation). Explain the expected invariant.
6. Propose two controls appropriate for a production system that this lab omits.

Submit: APK analysis notes, workflow diagram, transaction/incident timeline, screenshots of ordinary training operations, reconciliation results, security test output, and your additional test. Do not include session tokens, PINs or voucher codes in screenshots.

## Optional API integrity exercise — no settlement
Use the transfer review screen's **Check review (dry run)** button with a normal fictional review. Observe the server-side comparison status and verify that the account balances remain the same. In the controlled class, compare a mismatched review record with a matching one, and explain why the recipient and amount must be bound to the review. A mismatched record results in REVIEW_MISMATCH_REJECTED; no ledger mutation or ATM voucher is created. The live confirmation endpoint remains separate and uses only the stored review details. Run the three training-review regression tests and explain their expected outcomes.
