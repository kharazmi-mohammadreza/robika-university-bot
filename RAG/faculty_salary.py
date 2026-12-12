"""
faculty_salary.py
=================
موتور محاسبه حقوق «اعضای هیات علمی» + هندلر آماده‌ی aiogram 3

منبع: فایل «جدول محاسبه حقوق اعضای هیات علمی.xlsx» (ضریب حقوقی سال ۱۴۰۵)

فرمول‌ها (دقیقاً مطابق اکسل):
    حقوق رتبه و پایه   = ضریب_حقوقی × (عدد_مبنا + ۷ × پایه)
    فوق‌العاده جذب     = حقوق رتبه و پایه × ضریب_جذب
    فوق‌العاده ویژه    = حقوق رتبه و پایه × ضریب_ویژه
    فوق‌العاده مخصوص   = حقوق رتبه و پایه × ضریب_مخصوص
    جمع                = ترمیم حقوق + حقوق رتبه و پایه + جذب + ویژه + مخصوص

همه‌ی مبالغ به «ریال» هستند.

------------------------------------------------------------------
نحوه‌ی اتصال به ربات (aiogram 3):

    from faculty_salary import router as faculty_router
    dp.include_router(faculty_router)

    # دستور آماده:  /faculty_salary
    # اگر دکمه‌ی منوی خودتان دارید، callback_data آن را این بگذارید:
    #     "facsal:start:"
    # یا از کد خودتان:  await faculty_salary.start_flow(message, state)

استفاده‌ی مستقیم از موتور (بدون ربات):

    from faculty_salary import calculate_faculty_salary
    r = calculate_faculty_salary("استاد", paye=25)
    print(r.total)          # Decimal دقیق
    print(r.as_dict())      # دیکشنری (مبالغ گردشده به ریال)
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
# ۱) تنظیمات و جداول  (هر سال فقط همین بخش را ویرایش کنید)
# =============================================================================

#: ضریب حقوقی سال ۱۴۰۵ (ستون O اکسل)
SALARY_COEFFICIENT = Decimal("99024")

#: ترمیم حقوق — عدد ثابت و مستقل از رتبه و پایه (ستون B اکسل)
FIXED_ADJUSTMENT = Decimal("20795040")

#: ضریب پایه در فرمول حقوق رتبه و پایه  (عدد_مبنا + ۷ × پایه)
PAYE_MULTIPLIER = 7

#: پایه‌ی پیش‌فرض؛ در اکسل برای همه‌ی رتبه‌ها ۲۵ بوده است
DEFAULT_PAYE = 25

#: بازه‌ی مجاز پایه — در اکسل محدودیتی نبود، این فقط جلوی ورودی‌های بی‌معنی را می‌گیرد
MIN_PAYE, MAX_PAYE = 0, 50


@dataclass(frozen=True)
class FacultyRank:
    key: str          # شناسه‌ی انگلیسی (برای callback_data)
    label: str        # نام مرتبه‌ی علمی
    base_number: Decimal   # عدد مبنا (ستون Q)
    jazb_ratio: Decimal    # ضریب فوق‌العاده جذب (ستون R)
    vizhe_ratio: Decimal   # ضریب فوق‌العاده ویژه (ستون U)
    makhsus_ratio: Decimal  # ضریب فوق‌العاده مخصوص (ستون W)


_D = Decimal
FACULTY_RANKS: Tuple[FacultyRank, ...] = (
    FacultyRank("instructor_assistant", "مربی آموزشیار", _D(90), _D("4.66"), _D("10.9"), _D("1.77")),
    FacultyRank("instructor", "مربی", _D(100), _D("4.76"), _D("10.9"), _D("2.1")),
    FacultyRank("assistant_prof", "استادیار", _D(125), _D("4.9"), _D("15.1"), _D("2.6")),
    FacultyRank("associate_prof", "دانشیار", _D(145), _D("5.03"), _D("14"), _D("2.87")),
    FacultyRank("professor", "استاد", _D(175), _D("5.32"), _D("12.3"), _D("2.98")),
)
_RANKS_BY_KEY: Dict[str, FacultyRank] = {r.key: r for r in FACULTY_RANKS}


# =============================================================================
# ۲) ابزارهای کمکی (نرمال‌سازی متن و اعداد فارسی)
# =============================================================================

_FA_DIGITS = "۰۱۲۳۴۵۶۷۸۹"
_AR_DIGITS = "٠١٢٣٤٥٦٧٨٩"
_TO_EN = {ord(c): str(i) for i, c in enumerate(_FA_DIGITS)}
_TO_EN.update({ord(c): str(i) for i, c in enumerate(_AR_DIGITS)})
_TO_FA = {ord(str(i)): c for i, c in enumerate(_FA_DIGITS)}


def to_english_digits(text: str) -> str:
    """اعداد فارسی/عربی را به انگلیسی تبدیل می‌کند."""
    return text.translate(_TO_EN)


def to_persian_digits(text: str) -> str:
    return text.translate(_TO_FA)


def _norm(text: str) -> str:
    """یکسان‌سازی ي/ك عربی، حذف نیم‌فاصله و فاصله برای جستجوی مرتبه."""
    return (
        text.replace("ي", "ی").replace("ك", "ک").replace("\u200c", "").replace(" ", "").strip().lower()
    )


def format_amount(value: Decimal) -> str:
    """۱۲٬۳۴۵٬۶۷۸ — گردشده به ریال، با ارقام فارسی و جداکننده‌ی هزارگان."""
    n = int(value.quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    return to_persian_digits(f"{n:,}").replace(",", "٬")


def _round(value: Decimal) -> int:
    return int(value.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


# =============================================================================
# ۳) موتور محاسبه (مستقل از تلگرام)
# =============================================================================

@dataclass(frozen=True)
class FacultySalaryResult:
    rank: FacultyRank
    paye: int
    salary_coefficient: Decimal
    fixed_adjustment: Decimal      # ترمیم حقوق
    base_salary: Decimal           # حقوق رتبه و پایه
    jazb: Decimal                  # فوق‌العاده جذب
    vizhe: Decimal                 # فوق‌العاده ویژه
    makhsus: Decimal               # فوق‌العاده مخصوص
    total: Decimal                 # جمع

    def as_dict(self) -> Dict[str, object]:
        """خروجی ساده (مبالغ گردشده به ریال) برای ذخیره در دیتابیس / JSON."""
        return {
            "rank": self.rank.label,
            "paye": self.paye,
            "salary_coefficient": int(self.salary_coefficient),
            "fixed_adjustment": _round(self.fixed_adjustment),
            "base_salary": _round(self.base_salary),
            "jazb": _round(self.jazb),
            "vizhe": _round(self.vizhe),
            "makhsus": _round(self.makhsus),
            "total": _round(self.total),
        }


def get_rank(rank: str) -> FacultyRank:
    """مرتبه را با کلید انگلیسی یا نام فارسی (با هر املای ي/ی) پیدا می‌کند."""
    if rank in _RANKS_BY_KEY:
        return _RANKS_BY_KEY[rank]
    wanted = _norm(rank)
    for r in FACULTY_RANKS:
        if _norm(r.label) == wanted:
            return r
    raise ValueError(f"مرتبه‌ی علمی نامعتبر: {rank!r}")


def validate_paye(paye: int) -> int:
    if isinstance(paye, bool) or not isinstance(paye, int):
        raise ValueError("پایه باید عدد صحیح باشد")
    if not MIN_PAYE <= paye <= MAX_PAYE:
        raise ValueError(f"پایه باید بین {MIN_PAYE} تا {MAX_PAYE} باشد")
    return paye


def calculate_faculty_salary(
    rank: str,
    paye: int = DEFAULT_PAYE,
    *,
    salary_coefficient: Optional[Decimal] = None,
    fixed_adjustment: Optional[Decimal] = None,
) -> FacultySalaryResult:
    """
    حقوق و مزایای عضو هیات علمی را حساب می‌کند.

    rank : نام فارسی مرتبه («استادیار») یا کلید انگلیسی («assistant_prof»)
    paye : پایه (عدد صحیح)
    salary_coefficient / fixed_adjustment : برای override موقت (مثلاً سال جدید)
    """
    r = get_rank(rank)
    validate_paye(paye)
    coef = Decimal(salary_coefficient) if salary_coefficient is not None else SALARY_COEFFICIENT
    fixed = Decimal(fixed_adjustment) if fixed_adjustment is not None else FIXED_ADJUSTMENT

    base = coef * (r.base_number + PAYE_MULTIPLIER * paye)
    jazb = base * r.jazb_ratio
    vizhe = base * r.vizhe_ratio
    makhsus = base * r.makhsus_ratio
    total = fixed + base + jazb + vizhe + makhsus
    return FacultySalaryResult(r, paye, coef, fixed, base, jazb, vizhe, makhsus, total)


# =============================================================================
# ۴) قالب پیام
# =============================================================================

def format_result_message(res: FacultySalaryResult) -> str:
    toman = res.total / 10
    return (
        "📊 <b>محاسبه حقوق عضو هیات علمی</b>\n"
        "━━━━━━━━━━━━━━━\n"
        f"🎓 مرتبه علمی: <b>{res.rank.label}</b>\n"
        f"📈 پایه: <b>{to_persian_digits(str(res.paye))}</b>\n"
        f"🔢 ضریب حقوقی: {format_amount(res.salary_coefficient)}\n"
        "━━━━━━━━━━━━━━━\n"
        f"▫️ حقوق رتبه و پایه: {format_amount(res.base_salary)}\n"
        f"▫️ فوق‌العاده جذب: {format_amount(res.jazb)}\n"
        f"▫️ فوق‌العاده ویژه: {format_amount(res.vizhe)}\n"
        f"▫️ فوق‌العاده مخصوص: {format_amount(res.makhsus)}\n"
        f"▫️ ترمیم حقوق: {format_amount(res.fixed_adjustment)}\n"
        "━━━━━━━━━━━━━━━\n"
        f"💰 <b>جمع کل: {format_amount(res.total)} ریال</b>\n"
        f"(معادل {format_amount(toman)} تومان)\n\n"
        "<i>مبالغ به ریال و بر پایه‌ی جدول ضرایب سال ۱۴۰۵ است.</i>"
    )


# =============================================================================
# ۵) هندلرهای aiogram 3
# =============================================================================

router = Router(name="faculty_salary")


class FacultyStates(StatesGroup):
    choosing_rank = State()
    entering_paye = State()


class FacultyCB(CallbackData, prefix="facsal"):
    action: str        # start | rank | defpaye
    value: str = ""


def _rank_keyboard() -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    for r in FACULTY_RANKS:
        kb.button(text=r.label, callback_data=FacultyCB(action="rank", value=r.key))
    kb.adjust(2)
    return kb.as_markup()


def _paye_keyboard() -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(
        text=f"پایه {to_persian_digits(str(DEFAULT_PAYE))}",
        callback_data=FacultyCB(action="defpaye"),
    )
    return kb.as_markup()


def _again_keyboard() -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="🔄 محاسبه‌ی مجدد", callback_data=FacultyCB(action="start"))
    kb.button(text="🏠 بازگشت به منوی اصلی", callback_data="main_menu_back")
    kb.adjust(1)
    return kb.as_markup()


async def start_flow(message: Message, state: FSMContext) -> None:
    """نقطه‌ی ورود: از هر جای ربات خودتان می‌توانید صدا بزنید."""
    await state.clear()
    await state.set_state(FacultyStates.choosing_rank)
    await message.answer("🎓 مرتبه‌ی علمی را انتخاب کنید:", reply_markup=_rank_keyboard())


async def _drop_keyboard(call: CallbackQuery) -> None:
    if call.message is not None:
        with contextlib.suppress(TelegramBadRequest):
            await call.message.edit_reply_markup(reply_markup=None)


async def _send_result(target: Message, state: FSMContext, rank_key: str, paye: int) -> None:
    res = calculate_faculty_salary(rank_key, paye)
    await state.clear()
    await target.answer(
        format_result_message(res),
        parse_mode=ParseMode.HTML,
        reply_markup=_again_keyboard(),
    )


@router.message(Command("faculty_salary"))
async def cmd_faculty_salary(message: Message, state: FSMContext) -> None:
    await start_flow(message, state)


@router.callback_query(FacultyCB.filter(F.action == "start"))
async def cb_start(call: CallbackQuery, state: FSMContext) -> None:
    await call.answer()
    await _drop_keyboard(call)
    if call.message is not None:
        await start_flow(call.message, state)


@router.callback_query(FacultyCB.filter(F.action == "rank"), FacultyStates.choosing_rank)
async def cb_rank(call: CallbackQuery, callback_data: FacultyCB, state: FSMContext) -> None:
    await call.answer()
    try:
        rank = get_rank(callback_data.value)
    except ValueError:
        return
    await _drop_keyboard(call)
    await state.update_data(rank_key=rank.key)
    await state.set_state(FacultyStates.entering_paye)
    if call.message is not None:
        await call.message.answer(
            f"✅ مرتبه: <b>{rank.label}</b>\n\n"
            f"📈 پایه را به عدد وارد کنید ({to_persian_digits(str(MIN_PAYE))} تا "
            f"{to_persian_digits(str(MAX_PAYE))}) یا دکمه‌ی زیر را بزنید.\n"
            "برای انصراف: /cancel",
            parse_mode=ParseMode.HTML,
            reply_markup=_paye_keyboard(),
        )


@router.callback_query(FacultyCB.filter(F.action == "defpaye"), FacultyStates.entering_paye)
async def cb_default_paye(call: CallbackQuery, state: FSMContext) -> None:
    await call.answer()
    data = await state.get_data()
    rank_key = data.get("rank_key")
    if not rank_key or call.message is None:
        return
    await _drop_keyboard(call)
    await _send_result(call.message, state, rank_key, DEFAULT_PAYE)


@router.message(FacultyStates.entering_paye, F.text)
async def msg_paye(message: Message, state: FSMContext) -> None:
    text = to_english_digits((message.text or "").strip())
    if text.startswith("/"):
        if text.split()[0].split("@")[0] == "/cancel":
            await state.clear()
            await message.answer("❌ محاسبه لغو شد.")
        else:
            await message.answer("ابتدا پایه را وارد کنید یا /cancel بزنید.")
        return
    try:
        paye = validate_paye(int(text))
    except ValueError:
        await message.answer(
            f"⚠️ لطفاً یک عدد صحیح بین {to_persian_digits(str(MIN_PAYE))} تا "
            f"{to_persian_digits(str(MAX_PAYE))} وارد کنید."
        )
        return
    data = await state.get_data()
    rank_key = data.get("rank_key")
    if not rank_key:
        await start_flow(message, state)
        return
    await _send_result(message, state, rank_key, paye)


@router.message(Command("cancel"), FacultyStates.choosing_rank)
async def cmd_cancel(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer("❌ محاسبه لغو شد.")


# =============================================================================
# تست سریع بدون ربات:  python faculty_salary.py
# =============================================================================
if __name__ == "__main__":
    for rk in FACULTY_RANKS:
        r = calculate_faculty_salary(rk.label, 25)
        print(f"{rk.label:<14} جمع = {_round(r.total):>15,}")
