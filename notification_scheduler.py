from __future__ import annotations

from datetime import datetime, time
from typing import Any
from zoneinfo import ZoneInfo

from scientific_engine import PLAN_RULES

ACTIVE_BREAK_OPTIONS = [
    "Movilidad articular de hombros y cadera (3 minutos)",
    "Estiramiento cervical y torácico sentado (2 minutos)",
    "Caminata suave y respiración diafragmática (5 minutos)",
]


def is_quiet_hour(now_local: datetime, quiet_start: time = time(21, 0), quiet_end: time = time(6, 0)) -> bool:
    current = now_local.timetz().replace(tzinfo=None)
    if quiet_start > quiet_end:
        return current >= quiet_start or current < quiet_end
    return quiet_start <= current < quiet_end


def build_daily_notifications(
    tier: str,
    tz_name: str = "America/Bogota",
    now_utc: datetime | None = None,
    daily_tasks: list[str] | None = None,
) -> list[dict[str, Any]]:
    effective = PLAN_RULES[tier]["effective_tier"]
    local_now = (now_utc or datetime.now(ZoneInfo("UTC"))).astimezone(ZoneInfo(tz_name))
    if is_quiet_hour(local_now):
        return []

    if effective == "free":
        return [{
            "type": "upgrade_offer",
            "body": "Pasa a Esencial, Integral o Elite para desbloquear plan personalizado, PDF y seguimiento.",
        }]
    if effective == "essential":
        return [
            {"type": "motivation", "body": "La constancia vale más que una sesión perfecta."},
            {"type": "workout_reminder", "body": "Tienes una sesión programada en tu plan Esencial."},
        ]
    if effective == "integral":
        return [
            {"type": "workout_reminder", "body": "Recuerda completar tu entrenamiento de hoy."},
            {"type": "tip", "body": "Registra tu hidratación y tareas del día para sostener tu racha."},
            {"type": "elite_probe", "body": "¿Te gustaría sumar bienestar DASS-21, pausas activas y ajustes semanales con Elite?"},
        ]

    # Elite y Especial (herencia completa de capacidades Elite)
    return [
        {"type": "task_digest", "tasks": daily_tasks or []},
        {"type": "motivation", "body": "Cada tarea completada suma a tu equilibrio y rendimiento."},
        {"type": "wellness_tip", "body": "Haz 3 ciclos de respiración lenta antes de tu comida principal."},
        {"type": "meal_reminder", "body": "Es momento de tu siguiente comida planificada."},
        {
            "type": "active_break",
            "body": "Toma una pausa activa breve.",
            "options": ACTIVE_BREAK_OPTIONS,
        },
    ]


def build_weekly_elite_checkin_prompt(tier: str) -> dict[str, Any] | None:
    if PLAN_RULES[tier]["effective_tier"] != "elite":
        return None
    return {
        "type": "weekly_wellness_borg",
        "instruments": ["WELLNESS", "BORG_CR10"],
        "generates_plan_adjustment": True,
    }
