# SECURITY_CHECKLIST.md

## Pre-Deployment Security Checklist

- [ ] Set `RUBIKA_TOKEN` in `.env` (real Rubika bot token)
- [ ] Set `AI_API_KEY` in `.env` (OpenRouter API key)
- [ ] Set `ADMIN_IDS` in `.env` (comma-separated admin user IDs)
- [ ] Set `DATABASE_ENCRYPTION_KEY` in `.env` (optional, for encryption)
- [ ] Pin all dependencies in `requirements.txt` (e.g., `rubpy==7.3.5`)
- [ ] Add `.env` to `.gitignore`
- [ ] Review `security_audit/SECURITY_FINDINGS.md`
- [ ] Run `python3 -m compileall -q .` to verify no syntax errors
- [ ] Run `python3 -c "from app.handlers import BotHandlers"` to verify imports
- [ ] Test rate limiting: send >30 messages/min from one user
- [ ] Test group lock: add lock and verify command blocked

## Production Readiness

**Status:** READY with mitigations applied

