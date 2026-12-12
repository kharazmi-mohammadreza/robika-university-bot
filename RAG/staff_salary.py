"""
staff_salary.py
===============
موتور محاسبه حقوق «اعضای غیرهیات علمی (کارکنان)» + هندلر آماده‌ی aiogram 3

منبع: فایل «جداول محاسبه حقوق اعضای غیرهیات علمی.xls»
      (آیین‌نامه استخدامی اعضای غیرهیات علمی — بخشنامه ۲۷۳۲۹۸/۱۵ مورخ ۹۰/۱۲/۲۷)

فرمول‌ها (دقیقاً مطابق اکسل):
    ضرب پایه در ضریب مدرک = پایه × ضریب_مدرک
    مجموع                 = عدد_مبنا + (پایه × ضریب_مدرک)
    حقوق رتبه و پایه      = ضریب_حقوقی × مجموع
    فوق‌العاده‌ها          = حقوق رتبه و پایه × ضریب_فوق‌العاده‌ها
    حقوق و مزایا          = حقوق رتبه و پایه + فوق‌العاده‌ها

دیپلم و زیردیپلم:
    همان محاسبه‌ی «کاردانی» است (تا ۱۲ سال: کاردانی مقدماتی، بیشتر از ۱۲ سال:
    کاردانی مهارتی) که حقوق و فوق‌العاده‌ی آن ۹۰٪ (دیپلم) یا ۸۰٪ (زیردیپلم) می‌شود.

⚠️ نکته‌ی بسیار مهم: ضریب حقوقی در فایل اکسل مربوط به سال ۱۳۹۰ و برابر ۷۰۰ ریال است.
   برای سال جاری مقدار SALARY_COEFFICIENT (و در صورت تغییر جداول، اعداد مبنا) را
   در بخش «تنظیمات» همین فایل به‌روز کنید. مقدار پیش‌فرض عیناً مطابق اکسل است.

همه‌ی مبالغ به «ریال» هستند.

------------------------------------------------------------------
نحوه‌ی اتصال به ربات (aiogram 3):

    from staff_salary import router as staff_router
    dp.include_router(staff_router)

    # دستور آماده:  /staff_salary
    # برای دکمه‌ی منوی خودتان، callback_data را این بگذارید:  "stfsal:start:"
    # یا از کد خودتان:  await staff_salary.start_flow(message, state)

استفاده‌ی مستقیم از موتور (بدون ربات):

    from staff_salary import calculate_staff_salary
    r = calculate_staff_salary("کارشناسی ارشد", "رتبه 2", paye=20)
    r = calculate_staff_salary("دیپلم", paye=15)        # دیپلم/زیردیپلم مرحله ندارند
    print(r.total, r.as_dict())
------------------------------------------------------------------
"""
from __future__ import annotations

import contextlib
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from typing import Dict, Optional, Tuple

from aiogram import F, Router
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command
from aiogram.filters.callback_data import CallbackData
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder

# =============================================================================
# ۱) تنظیمات و جداول  (فقط همین بخش را ویرایش کنید)
# =============================================================================

#: ضریب حقوقی سال جاری (از اکسل I25)
SALARY_COEFFICIENT = Decimal("6954")

#: ضریب آئین‌نامه (از اکسل H25)
AIN_NAME_COEFFICIENT = Decimal("3000")

#: ترمیم حقوق = ضریب آئین‌نامه × ضریب حقوقی (از اکسل G25)
TARMIN = AIN_NAME_COEFFICIENT * SALARY_COEFFICIENT  # 20,862,000

_D = Decimal

#: ضریب پایه (مشترک در فرمول رتبه پایه — از اکسل H39)
PAYE_COEFFICIENT = _D(75)


@dataclass(frozen=True)
class Stage:
    key: str
    label: str
    base_number: Decimal       # عدد مبنا (ستون D)
    allowance_ratio: Decimal   # ضریب فوق‌العاده‌ها (ستون H)
    min_paye: int              # کمترین پایه‌ی مجاز در این مرحله
    max_paye: int              # بیشترین پایه‌ی مجاز


@dataclass(frozen=True)
class Degree:
    key: str
    label: str
    degree_coefficient: Decimal        # ضریب مدرک تحصیلی (ستون B)
    stages: Tuple[Stage, ...]


# هر مدرک: مقدماتی / مهارتی / رتبه ۳ / رتبه ۲ / رتبه ۱ / ممتاز  (۶ مرحله مطابق اکسل جدید)
DEGREES: Tuple[Degree, ...] = (
    Degree("associate", "کاردانی", _D(50), (
        Stage("intro", "مقدماتی", _D(4950), _D("1.7"), 0, 50),
        Stage("skill", "مهارتی", _D(5100), _D("1.8"), 0, 50),
        Stage("r3", "رتبه ۳", _D(5250), _D("1.9"), 0, 50),
        Stage("r2", "رتبه ۲", _D(5400), _D("2.05"), 0, 50),
        Stage("r1", "رتبه ۱", _D(5550), _D("2.2"), 0, 50),
        Stage("excellent", "ممتاز", _D(5700), _D("2.35"), 0, 50),
    )),
    Degree("bachelor", "کارشناسی", _D(90), (
        Stage("intro", "مقدماتی", _D(6300), _D("1.7"), 0, 50),
        Stage("skill", "مهارتی", _D(6450), _D("1.8"), 0, 50),
        Stage("r3", "رتبه ۳", _D(6600), _D("1.9"), 0, 50),
        Stage("r2", "رتبه ۲", _D(6750), _D("2.05"), 0, 50),
        Stage("r1", "رتبه ۱", _D(6900), _D("2.2"), 0, 50),
        Stage("excellent", "ممتاز", _D(7050), _D("2.35"), 0, 50),
    )),
    Degree("master", "کارشناسی ارشد", _D(105), (
        Stage("intro", "مقدماتی", _D(7050), _D("1.7"), 0, 50),
        Stage("skill", "مهارتی", _D(7200), _D("1.8"), 0, 50),
        Stage("r3", "رتبه ۳", _D(7350), _D("1.9"), 0, 50),
        Stage("r2", "رتبه ۲", _D(7500), _D("2.05"), 0, 50),
        Stage("r1", "رتبه ۱", _D(7650), _D("2.2"), 0, 50),
        Stage("excellent", "ممتاز", _D(7800), _D("2.35"), 0, 50),
    )),
    Degree("phd", "دکتری", _D(120), (
        Stage("intro", "مقدماتی", _D(7650), _D("1.7"), 0, 50),
        Stage("skill", "مهارتی", _D(7800), _D("1.8"), 0, 50),
        Stage("r3", "رتبه ۳", _D(7950), _D("1.9"), 0, 50),
        Stage("r2", "رتبه ۲", _D(8100), _D("2.05"), 0, 50),
        Stage("r1", "رتبه ۱", _D(8250), _D("2.2"), 0, 50),
        Stage("excellent", "ممتاز", _D(8400), _D("2.35"), 0, 50),
    )),
)


@dataclass(frozen=True)
class SubDiplomaDegree:
    """دیپلم / زیردیپلم: درصدی از حقوق و فوق‌العاده‌ی «کاردانی»."""
    key: str
    label: str
    percent: Decimal        # ۰٫۹ یا ۰٫۸
    min_paye: int = 1
    max_paye: int = 30
    split_paye: int = 12    # تا این پایه: کاردانی مقدماتی؛ بعد از آن: کاردانی مهارتی


SUB_DIPLOMA_DEGREES: Tuple[SubDiplomaDegree, ...] = (
    SubDiplomaDegree("diploma", "دیپلم", _D("0.9"), min_paye=0, max_paye=50, split_paye=12),
    SubDiplomaDegree("below_diploma", "زیردیپلم", _D("0.8"), min_paye=0, max_paye=50, split_paye=12),
)

_DEGREES_BY_KEY: Dict[str, object] = {d.key: d for d in DEGREES}
_DEGREES_BY_KEY.update({d.key: d for d in SUB_DIPLOMA_DEGREES})


# =============================================================================
# ۲) ابزارهای کمکی
# =============================================================================

_FA_DIGITS = "۰۱۲۳۴۵۶۷۸۹"
_AR_DIGITS = "٠١٢٣٤٥٦٧٨٩"
_TO_EN = {ord(c): str(i) for i, c in enumerate(_FA_DIGITS)}
_TO_EN.update({ord(c): str(i) for i, c in enumerate(_AR_DIGITS)})
_TO_FA = {ord(str(i)): c for i, c in enumerate(_FA_DIGITS)}


def to_english_digits(text: str) -> str:
    return text.translate(_TO_EN)


def to_persian_digits(text: str) -> str:
    return text.translate(_TO_FA)


def _norm(text: str) -> str:
    """نرمال‌سازی برای جستجو: ي/ك عربی، ارقام، نیم‌فاصله، فاصله، حروف کوچک."""
    t = to_english_digits(text)
    return (
        t.replace("ي", "ی").replace("ك", "ک").replace("\u200c", "").replace(" ", "").strip().lower()
    )


def _round(value: Decimal) -> int:
    return int(value.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def format_amount(value: Decimal) -> str:
    """۱۲٬۳۴۵٬۶۷۸ — گردشده به ریال، ارقام فارسی."""
    return to_persian_digits(f"{_round(value):,}").replace(",", "٬")


def _fa(n: int) -> str:
    return to_persian_digits(str(n))


# =============================================================================
# ۳) موتور محاسبه (مستقل از تلگرام)
# =============================================================================

@dataclass(frozen=True)
class StaffSalaryResult:
    degree_label: str
    stage_label: str                 # برای دیپلم/زیردیپلم: «تا ۱۲ سال» یا «بیش از ۱۲ سال»
    paye: int
    salary_coefficient: Decimal
    degree_coefficient: Decimal      # ضریب مدرک
    base_number: Decimal             # عدد مبنای مرحله
    paye_points: Decimal             # پایه × عدد مبنای مرحله
    total_points: Decimal            # ضریب مدرک + پایه × عدد مبنای مرحله
    allowance_ratio: Decimal         # ضریب فوق‌العاده‌ها
    percent: Decimal                 # ۱ برای کاردانی تا دکتری؛ ۰٫۹ دیپلم؛ ۰٫۸ زیردیپلم
    rank_base: Decimal               # رتبه پایه (حقوق رتبه و پایه)
    allowances: Decimal              # فوق‌العاده‌ها (شغل، جذب، ویژه)
    tarmin: Decimal                  # ترمیم حقوق
    total: Decimal                   # حقوق و مزایا (رتبه پایه + فوق‌العاده‌ها + ترمیم)

    def as_dict(self) -> Dict[str, object]:
        return {
            "degree": self.degree_label,
            "stage": self.stage_label,
            "paye": self.paye,
            "salary_coefficient": float(self.salary_coefficient),
            "percent": float(self.percent),
            "rank_base": _round(self.rank_base),
            "allowances": _round(self.allowances),
            "tarmin": _round(self.tarmin),
            "total": _round(self.total),
        }


def get_degree(degree: str):
    """مدرک را با کلید انگلیسی یا نام فارسی پیدا می‌کند (Degree یا SubDiplomaDegree)."""
    if degree in _DEGREES_BY_KEY:
        return _DEGREES_BY_KEY[degree]
    wanted = _norm(degree)
    for d in (*DEGREES, *SUB_DIPLOMA_DEGREES):
        if _norm(d.label) == wanted:
            return d
    raise ValueError(f"مدرک تحصیلی نامعتبر: {degree!r}")


def get_stage(degree: Degree, stage: str) -> Stage:
    """مرحله را با کلید («r2») یا نام («رتبه 2» / «رتبه ۲» / «مهارتی») پیدا می‌کند."""
    wanted = _norm(stage)
    for s in degree.stages:
        if s.key == stage or _norm(s.label) == wanted:
            return s
    valid = "، ".join(s.label for s in degree.stages)
    raise ValueError(f"مرحله‌ی «{stage}» برای {degree.label} وجود ندارد. مراحل مجاز: {valid}")


def paye_range(degree, stage: Optional[str] = None) -> Tuple[int, int]:
    """بازه‌ی مجاز پایه برای مدرک/مرحله‌ی داده‌شده."""
    d = get_degree(degree) if isinstance(degree, str) else degree
    if isinstance(d, SubDiplomaDegree):
        return d.min_paye, d.max_paye
    if stage is None:
        raise ValueError("برای این مدرک باید مرحله (مقدماتی/مهارتی/رتبه) مشخص شود")
    s = get_stage(d, stage)
    return s.min_paye, s.max_paye


def _core(coef: Decimal, degree_coef: Decimal, base_number: Decimal,
          allowance_ratio: Decimal, paye: int) -> Tuple[Decimal, Decimal, Decimal, Decimal, Decimal, Decimal]:
    # فرمول اصلاح‌شده اکسل: رتبه_پایه = coef * (عدد_مبنای_مرحله + paye * 75)
    # degree_coef دیگر در فرمول رتبه پایه استفاده نمی‌شود (نگه داشته شده برای سازگاری)
    paye_points = Decimal(paye) * PAYE_COEFFICIENT
    total_points = base_number + paye_points
    rank_base = coef * total_points
    allowances = rank_base * allowance_ratio
    tarmin = TARMIN
    return paye_points, total_points, rank_base, allowances, tarmin, rank_base + allowances + tarmin


def calculate_staff_salary(
    degree: str,
    stage: Optional[str] = None,
    paye: int = 1,
    *,
    salary_coefficient: Optional[Decimal] = None,
) -> StaffSalaryResult:
    """
    حقوق و مزایای عضو غیرهیات علمی را حساب می‌کند.

    degree : «کاردانی» | «کارشناسی» | «کارشناسی ارشد» | «دکتری» | «دیپلم» | «زیردیپلم»
             (یا کلیدهای انگلیسی: associate, bachelor, master, phd, diploma, below_diploma)
    stage  : «مقدماتی» | «مهارتی» | «رتبه ۳» | «رتبه ۲» | «رتبه ۱»  (برای دیپلم/زیردیپلم لازم نیست)
    paye   : پایه = سنوات خدمت قابل قبول (عدد صحیح)
    salary_coefficient : override موقت ضریب حقوقی
    """
    if isinstance(paye, bool) or not isinstance(paye, int):
        raise ValueError("پایه باید عدد صحیح باشد")
    coef = Decimal(salary_coefficient) if salary_coefficient is not None else SALARY_COEFFICIENT
    d = get_degree(degree)

    # ---------- دیپلم / زیردیپلم ----------
    if isinstance(d, SubDiplomaDegree):
        if not d.min_paye <= paye <= d.max_paye:
            raise ValueError(f"پایه برای {d.label} باید بین {d.min_paye} تا {d.max_paye} باشد")
        # تا ۱۲ سال: پارامترهای کاردانی مقدماتی ؛ بیشتر: کاردانی مهارتی
        assoc = _DEGREES_BY_KEY["associate"]
        src = assoc.stages[0] if paye <= d.split_paye else assoc.stages[1]
        pp, tp, rank_base, allow, tarmin_pct, _ = _core(coef, assoc.degree_coefficient, src.base_number,
                                                       src.allowance_ratio, paye)
        base_p = rank_base * d.percent
        allow_p = allow * d.percent
        tarmin_p = tarmin_pct * d.percent
        stage_label = f"تا {_fa(d.split_paye)} سال سابقه" if paye <= d.split_paye \
            else f"بیش از {_fa(d.split_paye)} سال سابقه"
        return StaffSalaryResult(d.label, stage_label, paye, coef, assoc.degree_coefficient,
                                 src.base_number, pp, tp, src.allowance_ratio, d.percent,
                                 base_p, allow_p, tarmin_p, base_p + allow_p + tarmin_p)

    # ---------- کاردانی تا دکتری ----------
    if stage is None:
        raise ValueError(f"برای {d.label} باید مرحله (مقدماتی/مهارتی/رتبه) مشخص شود")
    s = get_stage(d, stage)
    if not s.min_paye <= paye <= s.max_paye:
        raise ValueError(
            f"پایه برای {d.label} - {s.label} باید بین {s.min_paye} تا {s.max_paye} باشد"
        )
    pp, tp, rank_base, allow, tarmin_pct, total = _core(coef, d.degree_coefficient, s.base_number,
                                                       s.allowance_ratio, paye)
    return StaffSalaryResult(d.label, s.label, paye, coef, d.degree_coefficient, s.base_number,
                             pp, tp, s.allowance_ratio, Decimal(1),
                             rank_base, allow, tarmin_pct, total)


# =============================================================================
# ۴) قالب پیام
# =============================================================================

def format_result_message(res: StaffSalaryResult) -> str:
    pct = ""
    if res.percent != 1:
        pct = f"▫️ درصد اعمال‌شده: {to_persian_digits(str(int(res.percent * 100)))}٪ کاردانی\n"
    return (
        "📊 <b>محاسبه حقوق عضو غیرهیات علمی</b>\n"
        "━━━━━━━━━━━━━━━\n"
        f"🎓 مدرک: <b>{res.degree_label}</b>\n"
        f"🏷 مرحله: <b>{res.stage_label}</b>\n"
        f"📈 پایه: <b>{_fa(res.paye)}</b>\n"
        f"🔢 ضریب حقوقی: {to_persian_digits(format(res.salary_coefficient.normalize(), 'f'))}\n"
        f"{pct}"
        "━━━━━━━━━━━━━━━\n"
        f"▫️ حقوق رتبه و پایه: {format_amount(res.rank_base)}\n"
        f"▫️ فوق‌العاده‌ها (شغل، جذب، ویژه): {format_amount(res.allowances)}\n"
        f"▫️ ترمیم حقوق: {format_amount(res.tarmin)}\n"
        "━━━━━━━━━━━━━━━\n"
        f"💰 <b>حقوق و مزایا: {format_amount(res.total)} ریال</b>\n"
        f"(معادل {format_amount(res.total / 10)} تومان)"
    )


# =============================================================================
# ۵) هندلرهای aiogram 3
# =============================================================================

router = Router(name="staff_salary")


class StaffStates(StatesGroup):
    choosing_degree = State()
    choosing_stage = State()
    entering_paye = State()


class StaffCB(CallbackData, prefix="stfsal"):
    action: str        # start | degree | stage
    value: str = ""


def _degree_keyboard() -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    for d in (*DEGREES, *SUB_DIPLOMA_DEGREES):
        kb.button(text=d.label, callback_data=StaffCB(action="degree", value=d.key))
    kb.adjust(2)
    return kb.as_markup()


def _stage_keyboard(degree: Degree) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    for s in degree.stages:
        kb.button(text=s.label, callback_data=StaffCB(action="stage", value=s.key))
    kb.adjust(2)
    return kb.as_markup()


def _again_keyboard() -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="🔄 محاسبه‌ی مجدد", callback_data=StaffCB(action="start"))
    kb.button(text="🏠 بازگشت به منوی اصلی", callback_data="main_menu_back")
    kb.adjust(1)
    return kb.as_markup()


async def start_flow(message: Message, state: FSMContext) -> None:
    """نقطه‌ی ورود: از هر جای ربات خودتان می‌توانید صدا بزنید."""
    await state.clear()
    await state.set_state(StaffStates.choosing_degree)
    await message.answer("🎓 مدرک تحصیلی را انتخاب کنید:", reply_markup=_degree_keyboard())


async def _drop_keyboard(call: CallbackQuery) -> None:
    if call.message is not None:
        with contextlib.suppress(TelegramBadRequest):
            await call.message.edit_reply_markup(reply_markup=None)


async def _ask_paye(target: Message, state: FSMContext, intro: str, lo: int, hi: int) -> None:
    await state.set_state(StaffStates.entering_paye)
    await target.answer(
        f"{intro}\n\n📈 پایه (سنوات خدمت قابل قبول) را به عدد وارد کنید "
        f"({_fa(lo)} تا {_fa(hi)}).\nبرای انصراف: /cancel",
        parse_mode=ParseMode.HTML,
    )


@router.message(Command("staff_salary"))
async def cmd_staff_salary(message: Message, state: FSMContext) -> None:
    await start_flow(message, state)


@router.callback_query(StaffCB.filter(F.action == "start"))
async def cb_start(call: CallbackQuery, state: FSMContext) -> None:
    await call.answer()
    await _drop_keyboard(call)
    if call.message is not None:
        await start_flow(call.message, state)


@router.callback_query(StaffCB.filter(F.action == "degree"), StaffStates.choosing_degree)
async def cb_degree(call: CallbackQuery, callback_data: StaffCB, state: FSMContext) -> None:
    await call.answer()
    if call.message is None:
        return
    try:
        d = get_degree(callback_data.value)
    except ValueError:
        return
    await _drop_keyboard(call)
    await state.update_data(degree_key=d.key, stage_key=None)

    if isinstance(d, SubDiplomaDegree):  # دیپلم/زیردیپلم: مرحله ندارد
        await _ask_paye(
            call.message, state, f"✅ مدرک: <b>{d.label}</b>", d.min_paye, d.max_paye
        )
        return
    await state.set_state(StaffStates.choosing_stage)
    await call.message.answer(
        f"✅ مدرک: <b>{d.label}</b>\n\n🏷 مرحله / رتبه را انتخاب کنید:",
        parse_mode=ParseMode.HTML,
        reply_markup=_stage_keyboard(d),
    )


@router.callback_query(StaffCB.filter(F.action == "stage"), StaffStates.choosing_stage)
async def cb_stage(call: CallbackQuery, callback_data: StaffCB, state: FSMContext) -> None:
    await call.answer()
    if call.message is None:
        return
    data = await state.get_data()
    try:
        d = get_degree(data["degree_key"])
        s = get_stage(d, callback_data.value)
    except (KeyError, ValueError):
        return
    await _drop_keyboard(call)
    await state.update_data(stage_key=s.key)
    await _ask_paye(
        call.message, state,
        f"✅ مدرک: <b>{d.label}</b> — مرحله: <b>{s.label}</b>", s.min_paye, s.max_paye,
    )


@router.message(StaffStates.entering_paye, F.text)
async def msg_paye(message: Message, state: FSMContext) -> None:
    text = to_english_digits((message.text or "").strip())
    if text.startswith("/"):
        if text.split()[0].split("@")[0] == "/cancel":
            await state.clear()
            await message.answer("❌ محاسبه لغو شد.")
        else:
            await message.answer("ابتدا پایه را وارد کنید یا /cancel بزنید.")
        return

    data = await state.get_data()
    degree_key, stage_key = data.get("degree_key"), data.get("stage_key")
    if not degree_key:
        await start_flow(message, state)
        return

    lo, hi = paye_range(degree_key, stage_key)
    if not text.isdigit():
        await message.answer(f"⚠️ لطفاً یک عدد صحیح بین {_fa(lo)} تا {_fa(hi)} وارد کنید.")
        return
    paye = int(text)
    if not lo <= paye <= hi:
        await message.answer(f"⚠️ پایه برای این مرحله باید بین {_fa(lo)} تا {_fa(hi)} باشد.")
        return

    res = calculate_staff_salary(degree_key, stage_key, paye)
    await state.clear()
    await message.answer(
        format_result_message(res), parse_mode=ParseMode.HTML, reply_markup=_again_keyboard()
    )


@router.message(Command("cancel"), StaffStates.choosing_degree)
@router.message(Command("cancel"), StaffStates.choosing_stage)
async def cmd_cancel(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer("❌ محاسبه لغو شد.")


# =============================================================================
# تست سریع بدون ربات:  python staff_salary.py
# =============================================================================
if __name__ == "__main__":
    for deg, stg, p in [("کاردانی", "مقدماتی", 1), ("کارشناسی", "رتبه 2", 20),
                        ("دکتری", "رتبه 1", 30), ("دیپلم", None, 15), ("زیردیپلم", None, 5)]:
        r = calculate_staff_salary(deg, stg, p)
        print(f"{deg:<14}{(stg or '-'):<10}پایه {p:>2}  حقوق و مزایا = {_round(r.total):>12,}")
