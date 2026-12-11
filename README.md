# Be-well
be well app
import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

# 1. Instancia principal de FastAPI
app = FastAPI(
    title="BE WELL Scientific Engine API",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

# 2. Lectura de orígenes permitidos desde las variables de entorno de Render
raw_origins = os.getenv(
    "ALLOWED_ORIGINS",
    "http://localhost:3000,http://localhost:8080,https://tu-panel.vercel.app,https://tu-app-flutter.web.app"
)
origins = [origin.strip() for origin in raw_origins.split(",") if origin.strip()]

# 3. Configuración de CORS (incluye soporte para puertos aleatorios de Flutter Web local)
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_origin_regex=r"http://localhost:\d+",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Content-Disposition"],
)

# 4. Endpoint de verificación de estado para Render
@app.get("/health", tags=["System"])
def health_check():
    return {"status": "ok", "service": "bewell-scientific-engine"}


# ==============================================================================
# 👇 PEGA O CONSERVA TUS RUTAS, ENDPOINTS Y ROUTERS EXISTENTES DEBAJO DE ESTA LÍNEA
# ==============================================================================
