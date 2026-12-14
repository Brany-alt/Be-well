import hashlib
import os
from datetime import datetime, timezone
from typing import List, Literal, Optional
from uuid import UUID

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from supabase import Client, create_client
from weasyprint import HTML

# ============================================================================
# CONFIGURACIÃ“N DE APP, CORS Y SUPABASE
# ============================================================================

app = FastAPI(
    title="BE WELL Scientific Engine API",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

raw_origins = os.getenv(
    "ALLOWED_ORIGINS",
    "http://localhost:3000,http://localhost:8080"
)
origins = [o.strip() for o in raw_origins.split(",") if o.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_origin_regex=r"http://localhost:\d+",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Content-Disposition"],
)

SUPABASE_URL = os.getenv("SUPABASE_URL", "")
SUPABASE_SERVICE_ROLE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")


def get_supabase() -> Client:
    if not SUPABASE_URL or not SUPABASE_SERVICE_ROLE_KEY:
        raise HTTPException(
            status_code=500,
            detail="Faltan variables SUPABASE_URL o SUPABASE_SERVICE_ROLE_KEY en el servidor.",
        )
    return create_client(SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY)


# ============================================================================
# MODELOS PYDANTIC (REQUEST / RESPONSE)
# ============================================================================

class TMBRequest(BaseModel):
    sex: Literal["male", "female"] = Field(..., example="male")
    weight_kg: float = Field(..., gt=20, lt=350, example=74.5)
    height_cm: float = Field(..., gt=100, lt=250, example=176.0)
    age: int = Field(..., ge=14, le=100, example=27)
    activity_factor: float = Field(
        default=1.55,
        ge=1.2,
        le=2.4,
        description="1.2 sedentario, 1.375 ligero, 1.55 moderado, 1.725 activo, 1.9 atleta",
        example=1.55,
    )


class ACWRRequest(BaseModel):
    acute_load_7d: float = Field(..., ge=0, description="Carga interna/externa acumulada Ãºltimos 7 dÃ­as (UA)", example=1450.0)
    chronic_loads_4w: List[float] = Field(
        ...,
        min_length=4,
        max_length=4,
        description="Cargas semanales de las Ãºltimas 4 semanas (UA)",
        example=[1200.0, 1300.0, 1350.0, 1450.0],
    )


class HarmonyRequest(BaseModel):
    sleep_quality: int = Field(..., ge=1, le=10, example=8)
    stress_level: int = Field(..., ge=1, le=10, description="1 = sin estrÃ©s, 10 = estrÃ©s mÃ¡ximo", example=3)
    muscle_soreness: int = Field(..., ge=1, le=10, description="1 = sin dolor, 10 = DOMS severo", example=3)
    energy_level: int = Field(..., ge=1, le=10, example=8)
    adherence_pct: float = Field(..., ge=0, le=100, example=90.0)


class PlanGenerateRequest(BaseModel):
    user_id: UUID = Field(..., example="00000000-0000-0000-0000-000000000001")
    scenario: Literal["home", "outdoor", "gym"] = Field(..., example="home")
    has_parq_alert: bool = Field(default=True, description="Si true, filtra estrictamente parq_safe = true", example=True)
    max_difficulty: int = Field(default=2, ge=1, le=5, example=2)


class WatermarkedPDFRequest(BaseModel):
    user_id: UUID = Field(..., example="00000000-0000-0000-0000-000000000001")
    user_name: str = Field(..., example="Deportista Piloto BE WELL")
    tmb_kcal: float = Field(..., example=1745.0)
    get_kcal: float = Field(..., example=2704.8)
    acwr_ratio: float = Field(..., example=1.09)
    harmony_score: float = Field(..., example=82.5)
    summary_notes: str = Field(
        default="Carga en zona Ã³ptima (Sweet Spot). Mantener bloque de respiraciÃ³n diafragmÃ¡tica post-sesiÃ³n.",
    )


# ============================================================================
# ENDPOINTS DE SISTEMA
# ============================================================================

@app.get("/", tags=["System"])
def root():
    return {"service": "BE WELL Scientific Engine", "status": "online", "docs": "/docs"}


@app.get("/health", tags=["System"])
def health_check():
    return {"status": "ok", "service": "bewell-scientific-engine"}


# ============================================================================
# 1. TMB & GASTO ENERGÃ‰TICO TOTAL (Mifflin-St Jeor)
# ============================================================================

@app.post("/api/v1/metrics/tmb", tags=["Scientific Engine"])
def calculate_tmb(payload: TMBRequest):
    base = (10 * payload.weight_kg) + (6.25 * payload.height_cm) - (5 * payload.age)
    tmb = base + 5 if payload.sex == "male" else base - 161
    get_kcal = tmb * payload.activity_factor

    return {
        "formula": "Mifflin-St Jeor",
        "tmb_kcal": round(tmb, 1),
        "get_kcal": round(get_kcal, 1),
        "activity_factor": payload.activity_factor,
    }


# ============================================================================
# 2. ACWR (Acute:Chronic Workload Ratio)
# ============================================================================

@app.post("/api/v1/metrics/acwr", tags=["Scientific Engine"])
def calculate_acwr(payload: ACWRRequest):
    chronic_avg = sum(payload.chronic_loads_4w) / len(payload.chronic_loads_4w)
    if chronic_avg == 0:
        raise HTTPException(status_code=400, detail="La carga crÃ³nica promedio no puede ser 0.")

    acwr = round(payload.acute_load_7d / chronic_avg, 2)

    if acwr < 0.80:
        zone = "undertraining"
        alert = "Subcarga: estÃ­mulo insuficiente para adaptaciÃ³n."
    elif acwr <= 1.30:
        zone = "sweet_spot"
        alert = "Zona Ã³ptima: balance seguro entre estÃ­mulo y recuperaciÃ³n."
    elif acwr <= 1.50:
        zone = "caution"
        alert = "PrecauciÃ³n: incremento rÃ¡pido de carga aguda."
    else:
        zone = "high_risk"
        alert = "Riesgo elevado de sobrecarga/lesiÃ³n: ajustar volumen o intensidad."

    return {
        "acute_load_7d": payload.acute_load_7d,
        "chronic_load_avg": round(chronic_avg, 1),
        "acwr": acwr,
        "zone": zone,
        "recommendation": alert,
    }


# ============================================================================
# 3. ÃNDICE DE ARMONÃA BE WELL (0 - 100)
# ============================================================================

@app.post("/api/v1/metrics/harmony-index", tags=["Scientific Engine"])
def calculate_harmony_index(payload: HarmonyRequest):
    # Invertir escalas negativas (estrÃ©s y dolor muscular)
    stress_inv = 11 - payload.stress_level
    soreness_inv = 11 - payload.muscle_soreness

    wellness_component = (
        (payload.sleep_quality * 0.30)
        + (stress_inv * 0.25)
        + (soreness_inv * 0.20)
        + (payload.energy_level * 0.25)
    ) * 10  # Escala 0-100

    harmony_score = round((wellness_component * 0.75) + (payload.adherence_pct * 0.25), 1)

    if harmony_score >= 75:
        status = "optimal_harmony"
    elif harmony_score >= 50:
        status = "moderate_load_adjust"
    else:
        status = "recovery_priority"

    return {
        "harmony_index": harmony_score,
        "status": status,
        "breakdown": {
            "psychophysiological_score": round(wellness_component, 1),
            "adherence_contribution": round(payload.adherence_pct * 0.25, 1),
        },
    }


# ============================================================================
# 4. GENERADOR DE PLAN INICIAL DESDE EXERCISE_VECTORS
# ============================================================================

@app.post("/api/v1/plan/generate", tags=["Plan Generator"])
def generate_initial_plan(payload: PlanGenerateRequest):
    supabase = get_supabase()

    try:
        query = (
            supabase.table("exercise_vectors")
            .select("id, code, name, category, movement_pattern, scenarios, parq_safe, rive_asset_url, difficulty_level")
            .contains("scenarios", [payload.scenario])
            .lte("difficulty_level", payload.max_difficulty)
        )

        if payload.has_parq_alert:
            query = query.eq("parq_safe", True)

        res = query.execute()
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Error consultando exercise_vectors: {exc}")

    exercises = res.data or []

    if not exercises:
        raise HTTPException(
            status_code=404,
            detail=f"No se encontraron ejercicios en exercise_vectors para scenario='{payload.scenario}' y parq_safe={payload.has_parq_alert}.",
        )

    breathing_block = [ex for ex in exercises if ex["category"] == "breathing"]
    main_block = [ex for ex in exercises if ex["category"] != "breathing"]

    return {
        "user_id": str(payload.user_id),
        "scenario": payload.scenario,
        "parq_filter_applied": payload.has_parq_alert,
        "total_exercises": len(exercises),
        "session_structure": {
            "main_conditioning": main_block,
            "respiratory_regulation": breathing_block,
        },
    }


# ============================================================================
# 5. REPORTE PDF CON MARCA DE AGUA SHA-256 -> BUCKET WATERMARKED-PDFS
# ============================================================================

@app.post("/api/v1/reports/watermarked-pdf", tags=["Reports"])
def generate_watermarked_pdf(payload: WatermarkedPDFRequest):
    supabase = get_supabase()
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

    raw_fingerprint = (
        f"{payload.user_id}|{payload.tmb_kcal}|{payload.get_kcal}|"
        f"{payload.acwr_ratio}|{payload.harmony_score}|{timestamp}"
    )
    sha256_hash = hashlib.sha256(raw_fingerprint.encode("utf-8")).hexdigest()

    html_content = f"""
    <!DOCTYPE html>
    <html lang="es">
    <head>
      <meta charset="UTF-8">
      <style>
        @page {{ size: A4; margin: 2cm; }}
        body {{ font-family: 'Liberation Sans', sans-serif; color: #1e293b; position: relative; }}
        .watermark {{
          position: fixed;
          top: 42%;
          left: 8%;
          transform: rotate(-30deg);
          font-size: 13px;
          color: rgba(15, 23, 42, 0.08);
          font-weight: bold;
          letter-spacing: 1px;
          z-index: -1;
          word-break: break-all;
        }}
        .header {{ border-bottom: 2px solid #0f766e; padding-bottom: 12px; margin-bottom: 24px; }}
        .title {{ font-size: 22px; font-weight: bold; color: #0f766e; }}
        .meta {{ font-size: 11px; color: #64748b; margin-top: 4px; }}
        .grid {{ display: flex; justify-content: space-between; gap: 12px; margin-bottom: 20px; }}
        .card {{ border: 1px solid #cbd5e1; border-radius: 8px; padding: 14px; width: 23%; background: #f8fafc; }}
        .card-label {{ font-size: 10px; text-transform: uppercase; color: #475569; }}
        .card-value {{ font-size: 18px; font-weight: bold; color: #0f172a; margin-top: 6px; }}
        .notes {{ background: #f0fdfa; border-left: 4px solid #0f766e; padding: 14px; font-size: 13px; }}
        .footer {{ margin-top: 40px; font-size: 9px; color: #64748b; border-top: 1px solid #e2e8f0; padding-top: 8px; }}
      </style>
    </head>
    <body>
      <div class="watermark">BE WELL VERIFIED â€¢ SHA-256: {sha256_hash}</div>
      <div class="header">
        <div class="title">BE WELL â€” Informe CientÃ­fico de Rendimiento y Bienestar</div>
        <div class="meta">Usuario: {payload.user_name} ({payload.user_id}) | Emitido: {timestamp}</div>
      </div>

      <div class="grid">
        <div class="card">
          <div class="card-label">TMB Basal</div>
          <div class="card-value">{payload.tmb_kcal} kcal</div>
        </div>
        <div class="card">
          <div class="card-label">GET Estimado</div>
          <div class="card-value">{payload.get_kcal} kcal</div>
        </div>
        <div class="card">
          <div class="card-label">Ratio ACWR</div>
          <div class="card-value">{payload.acwr_ratio}</div>
        </div>
        <div class="card">
          <div class="card-label">Ãndice ArmonÃ­a</div>
          <div class="card-value">{payload.harmony_score} / 100</div>
        </div>
      </div>

      <div class="notes">
        <strong>SÃ­ntesis FisiolÃ³gica:</strong><br/>
        {payload.summary_notes}
      </div>

      <div class="footer">
        Integridad criptogrÃ¡fica SHA-256: {sha256_hash}
      </div>
    </body>
    </html>
    """

    try:
        pdf_bytes = HTML(string=html_content).write_pdf()
        file_path = f"{payload.user_id}/informe_{sha256_hash[:12]}.pdf"

        supabase.storage.from_("watermarked-pdfs").upload(
            path=file_path,
            file=pdf_bytes,
            file_options={"content-type": "application/pdf", "upsert": "true"},
        )

        signed = supabase.storage.from_("watermarked-pdfs").create_signed_url(file_path, 3600)
        signed_url = (
            signed.get("signedUrl") or signed.get("signedURL")
            if isinstance(signed, dict)
            else signed
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Error generando/subiendo PDF: {exc}")

    return {
        "status": "generated",
        "bucket": "watermarked-pdfs",
        "storage_path": file_path,
        "sha256": sha256_hash,
        "signed_url_1h": signed_url,
    }

from bewell_v2_router import router as bewell_v2_router
app.include_router(bewell_v2_router)
