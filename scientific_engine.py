from __future__ import annotations

from typing import Any

PLAN_RULES: dict[str, dict[str, Any]] = {
    "free": {
        "display_name": "Gratis",
        "price_cop": 0,
        "display_price": True,
        "effective_tier": "free",
        "min_training_days": 3,
        "max_training_days": 3,
        "min_meals": None,
        "max_meals": None,
    },
    "essential": {
        "display_name": "Esencial",
        "price_cop": 10000,
        "display_price": True,
        "effective_tier": "essential",
        "min_training_days": 3,
        "max_training_days": 3,
        "min_meals": None,
        "max_meals": None,
    },
    "integral": {
        "display_name": "Integral",
        "price_cop": 30000,
        "display_price": True,
        "effective_tier": "integral",
        "min_training_days": 3,
        "max_training_days": 5,
        "min_meals": None,
        "max_meals": None,
    },
    "elite": {
        "display_name": "Elite",
        "price_cop": 50000,
        "display_price": True,
        "effective_tier": "elite",
        "min_training_days": 3,
        "max_training_days": 7,
        "min_meals": 2,
        "max_meals": 5,
    },
    "especial": {
        "display_name": "Especial",
        "price_cop": None,
        "display_price": False,
        "effective_tier": "elite",
        "min_training_days": 3,
        "max_training_days": 7,
        "min_meals": 2,
        "max_meals": 5,
    },
}

COACH_B_CUES = {
    "start_exercise": "inicia",
    "start_rest": "descansa",
    "next_set": "prepárate para la siguiente serie",
    "next_exercise": "ahora vamos al siguiente ejercicio",
    "finish_workout": "hemos terminado el entreno",
}

OCCUPATION_NEAT_KCAL_PER_HOUR = {
    "sedentaria": 20.0,
    "ligera": 55.0,
    "moderada": 110.0,
    "activa": 180.0,
}


def compute_anthropometry(weight_kg: float, height_cm: float) -> dict[str, float]:
    height_m = height_cm / 100.0
    bmi = round(weight_kg / (height_m ** 2), 1)
    min_healthy = round(18.5 * (height_m ** 2), 1)
    max_healthy = round(24.9 * (height_m ** 2), 1)
    midpoint = round((min_healthy + max_healthy) / 2.0, 1)
    return {
        "bmi": bmi,
        "ideal_weight_kg": midpoint,
        "healthy_weight_min_kg": min_healthy,
        "healthy_weight_max_kg": max_healthy,
    }


def estimate_neat_kcal(occupations: list[dict[str, Any]]) -> float:
    total = 0.0
    for item in occupations:
        hours = max(0.0, float(item.get("hours_per_day", 0.0)))
        intensity = str(item.get("intensity", "sedentaria")).lower()
        total += hours * OCCUPATION_NEAT_KCAL_PER_HOUR.get(intensity, 20.0)
    return round(total, 1)


def evaluate_clinical_flags(
    parq_answers: list[bool] | None = None,
    dass21: dict[str, list[int]] | None = None,
) -> dict[str, Any]:
    parq_flag = any(bool(a) for a in (parq_answers or []))
    scores: dict[str, int] = {}
    dass_flag = False
    if dass21:
        dep = sum(dass21.get("depression", [])) * 2
        anx = sum(dass21.get("anxiety", [])) * 2
        stress = sum(dass21.get("stress", [])) * 2
        scores = {"depression": dep, "anxiety": anx, "stress": stress}
        dass_flag = dep >= 21 or anx >= 15 or stress >= 26
    return {
        "parq_positive": parq_flag,
        "dass21_scores": scores,
        "dass21_severe_or_higher": dass_flag,
        "requires_professional_clearance": parq_flag or dass_flag,
    }


def estimate_live_calories(weight_kg: float, duration_seconds: int, met: float = 6.0) -> float:
    hours = max(0, duration_seconds) / 3600.0
    return round(met * weight_kg * hours, 1)


def daily_progress_message(tier: str, completed_tasks: int, total_tasks: int) -> dict[str, str] | None:
    effective = PLAN_RULES[tier]["effective_tier"]
    if effective not in ("integral", "elite"):
        return None
    if completed_tasks <= 0:
        return {"level": "alert", "message": "Aún no registras actividades hoy. Retoma aunque sea una tarea breve."}
    if total_tasks > 0 and completed_tasks >= total_tasks:
        return {"level": "congrats", "message": "¡Excelente trabajo! Completaste todo tu plan del día."}
    return {"level": "motivation", "message": "Vas por buen camino: aún te quedan tareas pendientes para cerrar el día."}
