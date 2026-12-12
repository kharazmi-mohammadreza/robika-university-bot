#!/usr/bin/env python3
"""
Robika University Bot - Runner script.

Usage:
    python run.py

This script loads .env, sets up logging, and starts the bot.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

# Load .env if available
env_file = Path(__file__).parent / ".env"
if env_file.exists():
    with open(env_file, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                os.environ[key.strip()] = value.strip()
                print(f"  Loaded {key}={value.strip()[:8]}...")

# Add project root to path
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from app.main import main
import asyncio

def run():
    print("="*60)
    print("Robika University Bot")
    print("Robika Robika Smart Helpdesk")
    print("="*60)
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nBot stopped by user")

if __name__ == "__main__":
    run()
