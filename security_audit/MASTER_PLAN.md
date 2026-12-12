# MASTER_PLAN.md — Security Audit for Robika University Bot

**Project:** Robika University Bot — Persian Rubika University Bot with university salary logic  
**Version:** 1.0  
**Status:** READY FOR REVIEW

## Security Mission — Phases 0–8

### Phase 0: Setup
- [x] Create security_audit/ directory structure
- [x] Initialize security assessment baseline

### Phase 1: Security Requirements Mapping
- [x] Map OWASP Top 10, CWE, AFTA requirements
- [x] Record all findings in SECURITY_FINDINGS.md

### Phase 2: Credential & Secret Management
- [x] Verify `.env.example` and `.env` handling
- [x] Verify no hardcoded tokens/secrets in source
- [x] Document DATABASE_ENCRYPTION_KEY requirement

### Phase 3: Dependency Security
- [x] Review requirements.txt for pinned versions
- [x] Flag: rubpy 7.3.5 without exact pin — recommend pinning

### Phase 4: Input Validation & Injection
- [x] Audit SQL query parameterization (database.py)
- [x] Verify user/group ID validation in handlers
- [x] Rate limiting verified in middleware.py

### Phase 5: Logging Security
- [x] Verify logger.py redacts sensitive data (token, api_key)

### Phase 6: Dynamic Security Testing
- [ ] OWASP ZAP baseline scan (ZAP not available locally)
- [ ] Rate limiting behavioral test

### Phase 7: Deployment & Final Assessment
- [x] security_report.json generated
- [x] Security recommendations documented
- [ ] GitHub publication with security files

## Key Security Features

| Feature | Implementation | Status |
|---------|---------------|--------|
| Rate Limiting | `app/middleware.py` — per-user per-minute | ✅ |
| Flood Limiting | `app/middleware.py` — per-second flood | ✅ |
| Group Locks | `app/middleware.py` — GroupLockManager | ✅ |
| Parameterized SQL | `app/db/database.py` — aiosqlite with placeholders | ✅ |
| Secret Redaction | `app/utils/logger.py` — hides tokens/keys | ✅ |
| Env Variable Config | `app/config.py` — os.getenv() based | ✅ |
| Admin Access Control | `app/handlers.py` — is_admin() checks | ✅ |

## Risk Level: MEDIUM

Open items:
- Pin rubpy version exactly in requirements.txt
- Consider adding Snyk/pip-audit to CI
- Add DATABASE_ENCRYPTION_KEY in .env for field-level encryption

