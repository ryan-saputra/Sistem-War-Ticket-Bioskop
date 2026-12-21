
from pathlib import Path
from collections import defaultdict

from fastapi import FastAPI, Request, Depends, Query
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.gzip import GZipMiddleware
from starlette.background import BackgroundTasks
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.auth import require_admin
from app.models.audit_log import AuditLog

from app.routers.movie_router import router as movie_router
from app.routers.showtime_router import router as showtime_router
from app.routers.booking_router import router as booking_router
from app.routers.ticket_router import router as ticket_router
from app.routers.user_router import router as user_router
from app.routers.ai_evaluation_router import router as ai_evaluation_router
from app.routers.websocket_router import router as websocket_router
from app.routers.rendering_router import router as rendering_router
from app.routers.dashboard_router import router as dashboard_router
from app.routers.payment_router import router as payment_router
from app.routers.review_router import router as review_router

from app.utils.audit_log import LogEntry
from app.services.audit_log_service import audit_service

from sqlalchemy import func


# Konfigurasi aplikasi
app = FastAPI(
    title=settings.APP_NAME,
    description="API Sistem War Ticket Bioskop",
    version="1.0.0"
)


# Kompresi respons HTML, CSS, dan JavaScript.
app.add_middleware(GZipMiddleware, minimum_size=500, compresslevel=6)

# Konfigurasi frontend
PROJECT_ROOT = Path(__file__).resolve().parents[2]
FRONTEND_SOURCE = PROJECT_ROOT / "frontend" / "src"

app.mount(
    "/assets",
    StaticFiles(directory=str(FRONTEND_SOURCE)),
    name="assets"
)


# Pendaftaran router
app.include_router(movie_router)
app.include_router(showtime_router)
app.include_router(booking_router)
app.include_router(ticket_router)
app.include_router(user_router)
app.include_router(ai_evaluation_router)
app.include_router(websocket_router)
app.include_router(rendering_router)
app.include_router(dashboard_router)
app.include_router(payment_router)
app.include_router(review_router)


# Konfigurasi CORS
origins = [
    origin.strip()
    for origin in settings.CORS_ORIGINS.split(",")
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"]
)


def _apply_security_headers(response):
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    return response


# Audit Log Middleware
@app.middleware("http")
async def audit_log_middleware(request: Request, call_next):
    # File statis frontend tidak perlu dicatat sebagai aktivitas API.
    if request.url.path.startswith("/assets/"):
        response = await call_next(request)
        response.headers["Cache-Control"] = "public, max-age=3600"
        return _apply_security_headers(response)

    ip_address = request.client.host if request.client else "unknown"

    try:
        response = await call_next(request)

    except Exception:
        try:
            audit_service.record_request(
                LogEntry(ip_address, request.url.path, 500)
            )
        except Exception:
            pass
        raise

    # Kirim respons lebih dahulu; audit tetap disimpan secara permanen
    # setelah body respons dikirim agar penulisan database tidak menambah TTFB.
    background_tasks = BackgroundTasks()
    if response.background is not None:
        background_tasks.add_task(response.background)
    background_tasks.add_task(
        audit_service.record_request,
        LogEntry(ip_address, request.url.path, response.status_code)
    )
    response.background = background_tasks

    return _apply_security_headers(response)


# Root Endpoint
@app.get("/")
def root():
    return {
        "message": "Selamat datang di Sistem War Ticket Bioskop",
        "status": "running"
    }


# Health Check
@app.get("/health")
def health_check():
    return {
        "status": "healthy"
    }


# Audit Log Endpoint
@app.get("/audit-logs")
def get_audit_logs(
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    current_admin=Depends(require_admin)
):
    total_requests = db.query(AuditLog).count()

    status_rows = (
        db.query(AuditLog.status_code, func.count(AuditLog.id))
        .group_by(AuditLog.status_code)
        .all()
    )
    requests_by_status = {
        status_code: total
        for status_code, total in status_rows
    }

    unique_ip_count = db.query(
        func.count(func.distinct(AuditLog.ip_address))
    ).scalar()

    recent_entries = (
        db.query(AuditLog)
        .order_by(AuditLog.id.desc())
        .limit(limit)
        .all()
    )

    endpoints_by_status = defaultdict(list)
    for entry in recent_entries:
        endpoints_by_status[entry.status_code].append(entry.endpoint)

    return {
        "total_requests": total_requests,
        "requests_by_status": requests_by_status,
        "endpoints_by_status": dict(endpoints_by_status),
        "unique_ip_count": unique_ip_count,
        "history": [
            {
                "ip_address": entry.ip_address,
                "endpoint": entry.endpoint,
                "status_code": entry.status_code
            }
            for entry in recent_entries
        ]
    }
