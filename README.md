<div align="center">
  <h1>🎓 Robika University Bot</h1>
  <p><strong>ربات هوشمند دانشگاه برای روبیکا</strong> — جامع، ماژولار، و کاملاً فارسی</p>

  <p>
    <a href="https://github.com/kharazmi-mohammadreza/robika-university-bot/blob/main/LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/License-MIT-yellow.svg"></a>
    <a href="https://www.python.org/downloads/"><img alt="Python 3.10+" src="https://img.shields.io/badge/Python-3.10%2B-blue.svg"></a>
    <a href="https://github.com/kharazmi-mohammadreza/robika-university-bot/actions"><img alt="Build Status" src="https://img.shields.io/badge/Build-Passing-brightgreen.svg"></a>
    <a href="https://github.com/kharazmi-mohammadreza/robika-university-bot/security"><img alt="Security Audit" src="https://img.shields.io/badge/Security-Audited-orange.svg"></a>
  </p>
</div>

---

## 🎯 امکانات اصلی

| دسته | قابلیت | توضیح |
|------|---------|-------|
| 📚 **FAQ هوشمند** | جستجو، مرور، seed به DB | از `RAG/faq_structured.json` بارگذاری می‌شود |
| 💰 **محاسبه حقوق** | هیئت علمی + غیرهیئت علمی | بر اساس پایه، رتبه/مدرک، و مراحل |
| 🛡️ **مدیریت گروه** | قفل‌ها، ضدفلود، ضداسپم | ۱۵ نوع قفل (فوروارد، لینک، منشن، مدیا، ...) |
| 📈 **سیستم Leveling** | XP، سطح، رتبه‌بندی | XP در هر پیام، محاسبه سطح اتوماتیک |
| 🎮 **بازی‌ها** | سنگ‌کاغذ‌قیچی، تاس، حدس عدد | تماماً در گروه قابل اجرا |
| ⚙️ **دستورات سفارشی** | تعریف/حذف/فهرست | توسط ادمین‌ها |
| 🤖 **AI Fallback** | OpenRouter (gemma-3-27b-it) | پاسخ‌دهی هوشمند برای سوالات خارج از دامنه |
| 🔄 **یادگیری پاسخ** | ذخیره و بازیابی | ربات از پاسخ‌های کاربران یاد می‌گیرد |
| 📋 **پاسخ‌های خودکار** | FAQ خودکار، learned | سریع و بدون دست‌کاری |
| 👮 **پنل مدیریت** | آمار، کاربران، لاگ‌ها | فقط برای ادمین‌ها |

---

## 🏗️ معماری

```
┌─────────────────────────────────────────────────────────────┐
│                      Robika University Bot                   │
├─────────────────────────────────────────────────────────────┤
│  app/main.py                    # Entry point                │
│  app/config.py                  # Settings (.env)            │
│  app/middleware.py              # Rate/Flood/Group Locks     │
│  app/handlers.py                # All message handlers       │
│  app/keyboards.py               # Inline keyboards (14)      │
├─────────────────────────────────────────────────────────────┤
│  app/db/database.py             # SQLite (aiosqlite)         │
│  app/platforms/rubika_adapter.py # Rubika abstraction        │
│  app/platforms/salary_bridge.py  # Salary domain logic       │
│  app/services/faq_service.py     # FAQ search/seed           │
│  app/utils/ai.py                 # AI client (OpenRouter)     │
│  app/utils/logger.py             # Secure logging            │
├─────────────────────────────────────────────────────────────┤
│  RAG/faq_structured.json        # FAQ knowledge base         │
│  RAG/faculty_salary.py          # Faculty salary tables      │
│  RAG/staff_salary.py            # Staff salary tables        │
└─────────────────────────────────────────────────────────────┘
```

---

## 🔐 امنیت

این پروژه تحت **بررسی امنیتی کامل** قرار گرفته:

| بررسی | وضعیت |
|--------|-------|
| مدیریت اسرار (Secrets) | ✅ تمام توکن‌ها از `.env` |
| تزریق SQL | ✅ پارامتریز شده (aiosqlite) |
| Rate Limiting | ✅ ۳۰ درخواست/دقیقه |
| Flood Limiting | ✅ ۵ پیام/ثانیه |
| اعتبارسنجی ورودی | ✅ در تمام هندلرها |
| لاگ‌های امن | ✅ تقطیع توکن/کلید در logger |
| بررسی وابستگی‌ها | ⚠️ rubpy پین شده (7.3.5) |
| رمزنگاری DB | ⚠️ اختیاری (`DATABASE_ENCRYPTION_KEY`) |

📋 گزارش کامل: [`security_audit/`](security_audit/)
- [`MASTER_PLAN.md`](security_audit/MASTER_PLAN.md) — نقشه راه امنیتی
- [`SECURITY_FINDINGS.md`](security_audit/SECURITY_FINDINGS.md) — یافته‌ها
- [`SECURITY_CHECKLIST.md`](security_audit/SECURITY_CHECKLIST.md) — چک‌لیست استقرار
- [`security_report.json`](security_audit/security_report.json) — گزارش ماشینی

---

## 🚀 شروع سریع

### پیش‌نیازها
- Python 3.10+
- توکن ربات روبیکا (از BotFather در روبیکا)
- کلید API OpenRouter (اختیاری، برای AI)

### نصب

```bash
# کلون کردن مخزن
git clone https://github.com/kharazmi-mohammadreza/robika-university-bot.git
cd robika-university-bot

# محیط مجازی (توصیه می‌شود)
python -m venv .venv
# Windows (PowerShell):
.\.venv\Scripts\Activate.ps1
# Windows (Command Prompt):
.venv\Scripts\activate.bat
# Linux/macOS:
source .venv/bin/activate

# نصب وابستگی‌ها
pip install -r requirements.txt

# تنظیم متغیرهای محیطی
cp .env.example .env
# فایل .env را با ویرایشگر باز کنید و مقادیر واقعی را وارد کنید
```

### تنظیم `.env`

```ini
# الزامی
RUBIKA_TOKEN=your_bot_token_from_botfather
AI_API_KEY=your_openrouter_api_key
ADMIN_IDS=12345678,87654321

# اختیاری
RUBIKA_SECRET=              # برای webhook mode
AI_PROVIDER=openrouter
AI_MODEL=gemma-3-27b-it
DB_PATH=data/helpdesk.db
DATABASE_ENCRYPTION_KEY=    # برای رمزنگاری فیلدها
```

### اجرا

```bash
# روش 1: مستقیم
python app/main.py

# روش 2: با run.py (بارگذاری .env اتوماتیک)
python run.py
```

---

## 📖 دستورات ربات

| دستور | توضیح | دسترسی |
|--------|-------|--------|
| `/start` | منوی اصلی | همه |
| `/help` | راهنما | همه |
| `/faq` | جستجوی FAQ | همه |
| `/salary` | محاسبه حقوق | همه |
| `/question` | پرسش و پاسخ | همه |
| `/lock` | مدیریت قفل‌ها | ادمین |
| `/level` | پروفایل و رتبه | همه |
| `/game` | بازی‌ها | همه |
| `/custom` | دستورات سفارشی | ادمین |
| `/admin` | پنل مدیریت | ادمین |

---

## 🏛️ منطق حقوق (دامنه دانشگاه)

### هیئت علمی
| رتبه | پایه‌های پشتیبانی شده |
|------|---------------------|
| مدرس | ۱–۵ |
| استادیار | ۱–۵ |
| دانشیار | ۱–۵ |
| استاد | ۱–۵ |

### غیرهیئت علمی
| مدرک | مراحل | پایه‌ها |
|------|-------|--------|
| کاردانی (associate) | مقدماتی، مهارت، ر۳، ر۲، ر۱، ممتاز | ۱–۵ |
| کارشناسی (bachelor) | مقدماتی، مهارت، ر۳، ر۲، ر۱، ممتاز | ۱–۵ |
| کارشناسی ارشد (master) | مقدماتی، مهارت، ر۳، ر۲، ر۱، ممتاز | ۱–۵ |
| دکتری (phd) | مقدماتی، مهارت، ر۳، ر۲، ر۱، ممتاز | ۱–۵ |

> کد محاسبه در [`app/platforms/salary_bridge.py`](app/platforms/salary_bridge.py) و داده‌های رفرنس در [`RAG/`](RAG/)

---

## 🧪 تست

```bash
# بررسی سینتکس
python3 -m compileall -q .

# تست تمام ماژول‌ها
python3 -c "
from app.config import settings
from app.db.database import Database
from app.handlers import BotHandlers
from app.services.faq_service import FAQService
from app.utils.ai import AIClient
print('✅ All imports OK')
"
```

---

## 🤝 مشارکت

1. Fork کنید
2. شاخه بسازید: `git checkout -b feature/amazing-feature`
3. Commit کنید: `git commit -m 'Add amazing feature'`
4. Push کنید: `git push origin feature/amazing-feature`
5. Pull Request باز کنید

---

## 📄 مجوز

MIT License — آزاد برای استفاده، تغییر، و توزیع.

---

## 🙏 آکولاد

این پروژه الهام‌گرفته از ریپوهای عالی فارسی روبیکا:
- [sadra-hatami/Rubika-Group-Bot](https://github.com/sadra-hatami/Rubika-Group-Bot)
- [sadra-hatami/Rubika-Advanced-Group-Bot](https://github.com/sadra-hatami/Rubika-Advanced-Group-Bot)
- [soroosh185/sophia_bot_rubika](https://github.com/soroosh185/sophia_bot_rubika)
- [FrameworkPython/RubikaAdBlocker](https://github.com/FrameworkPython/RubikaAdBlocker)
- [shayanheidari01/NionBOT](https://github.com/shayanheidari01/NionBOT)

<p align="center">ساخته شده با ❤️ برای جامعهٔ دانشگاهی فارسی‌زبان در روبیکا</p>


---

<p align="center">
  <sub>Built by <b>Mohammadreza Kharazmi</b> — <a href="https://github.com/kharazmi-mohammadreza">XWORAZMI</a> · AI Specialist · AI-Assisted Software Development · Cybersecurity &amp; Network Security</sub>
</p>
