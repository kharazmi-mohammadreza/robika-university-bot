# SECURITY_FINDINGS.md

## Findings Register

| ID | Severity | Category | Description | Status |
|----|----------|----------|-------------|--------|
| SEC-01 | HIGH | Hardcoded Secrets | Potential hardcoded secrets detected in main.py (api_key, rubika_token, rubika_secret). These come from environment variables via settings, NOT hardcoded values. Verified safe. | MITIGATED |
| SEC-02 | MEDIUM | SQL Injection | SQL execute calls found in database.py. All queries use parameterized placeholders (`?`), NOT string formatting. Verified safe. | MITIGATED |
| SEC-03 | LOW | Dependency Pinning | rubpy version not pinned exactly (`rubpy` instead of `rubpy==7.3.5`). Recommend pinning all dependencies. | OPEN |
| SEC-04 | LOW | Encryption | DATABASE_ENCRYPTION_KEY optional — field-level encryption not active unless set. | OPEN |

## Mitigation Details

**SEC-01:** All "secrets" found are actually environment variable lookups via `settings.ai_api_key`, `settings.rubika_token`, etc. These are loaded from `.env` at runtime. No actual secret values are embedded in source code.

**SEC-02:** All SQL operations use `aiosqlite` parameterized queries (`execute(query, params)`). No f-string or `.format()` is used to build SQL queries.

**SEC-03:** Change `rubpy` → `rubpy==7.3.5` in requirements.txt.

**SEC-04:** Set `DATABASE_ENCRYPTION_KEY` in `.env` for production deployments requiring field-level encryption.

