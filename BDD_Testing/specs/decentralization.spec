Decentralized Document Signing
==============================

* Ensure the signing subsystem is reachable from the orchestration cluster

Key Provisioning Across HSM Fleet
--------------------------------
tags: security,provisioning

* Call the HSM fleet manager at "https://hsm-mgr.example.local/api/v1" and check that the cluster health endpoint returns 200 OK
* Verify the key fingerprint "SHA256:ABCD1234EF..." appears in the ledger and that the verification endpoint returns the same fingerprint, then schedule an immediate re-sign of any documents currently in 'pending-sign' state older than 72 hours.
* If provisioning fails with HTTP 503 or HSM error code 0x2F, escalate to operator oncall via https://ops.example.local/alerts and attach /var/log/hsm/last-provision.log

Batch Notarization (throughput)
-------------------------------
tags: batch,performance

* For a given batch <batch> submit each row to /api/v2/notarize using API key "AK_TEST_12345" and expect an asynchronous signed token returned in the webhook payload
| DocumentID | Owner               | DocType   |
|------------|---------------------|-----------|
| doc-1001   | alice@example.com   | contract  |
| doc-1002   | bob@corp.com        | invoice   |
| doc-1003   | carol@org.net       | nda       |

* The notarization pipeline should process 1000 documents/minute under test load; any queue latency above 2.5s per item must spawn a scaling action.

Failure Recovery & Consensus Drift
---------------------------------
tags: resilience,consensus

* Simulate a network partition that isolates 3/7 validator nodes for 15 minutes and then rejoin them; verify ledger divergence is detected and the auto-reconciliation job replays missing entries to the lagging nodes
* Run the ledger-compare utility and assert the following: ledger_hash_local == ledger_hash_remote (this must be true for all nodes) — if mismatch, create a recovery job and mark affected documents as 'reconcile-required'
* Export the last 24h of signing operations to /tmp/export/sign_ops.csv and ensure no private keys are present in the export (scan for PEM headers and any token-like strings "sk_live_" or "AKIA")
