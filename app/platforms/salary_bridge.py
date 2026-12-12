"""
salary_bridge.py — Salary calculation bridge for Rubika bot.

Reuses the pure calculation logic from RAG/faculty_salary.py and
RAG/staff_salary.py without requiring aiogram.

Rubika edition — installs minimal aiogram-compatible stubs so the RAG
modules can be imported even when aiogram is not installed.
"""
from __future__ import annotations

import sys
import types
import importlib.util
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, Optional

_RAG_DIR = Path(__file__).resolve().parent.parent.parent / "RAG"


class _Anything:
    def __getattr__(self, name):
        return _Anything()
    def __call__(self, *a, **k):
        return _Anything()
    def __eq__(self, other):
        return _Anything()
    def __and__(self, other): return _Anything()
    def __or__(self, other): return _Anything()
    def __invert__(self): return _Anything()


class _Router:
    def __init__(self, *a, **k): pass
    def __getattr__(self, name):
        def _decorator(*args, **kwargs):
            def _wrap(fn): return fn
            return _wrap
        return _decorator


class _CallbackData:
    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__()
    @classmethod
    def filter(cls, *a, **k):
        return _Anything()


class _StatesGroupMeta(type): pass
class _StatesGroup(metaclass=_StatesGroupMeta): pass
class _State:
    def __init__(self, *a, **k): pass


def _make_module(name: str, **attrs) -> types.ModuleType:
    mod = types.ModuleType(name)
    for k, v in attrs.items():
        setattr(mod, k, v)
    sys.modules[name] = mod
    return mod


def _install_stubs() -> None:
    if getattr(sys.modules.get("aiogram"), "_rubika_stub", False):
        return
    aiogram = _make_module("aiogram", Router=_Router, F=_Anything())
    aiogram._rubika_stub = True
    enums = _make_module("aiogram.enums", ParseMode=_Anything())
    exceptions = _make_module("aiogram.exceptions", TelegramBadRequest=Exception)
    filters = _make_module("aiogram.filters", Command=_Anything())
    filters_cb = _make_module("aiogram.filters.callback_data", CallbackData=_CallbackData)
    filters.callback_data = filters_cb
    fsm = _make_module("aiogram.fsm")
    fsm_context = _make_module("aiogram.fsm.context", FSMContext=_Anything)
    fsm_state = _make_module("aiogram.fsm.state", State=_State, StatesGroup=_StatesGroup)
    fsm.context = fsm_context
    fsm.state = fsm_state
    types_mod = _make_module("aiogram.types",
        CallbackQuery=_Anything, InlineKeyboardMarkup=_Anything, Message=_Anything)
    utils = _make_module("aiogram.utils")
    utils_kb = _make_module("aiogram.utils.keyboard", InlineKeyboardBuilder=_Anything)
    utils.keyboard = utils_kb
    aiogram.enums = enums
    aiogram.exceptions = exceptions
    aiogram.filters = filters
    aiogram.fsm = fsm
    aiogram.types = types_mod
    aiogram.utils = utils


def _load_rag_module(filename: str, module_name: str):
    path = _RAG_DIR / filename
    spec = importlib.util.spec_from_file_location(module_name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load {path}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = mod
    spec.loader.exec_module(mod)
    return mod


_install_stubs()
_faculty = _load_rag_module("faculty_salary.py", "_rag_faculty_salary")
_staff = _load_rag_module("staff_salary.py", "_rag_staff_salary")


def faculty_ranks() -> list[dict[str, str]]:
    return [{"key": r.key, "label": r.label} for r in _faculty.FACULTY_RANKS]


def staff_degrees() -> list[dict[str, Any]]:
    out = []
    for d in _staff.DEGREES:
        stages = [{"key": s.key, "label": s.label} for s in d.stages] if hasattr(d, "stages") else []
        out.append({"key": d.key, "label": d.label, "stages": stages})
    return out


def calc_faculty(rank: str, paye: int) -> Dict[str, Any]:
    """Calculate faculty salary. Returns a plain dict."""
    res = _faculty.calculate_faculty_salary(rank, int(paye))
    return {
        "rank": res.rank.label,
        "paye": res.paye,
        "salary_coefficient": str(res.salary_coefficient),
        "fixed_adjustment": str(res.fixed_adjustment),
        "base_salary": str(res.base_salary),
        "jazb": str(res.jazb),
        "vizhe": str(res.vizhe),
        "makhsus": str(res.makhsus),
        "total": str(res.total),
        "toman": str(res.total / 10),
        "message": _faculty.format_result_message(res),
    }


def calc_staff(degree: str, stage: Optional[str], paye: int) -> Dict[str, Any]:
    """Calculate staff salary. Returns a plain dict."""
    res = _staff.calculate_staff_salary(degree, stage, int(paye))
    return {
        "degree": res.degree_label,
        "stage": res.stage_label,
        "paye": res.paye,
        "salary_coefficient": str(res.salary_coefficient),
        "total": str(res.total),
        "message": _staff.format_result_message(res),
    }


def paye_range(degree: str, stage: Optional[str] = None):
    return _staff.paye_range(_staff.get_degree(degree), stage)
