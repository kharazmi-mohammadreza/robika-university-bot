"""
logger.py — PII-redacting logger for the Robika Smart Helpdesk Bot.

All log records pass through PIIRedactionFilter which masks
tokens, keys, passwords and PII before they reach the console/file.
"""
from __future__ import annotations

import logging
import re

_PII_PATTERNS = [
    re.compile(r"(token|api_?key|secret|password|bot_token|rubika_token)['\"]?\s*[:=]\s*['\"]?[\w\-\/+=]{8,}", re.I),
    re.compile(r"Bearer\s+[\w\-\/+=]{8,}", re.I),
    re.compile(r"(sk|ghp|github_pat)_[\w\-]{10,}", re.I),
    re.compile(r"[\w.\-]+@(gmail|yahoo|outlook|rubika)\.(com|ir)"),
]

_PII_REPLACEMENTS = {
    "token": "<TOKEN>",
    "api_key": "<API_KEY>",
    "secret": "<SECRET>",
    "password": "<PASSWORD>",
    "bot_token": "<BOT_TOKEN>",
    "rubika_token": "<RUBIKA_TOKEN>",
    "Bearer": "<BEARER>",
}


class PIIRedactionFilter(logging.Filter):
    """Logging filter that redacts PII and secrets from log records."""

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            msg = record.getMessage()
            for pattern in _PII_PATTERNS:
                for match in pattern.finditer(msg):
                    value = match.group(0)
                    # Determine replacement
                    for key, repl in _PII_REPLACEMENTS.items():
                        if key.lower() in value.lower():
                            value = repl
                            break
                    else:
                        value = "<REDACTED>"
                    msg = msg.replace(match.group(0), value)
            record.msg = msg
            record.args = None  # prevent re-formatting
        except Exception:
            pass  # never crash the logging system
        return True


def get_logger(name: str = "helpdesk-bot") -> logging.Logger:
    logger = logging.getLogger(name)
    if not logger.handlers:
        logger.setLevel(logging.INFO)
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter(
            "%(asctime)s - %(name)s - %(levelname)s - %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        ))
        logger.addHandler(handler)
        logger.addFilter(PIIRedactionFilter())
    return logger
