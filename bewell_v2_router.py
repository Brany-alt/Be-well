from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

import notification_scheduler as ns
import scientific_engine as se

router = APIRouter(prefix="/v2", tags=["bewell-v2"])


class AssessmentRequest(BaseModel):
    tier: str
    weight_kg: float = Field(gt=20, lt=350)
    height_cm: float = Field(gt=90, lt=250)
    age: int = Field(ge=10, le=110)
    training_setting: str | None = None
    training_days_per_week: int | None = None
    meals_per_day: int | None = None
    parq_answers: list[bool] = Field(default_factory=list)
    occupations: list[dict[str, Any]] = Field(default_factory=list)
    dass21: dict[str, list[int]] | None = None


class CoachBSummaryRequest(BaseModel):
    weight_kg: float = Field(gt=20, lt=350)
    duration_seconds: int = Field(ge=0)
    met: float = Field(default=6.0, gt=1.0, le=20.0)


class ProgressFeedbackRequest(BaseModel):
    tier: str
    completed_tasks: int = Field(ge=0)
    total_tasks: int = Field(ge=0)


@router.get("/plans")
def list_plans() -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for key, spec in se.PLAN_RULES.items():
        entry: dict[str, Any] = {
            "tier": key,
            "display_name": spec["display_name"],
            "display_price": spec["display_price"],
            "effective_tier": spec["effective_tier"],
            "min_training_days": spec["min_training_days"],
            "max_training_days": spec["max_training_days"],
            "min_meals": spec["min_meals"],
            "max_meals": spec["max_meals"],
            "requires_corporate_code": key == "especial",
        }
        if spec["display_price"]:
            entry["price_cop"] = spec["price_cop"]
        items.append(entry)
    return items


@router.post("/assessments/evaluate")
def evaluate_assessment(req: AssessmentRequest) -> dict[str, Any]:
    spec = se.PLAN_RULES.get(req.tier)
    if not spec:
        raise HTTPException(status_code=400, detail="Plan no válido")

    if req.training_days_per_week is not None:
        if not (spec["min_training_days"] <= req.training_days_per_week <= spec["max_training_days"]):
            raise HTTPException(
                status_code=400,
                detail=f"Días permitidos para {spec['display_name']}: {spec['min_training_days']} a {spec['max_training_days']}",
            )

    if spec["effective_tier"] == "elite" and req.meals_per_day is not None:
        if not (2 <= req.meals_per_day <= 5):
            raise HTTPException(status_code=400, detail="Comidas permitidas: 2 a 5 por día")

    anthro = se.compute_anthropometry(req.weight_kg, req.height_cm)
    neat_kcal = se.estimate_neat_kcal(req.occupations) if spec["effective_tier"] in ("integral", "elite") else None
    clinical = se.evaluate_clinical_flags(req.parq_answers, req.dass21)
    return {
        "tier": req.tier,
        "effective_tier": spec["effective_tier"],
        "anthropometry": anthro,
        "neat_kcal_day": neat_kcal,
        "clinical_flags": clinical,
    }


@router.post("/coach-b/summary")
def coach_b_summary(req: CoachBSummaryRequest) -> dict[str, Any]:
    return {
        "cues": se.COACH_B_CUES,
        "closing_cue": se.COACH_B_CUES["finish_workout"],
        "duration_seconds": req.duration_seconds,
        "calories_burned": se.estimate_live_calories(req.weight_kg, req.duration_seconds, req.met),
        "auto_mark_progress": True,
        "auto_increment_streak": True,
    }


@router.post("/progress/feedback")
def progress_feedback(req: ProgressFeedbackRequest) -> dict[str, Any]:
    if req.tier not in se.PLAN_RULES:
        raise HTTPException(status_code=400, detail="Plan no válido")
    return {"feedback": se.daily_progress_message(req.tier, req.completed_tasks, req.total_tasks)}


@router.get("/notifications/preview/{tier}")
def preview_notifications(tier: str, tz: str = "America/Bogota") -> dict[str, Any]:
    if tier not in se.PLAN_RULES:
        raise HTTPException(status_code=400, detail="Plan no válido")
    return {
        "tier": tier,
        "timezone": tz,
        "daily": ns.build_daily_notifications(tier, tz_name=tz),
        "weekly": ns.build_weekly_elite_checkin_prompt(tier),
    }
