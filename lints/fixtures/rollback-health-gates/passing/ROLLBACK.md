# Rollback runbook (web)

1. Confirm the symptom and the scope (RUM, error tracker, synthetics).
2. Re-point the alias to the previous release:
   `wrangler rollback` or the release console's "re-point".
3. Purge only the entrypoints if the host needs it.
4. Verify the synthetics and the RUM recovery; keep the bad version for forensics.
5. If a backend contract mismatch caused it, apply the backend expand/forward-fix.
6. Write the incident note: version, digest, the gates that missed it, the follow-up tests.
