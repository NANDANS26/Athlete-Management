# Privacy & Payload Redaction Review
## Athlete Management Platform | Staging Pre-Provisioning Safety Audit

**Audit Date:** 2026-11-27T07:45:00Z  
**Inspected Code:** `backend/app/integrations/sync.py` (`SyncEngine.scrub_sensitive_payload`)

---

## 1. Structured Key Redaction Verification

`SyncEngine.scrub_sensitive_payload` recursively traverses `dict` and `list` structures and replaces values with `"[REDACTED]"` when a dictionary key's lowercase name contains any entry in `SENSITIVE_PAYLOAD_KEYS`:
```python
SENSITIVE_PAYLOAD_KEYS = {
    "access_token", "refresh_token", "token", "authorization", "bearer",
    "secret", "client_secret", "password", "email", "phone", "ssn",
    "api_key", "credential", "credentials", "id_token"
}
```

### Code Fix Applied
- Added `"credential"` (singular) to `SENSITIVE_PAYLOAD_KEYS` in `backend/app/integrations/sync.py`.
- Previously only `"credentials"` (plural) was present, causing `"credential_ref"` in nested payloads to remain unredacted (`nested_credential_redacted: false`).
- Avoided indiscriminate substrings (such as `"auth"` or `"key"` alone) that could accidentally redact legitimate athletic telemetry fields.

---

## 2. Structured-Key vs. Free-Text PII Limitations

| Payload Structure | Redaction Behavior | Limitation |
| :--- | :--- | :--- |
| **Nested Dictionaries** | Recursively traversed; matching keys redacted | Verified |
| **Arrays / Lists** | Recursively traversed; dict elements redacted | Verified |
| **Unexpected Vendor Key Names** | Keys outside `SENSITIVE_PAYLOAD_KEYS` (e.g., `athlete_handle`, `dob_raw`) are preserved | Key-based allow/blocklists cannot anticipate all arbitrary vendor schemas |
| **Free-Text Fields** | Values under non-sensitive keys (e.g., `free_text_notes: "email is a@b.com"`) are **NOT redacted** | **Comprehensive free-text PII detection is not implemented** |

---

## 3. Acceptance Matrix Classification Correction

- **Previous Defect:** `RELEASE_ACCEPTANCE_MATRIX.md` used `NOT APPLICABLE / LIMITATION` for unstructured free-text PII handling, which is outside the defined 5-status taxonomy (`PASS`, `FAIL`, `BLOCKED`, `NOT VERIFIED`, `NOT APPLICABLE`).
- **Correction:** Updated the status to **`NOT VERIFIED`** with explicit documentation that free-text PII detection is not implemented or verified.
