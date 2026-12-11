"""
VisionAI Corporate LinkedIn Manager — Backend API
FastAPI + Gemini 3.5-flash + LinkedIn API Corporativa
"""

import os
import json
import threading
from datetime import datetime
from functools import wraps

from fastapi import FastAPI, Request, Depends, HTTPException, Body, UploadFile, File
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware
from pydantic import BaseModel
from typing import Optional
import uvicorn
from dotenv import load_dotenv

from linkedin_corp import LinkedInCorporate, LinkedInPersonal
from gemini_studio import GeminiStudio
from llm_gateway import MODEL_CATALOG
from growth_agent import VisionAIGrowthAgent
from telegram_governor import TelegramGovernor
from database import init_db, db_session, get_brand_dna_dict, DATA_DIR, PostDraft, BrandDNA, ScheduledPost

load_dotenv()
load_dotenv(os.path.join(DATA_DIR, ".env"), override=True)
init_db()

# ── Config ─────────────────────────────────────────────────────────────────
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SECRET_KEY = os.getenv("SESSION_SECRET", "corp-visionai-2026-ultra")
ADMIN_USER = os.getenv("ADMIN_USER", "hugo")
ADMIN_PASS = os.getenv("ADMIN_PASS", "VisionAI2026!")
REVIEWER_USER = os.getenv("REVIEWER_USER", "linkedin_reviewer")
REVIEWER_PASS = os.getenv("REVIEWER_PASS", "")
API_KEY    = os.getenv("CORP_API_KEY", "corp_visionai_2026")

from fastapi.middleware.cors import CORSMiddleware

# ── App ─────────────────────────────────────────────────────────────────────
app = FastAPI(title="VisionAI Corporate LinkedIn Manager", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://corp.visionai.com.br", "http://localhost:8000", "http://localhost:8001"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_middleware(
    SessionMiddleware,
    secret_key=SECRET_KEY,
    same_site="lax",
    https_only=False,
    max_age=86400,
)
app.mount("/static", StaticFiles(directory=os.path.join(BASE_DIR, "static")), name="static")

RATE_LIMIT_CACHE = {}

@app.middleware("http")
async def add_security_headers_and_rate_limit(request: Request, call_next):
    # 1. Basic Rate Limiting Check by IP (Max 120 reqs/min per IP)
    import time
    client_ip = request.client.host if request.client else "unknown"
    forwarded_for = request.headers.get("x-forwarded-for")
    if forwarded_for:
        client_ip = forwarded_for.split(",")[0].strip()
        
    now_ts = int(time.time())
    if len(RATE_LIMIT_CACHE) > 2000:
        expired = [ip for ip, hist in RATE_LIMIT_CACHE.items() if not hist or now_ts - hist[-1] >= 60]
        for ip in expired:
            del RATE_LIMIT_CACHE[ip]

    ip_history = [ts for ts in RATE_LIMIT_CACHE.get(client_ip, []) if now_ts - ts < 60]
    
    if len(ip_history) > 120:
        return JSONResponse(
            {"detail": "Muitas requisições enviadas. Limite de segurança excedido. Tente novamente em 1 minuto."},
            status_code=429
        )
        
    ip_history.append(now_ts)
    RATE_LIMIT_CACHE[client_ip] = ip_history

    # 2. Proceed with Request
    response = await call_next(request)

    # 3. Add Hardened Security Headers
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"

    if request.url.path.startswith("/static") or request.url.path == "/":
        response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"
        
    return response

# ── Clients (instanciados uma vez) ──────────────────────────────────────────
li = LinkedInCorporate()
ai = GeminiStudio()
growth_agent = VisionAIGrowthAgent(ai.gateway, li)
governor = TelegramGovernor()
li_personal = LinkedInPersonal()
governor.li_personal = li_personal

# ── Auth helpers ────────────────────────────────────────────────────────────
REVIEWER_ALLOWED_GET_PATHS = {
    "/api/dashboard",
    "/api/analytics",
    "/api/analytics/profile",
    "/api/analytics/page-views",
    "/api/followers",
    "/api/org",
    "/api/brand/dna",
    "/api/brand-dna",
    "/api/posts/published",
    "/api/posts/drafts",
    "/api/posts/scheduled",
    "/api/posts/comments",
    "/api/agent/audits",
    "/api/governance/queue",
}

def require_auth(request: Request):
    api_key = request.headers.get("X-API-KEY")
    if api_key == API_KEY:
        return True
    if request.session.get("authenticated"):
        if request.session.get("role") == "reviewer":
            if request.method != "GET" or request.url.path not in REVIEWER_ALLOWED_GET_PATHS:
                raise HTTPException(
                    status_code=403,
                    detail="Modo Revisão (somente leitura): ação restrita ao administrador.",
                )
        return True
    raise HTTPException(status_code=401, detail="Não autorizado")

# ── Pydantic models ─────────────────────────────────────────────────────────
class LoginPayload(BaseModel):
    username: str
    password: str

class PostPayload(BaseModel):
    text: str
    visibility: str = "PUBLIC"
    draft: bool = False
    image_base64: Optional[str] = None
    image_mime: Optional[str] = "image/jpeg"
    media_type: Optional[str] = "image" # "image" or "video"
    target: Optional[str] = "organization" # "organization" or "member"

class RegenerateMediaPayload(BaseModel):
    revised_text: str
    media_type: Optional[str] = "image"
    overlay_style: Optional[str] = "photo_pure"
    art_style: Optional[str] = "auto"
    aspect_ratio: Optional[str] = "4:5"
    voice_mode: Optional[str] = "corporate"
    custom_visual_hint: Optional[str] = ""
    topic: Optional[str] = ""
    tone: Optional[str] = "visionario"
    content_objective: Optional[str] = "corporativo_sales"

class BrandDNAPayload(BaseModel):
    company_name: Optional[str] = "VisionAI"
    website_url: Optional[str] = "https://visionai.com.br"
    industry: Optional[str] = "Inteligência Artificial & Computação de Borda"
    target_audience: Optional[str] = "C-Levels, Diretores de TI, Heads de Operações"
    tone_of_voice: Optional[str] = "Visionário, Técnico, Pragmático"
    core_services: Optional[str] = None
    differentials: Optional[str] = None
    content_pillars: Optional[str] = None

class DeletePostPayload(BaseModel):
    post_urn: str

class GeneratePostPayload(BaseModel):
    topic: str
    format_type: str = "standard"
    tone: str = "visionario"
    media_type: Optional[str] = "image"
    voice_mode: Optional[str] = "corporate"
    content_objective: Optional[str] = "corporativo_sales"
    web_research: Optional[bool] = False
    overlay_style: Optional[str] = "photo_pure"
    art_style: Optional[str] = "auto"
    aspect_ratio: Optional[str] = "4:5"
    source_url: Optional[str] = ""

class ReviewPostPayload(BaseModel):
    draft: str

class AnalyticsAIPayload(BaseModel):
    analytics_data: dict

class ContentStrategyPayload(BaseModel):
    period_days: int = 30

class HashtagPayload(BaseModel):
    topic: str
    count: int = 8

class AnalyzeSinglePostPayload(BaseModel):
    content: str
    metrics: Optional[dict] = None

class MarkTrendUsedPayload(BaseModel):
    trend_id: Optional[int] = None
    topic: Optional[str] = None

class AIConfigPayload(BaseModel):
    text_provider: Optional[str] = None
    text_model: Optional[str] = None
    fast_model: Optional[str] = None
    image_provider: Optional[str] = None
    image_model: Optional[str] = None
    enable_thinking: Optional[bool] = None
    reasoning_effort: Optional[str] = None
    fallback_to_gemini: Optional[bool] = None
    nvidia_api_key: Optional[str] = None
    gemini_api_key: Optional[str] = None
    clear_nvidia_key: Optional[bool] = False
    clear_gemini_key: Optional[bool] = False
    sync_env: Optional[bool] = True

class AITestPayload(BaseModel):
    model_id: str
    api_key: Optional[str] = None

class LinkedInConfigPayload(BaseModel):
    client_id: Optional[str] = None
    client_secret: Optional[str] = None
    access_token: Optional[str] = None
    refresh_token: Optional[str] = None
    org_id: Optional[str] = None
    person_urn: Optional[str] = None
    api_version: Optional[str] = None
    sync_env: Optional[bool] = True

# ── Auth routes ─────────────────────────────────────────────────────────────
@app.post("/api/auth/login")
async def login(payload: LoginPayload, request: Request):
    if payload.username == ADMIN_USER and payload.password == ADMIN_PASS:
        request.session["authenticated"] = True
        request.session["role"] = "admin"
        return {"ok": True, "role": "admin", "message": "Login efectuado com sucesso"}
    if REVIEWER_PASS and payload.username == REVIEWER_USER and payload.password == REVIEWER_PASS:
        request.session["authenticated"] = True
        request.session["role"] = "reviewer"
        return {"ok": True, "role": "reviewer", "message": "Login de revisão (somente leitura) efectuado com sucesso"}
    raise HTTPException(status_code=401, detail="Credenciais inválidas")

@app.post("/api/auth/logout")
async def logout(request: Request):
    request.session.clear()
    return {"ok": True}

@app.get("/api/auth/status")
async def auth_status(request: Request):
    return {
        "authenticated": bool(request.session.get("authenticated")),
        "role": request.session.get("role", "admin") if request.session.get("authenticated") else None,
    }

# ── Health ──────────────────────────────────────────────────────────────────
@app.get("/api/health")
async def health():
    pub_cfg = ai.gateway.get_public_config()
    return {
        "status": "ok",
        "service": "VisionAI Corporate LinkedIn Manager",
        "org_id": li.org_id,
        "org_urn": li.org_urn,
        "gemini_model": ai.model,
        "ai_provider": pub_cfg.get("text_provider"),
        "text_model": pub_cfg.get("text_model"),
        "image_model": pub_cfg.get("image_model"),
        "nvidia_key_configured": pub_cfg.get("nvidia_key_configured"),
        "gemini_key_configured": pub_cfg.get("gemini_key_configured"),
        "timestamp": datetime.utcnow().isoformat(),
    }

# ── AI Gateway & API Keys Management ────────────────────────────────────────
@app.get("/api/ai/models")
async def get_ai_models(_: bool = Depends(require_auth)):
    return {
        "ok": True,
        "models": ai.gateway.get_catalog_with_status(),
        "config": ai.gateway.get_public_config(),
    }

@app.get("/api/ai/config")
async def get_ai_config(_: bool = Depends(require_auth)):
    return {
        "ok": True,
        "config": ai.gateway.get_public_config(),
    }

@app.post("/api/ai/config")
async def update_ai_config(payload: AIConfigPayload, _: bool = Depends(require_auth)):
    updates = payload.model_dump(exclude_none=True)
    sync_env = bool(updates.pop("sync_env", True))
    saved = ai.gateway.save_config(updates, sync_env=sync_env)
    ai.reload_gateway()
    return {
        "ok": True,
        "message": "Configuração de IA e API Keys atualizadas em tempo real (DB + .env)!",
        "config": saved,
    }

@app.post("/api/ai/test")
def test_ai_model(payload: AITestPayload, _: bool = Depends(require_auth)):
    return ai.gateway.test_model(payload.model_id, api_key_override=payload.api_key)

# ── LinkedIn Admin Configuration & OAuth ────────────────────────────────────
def _linkedin_redirect_uri(request: Request) -> str:
    public_url = os.getenv("PUBLIC_URL", "").strip().rstrip("/")
    if public_url:
        return f"{public_url}/api/linkedin/oauth/callback"
    return str(request.base_url).rstrip("/") + "/api/linkedin/oauth/callback"

@app.get("/api/linkedin/config")
async def get_linkedin_config(request: Request, _: bool = Depends(require_auth)):
    redirect_uri = _linkedin_redirect_uri(request)
    return {
        "ok": True,
        "config": li.get_public_config(),
        "oauth_redirect_uri": redirect_uri,
        "oauth_authorize_url": li.get_oauth_authorize_url(redirect_uri),
    }

@app.post("/api/linkedin/config")
async def update_linkedin_config(payload: LinkedInConfigPayload, _: bool = Depends(require_auth)):
    updates = payload.model_dump(exclude_none=True)
    sync_env = bool(updates.pop("sync_env", True))
    saved = li.save_config(updates, sync_env=sync_env)
    return {
        "ok": True,
        "message": "Configurações do LinkedIn salvas no volume persistente (/app/data) e aplicadas em tempo real!",
        "config": saved,
    }

@app.post("/api/linkedin/test")
def test_linkedin_connection(_: bool = Depends(require_auth)):
    return li.test_connection()

@app.post("/api/linkedin/refresh-token")
def refresh_linkedin_token(_: bool = Depends(require_auth)):
    return li.refresh_access_token()

@app.get("/api/linkedin/oauth/callback")
async def linkedin_oauth_callback(request: Request, code: Optional[str] = None, error: Optional[str] = None):
    if error or not code:
        return RedirectResponse(url=f"/ai-settings?linkedin_error={error or 'missing_code'}")
    res = li.exchange_oauth_code(code, _linkedin_redirect_uri(request))
    if res.get("ok"):
        return RedirectResponse(url="/ai-settings?linkedin=connected")
    return RedirectResponse(url="/ai-settings?linkedin_error=exchange_failed")

# ── LinkedIn PERFIL PESSOAL (App separado 245590406) ───────────────────────────────
class PersonalLinkedInConfigPayload(BaseModel):
    client_id: Optional[str] = None
    client_secret: Optional[str] = None
    access_token: Optional[str] = None
    refresh_token: Optional[str] = None
    api_version: Optional[str] = None


def _linkedin_personal_redirect_uri(request: Request) -> str:
    public_url = os.getenv("PUBLIC_URL", "").strip().rstrip("/") or "https://corp.visionai.com.br"
    return f"{public_url}/api/linkedin/personal/oauth/callback"


@app.get("/api/linkedin/personal/config")
def get_linkedin_personal_config(request: Request, _: bool = Depends(require_auth)):
    redirect_uri = _linkedin_personal_redirect_uri(request)
    return {
        "ok": True,
        "config": li_personal.get_public_config(),
        "oauth_redirect_uri": redirect_uri,
        "oauth_authorize_url": li_personal.get_oauth_authorize_url(redirect_uri),
        "scopes": li_personal.OAUTH_SCOPES,
    }


@app.post("/api/linkedin/personal/config")
def update_linkedin_personal_config(payload: PersonalLinkedInConfigPayload, _: bool = Depends(require_auth)):
    saved = li_personal.save_config(payload.model_dump(exclude_none=True), sync_env=True)
    return {"ok": True, "message": "Configuração do perfil pessoal salva com segurança.", "config": saved}


@app.post("/api/linkedin/personal/test")
def test_linkedin_personal(_: bool = Depends(require_auth)):
    return li_personal.test_connection()


@app.post("/api/linkedin/personal/refresh-token")
def refresh_linkedin_personal(_: bool = Depends(require_auth)):
    return li_personal.refresh_access_token()


@app.get("/api/linkedin/personal/oauth/callback")
def linkedin_personal_oauth_callback(request: Request, code: Optional[str] = None, error: Optional[str] = None):
    if error or not code:
        return RedirectResponse(url=f"/ai-settings?linkedin_personal_error={error or 'missing_code'}")
    res = li_personal.exchange_oauth_code(code, _linkedin_personal_redirect_uri(request))
    if res.get("ok"):
        return RedirectResponse(url="/ai-settings?linkedin_personal=connected")
    return RedirectResponse(url="/ai-settings?linkedin_personal_error=exchange_failed")

@app.get("/api/dashboard")
def dashboard(_: bool = Depends(require_auth)):
    summary = li.get_dashboard_summary()
    summary["page_stats"] = li.get_page_statistics_last_12m()
    try:
        with db_session() as db:
            drafts_count = db.query(PostDraft).count()
            scheduled_count = db.query(ScheduledPost).filter(ScheduledPost.status.in_(["PENDING", "pending"])).count()
            published_count = db.query(ScheduledPost).filter(ScheduledPost.status.in_(["PUBLISHED", "published"])).count()
        pending_approvals = sum(1 for it in governor.list_queue(limit=50) if it.get("status") == "pending")
        summary["pipeline"] = {
            "drafts": drafts_count,
            "scheduled": scheduled_count,
            "published": published_count,
            "pending_approvals": pending_approvals,
        }
    except Exception:
        summary["pipeline"] = {"drafts": 0, "scheduled": 0, "published": 0, "pending_approvals": 0}
    summary["ai_insight"] = ai.generate_dashboard_insight(summary)
    return summary

@app.get("/api/org")
def get_org(_: bool = Depends(require_auth)):
    return {"org": li.get_org_info(), "admins": li.get_org_admins()}

@app.get("/api/followers")
def get_followers(_: bool = Depends(require_auth)):
    count = li.get_follower_count()
    stats = li.get_follower_statistics()
    stats_data = stats.get("data", {}) if stats.get("ok") else {}
    total_count = li.resolve_follower_count(followers_res=count, stats_res=stats)
    ai_analysis = ai.analyze_followers(stats_data) if stats.get("ok") else ""
    return {
        "count": total_count,
        "statistics": stats_data,
        "ai_analysis": ai_analysis,
    }

@app.get("/api/analytics")
def get_analytics(_: bool = Depends(require_auth)):
    stats = li.get_share_statistics_last_12m()
    data = stats.get("data", {}) if stats.get("ok") else {}
    return {
        "raw": data,
        "source": stats.get("source", ""),
        "diagnostics": {
            "ok": bool(stats.get("ok")),
            "status": stats.get("status"),
            "error": (stats.get("error") or "")[:240] if not stats.get("ok") else "",
        },
        "ai_insights": ai.analyze_analytics(data),
    }

@app.get("/api/analytics/profile")
def get_profile_analytics(_: bool = Depends(require_auth)):
    views = li.get_profile_views()
    post_analytics = li.get_member_post_analytics()
    network = li.get_network_size()
    views_data = views.get("data", {}) if views.get("ok") else {}
    post_data = post_analytics.get("data", {}) if post_analytics.get("ok") else {}
    return {
        "profile_views": views_data,
        "followers_count": views_data.get("followers_count", 0),
        "post_analytics": post_data,
        "post_totals": post_data.get("totals", {}),
        "network_size": network.get("data", {}).get("firstDegreeSize", 0) if network.get("ok") else 0,
        "diagnostics": {
            "network_ok": bool(network.get("ok")),
            "followers_ok": bool(views.get("ok")),
            "post_analytics_ok": bool(post_analytics.get("ok")),
        },
    }

@app.get("/api/posts/published")
def get_published_posts(count: int = 20, _: bool = Depends(require_auth)):
    """Lista posts publicados/rascunhos na página corporativa do LinkedIn + histórico local."""
    res = li.get_org_posts(count=max(1, min(count, 50)))
    posts = list(res.get("posts", [])) if res.get("ok") else []

    # Complementa com posts publicados via agendador local que não tenham URN listado
    try:
        known_urns = {p.get("urn") for p in posts if p.get("urn")}
        with db_session() as db:
            local_pub = (
                db.query(ScheduledPost)
                .filter(ScheduledPost.status.in_(["published", "PUBLISHED"]))
                .order_by(ScheduledPost.scheduled_at.desc())
                .limit(20)
                .all()
            )
            for lp in local_pub:
                if lp.linkedin_urn and lp.linkedin_urn in known_urns:
                    continue
                posts.append({
                    "urn": lp.linkedin_urn or "",
                    "text": lp.post_text or "",
                    "created_at": int(lp.scheduled_at.timestamp() * 1000) if lp.scheduled_at else None,
                    "lifecycle_state": "PUBLISHED",
                    "visibility": "PUBLIC",
                    "url": f"https://www.linkedin.com/feed/update/{lp.linkedin_urn}" if lp.linkedin_urn else "",
                    "source": "local_scheduler",
                })
    except Exception:
        pass

    return {
        "ok": True,
        "linkedin_ok": bool(res.get("ok")),
        "source": res.get("source", ""),
        "count": len(posts),
        "posts": posts,
        "diagnostics": {
            "status": res.get("status"),
            "error": res.get("error", "") if not res.get("ok") else "",
        },
    }

@app.post("/api/posts")
def create_post(payload: PostPayload, _: bool = Depends(require_auth)):
    if payload.draft:
        result = li.create_org_post_draft(payload.text)
        # Persiste também como rascunho local para sempre aparecer na lista de rascunhos
        try:
            with db_session() as db:
                title = (payload.text or "").strip().split("\n")[0][:90] or "Rascunho manual"
                draft = PostDraft(
                    topic=title,
                    format_type="manual_draft",
                    tone="corporativo",
                    post_text=payload.text,
                    image_prompt="",
                    image_base64=payload.image_base64 or "",
                    model="manual",
                )
                db.add(draft)
                db.commit()
                result["local_draft_id"] = draft.id
        except Exception as e:
            print(f"Aviso ao salvar rascunho local: {e}")
    else:
        target = payload.target if payload.target in ("organization", "member") else "organization"
        client = li_personal if (target == "member" and li_personal.token) else li
        if payload.image_base64:
            is_video = payload.media_type == "video" or (payload.image_mime and "video" in payload.image_mime)
            if is_video:
                result = client.create_org_post_with_video(
                    text=payload.text,
                    video_b64=payload.image_base64,
                    video_mime=payload.image_mime or "video/mp4",
                    visibility=payload.visibility,
                    target=target,
                )
            else:
                result = client.create_org_post_with_image(
                    text=payload.text,
                    image_b64=payload.image_base64,
                    image_mime=payload.image_mime or "image/jpeg",
                    visibility=payload.visibility,
                    target=target,
                )
        else:
            result = client.create_org_post(payload.text, payload.visibility, target=target)
    return result

@app.delete("/api/posts")
async def delete_post(payload: DeletePostPayload, _: bool = Depends(require_auth)):
    result = li.delete_org_post(payload.post_urn)
    return result

@app.get("/api/brand/dna")
@app.get("/api/brand-dna")
async def get_brand_dna(_: bool = Depends(require_auth)):
    dna = get_brand_dna_dict()
    return {"ok": True, "dna": dna, **dna}

@app.post("/api/brand/dna")
@app.post("/api/brand-dna")
async def update_brand_dna(payload: BrandDNAPayload, _: bool = Depends(require_auth)):
    with db_session() as db:
        dna = db.query(BrandDNA).first()
        if not dna:
            dna = BrandDNA()
            db.add(dna)
        for field, value in payload.model_dump(exclude_none=True).items():
            setattr(dna, field, value)
        db.commit()
    return {"ok": True, "message": "Brand DNA atualizado e persistido com sucesso no banco de dados"}

@app.post("/api/ai/regenerate-media")
@app.post("/api/gemini/regenerate-media")
def regenerate_media(payload: RegenerateMediaPayload, _: bool = Depends(require_auth)):
    result = ai.regenerate_media_from_revised_text(
        revised_text=payload.revised_text,
        media_type=payload.media_type or "image",
        overlay_style=payload.overlay_style or "photo_pure",
        art_style=payload.art_style or "auto",
        aspect_ratio=payload.aspect_ratio or "4:5",
        voice_mode=payload.voice_mode or "corporate",
        custom_visual_hint=payload.custom_visual_hint or "",
        topic=payload.topic or "",
        tone=payload.tone or "visionario",
        content_objective=payload.content_objective or "corporativo_sales",
    )
    return {"ok": True, **result}

@app.post("/api/media/upload")
async def upload_custom_media(file: UploadFile = File(...), _: bool = Depends(require_auth)):
    import base64
    contents = await file.read()
    b64 = base64.b64encode(contents).decode("utf-8")
    mime = file.content_type or "image/jpeg"
    is_video = "video" in mime
    return {
        "ok": True,
        "filename": file.filename,
        "media_b64": b64,
        "media_mime": mime,
        "media_type": "video" if is_video else "image",
        "size_bytes": len(contents)
    }

@app.get("/api/ai/auto-topics")
@app.get("/api/gemini/auto-topics")
def gemini_auto_topics(category: Optional[str] = None, refresh: bool = False, _: bool = Depends(require_auth)):
    """Retorna sugestões de tópicos baseados no site da VisionAI (https://visionai.com.br/#servicos)."""
    topics = ai.get_auto_topics(category=category, force_refresh=refresh)
    return {"topics": topics, "model": ai.model, "category": category}

@app.get("/api/posts/drafts")
async def get_post_drafts(_: bool = Depends(require_auth)):
    with db_session() as db:
        drafts = db.query(PostDraft).order_by(PostDraft.created_at.desc()).limit(20).all()
        return [
            {
                "id": d.id,
                "topic": d.topic,
                "format_type": d.format_type,
                "tone": d.tone,
                "post_text": d.post_text,
                "image_prompt": d.image_prompt,
                "image_base64": d.image_base64,
                "model": d.model,
                "created_at": d.created_at.isoformat() if d.created_at else None,
            }
            for d in drafts
        ]

@app.delete("/api/posts/drafts/{draft_id}")
async def delete_post_draft(draft_id: int, _: bool = Depends(require_auth)):
    with db_session() as db:
        draft = db.query(PostDraft).filter_by(id=draft_id).first()
        if not draft:
            raise HTTPException(status_code=404, detail="Rascunho não encontrado")
        db.delete(draft)
        db.commit()
        return {"ok": True, "message": "Rascunho excluído com sucesso"}

@app.post("/api/ai/generate-post")
@app.post("/api/gemini/generate-post")
def gemini_generate_post(payload: GeneratePostPayload, _: bool = Depends(require_auth)):
    result = ai.generate_post(
        payload.topic,
        payload.format_type,
        payload.tone,
        media_type=payload.media_type or "image",
        voice_mode=payload.voice_mode or "corporate",
        content_objective=payload.content_objective or "corporativo_sales",
        web_research=payload.web_research if payload.web_research is not None else False,
        overlay_style=payload.overlay_style or "photo_pure",
        art_style=payload.art_style or "auto",
        aspect_ratio=payload.aspect_ratio or "4:5",
        source_url=payload.source_url or ""
    )

    try:
        with db_session() as db:
            draft = PostDraft(
                topic=payload.topic,
                format_type=payload.format_type,
                tone=payload.tone,
                post_text=result.get("content", ""),
                image_prompt=result.get("image_prompt", ""),
                image_base64=result.get("image_base64", ""),
                model=result.get("model", "")
            )
            db.add(draft)
            db.commit()
            result["draft_id"] = draft.id
        ai.mark_trend_used(topic=payload.topic)
    except Exception as e:
        print("Erro ao salvar post no banco:", e)

    return result

@app.post("/api/ai/review-post")
@app.post("/api/gemini/review-post")
def gemini_review_post(payload: ReviewPostPayload, _: bool = Depends(require_auth)):
    return ai.review_post(payload.draft)

@app.post("/api/ai/analyze-post")
@app.post("/api/gemini/analyze-post")
def gemini_analyze_post(payload: AnalyzeSinglePostPayload, _: bool = Depends(require_auth)):
    return {"analysis": ai.analyze_single_post(payload.content, payload.metrics), "model": ai.model}

@app.post("/api/ai/content-strategy")
@app.post("/api/gemini/content-strategy")
def gemini_content_strategy(payload: ContentStrategyPayload, _: bool = Depends(require_auth)):
    kpis = li.get_dashboard_summary().get("kpis", {})
    return ai.generate_content_strategy(kpis, payload.period_days)

@app.post("/api/ai/hashtags")
@app.post("/api/gemini/hashtags")
def gemini_hashtags(payload: HashtagPayload, _: bool = Depends(require_auth)):
    return {"hashtags": ai.generate_hashtags(payload.topic, payload.count), "topic": payload.topic, "model": ai.model}

@app.post("/api/ai/weekly-pack")
def generate_weekly_pack(posts_count: int = 3, _: bool = Depends(require_auth)):
    result = ai.generate_weekly_editorial_pack(posts_count=posts_count)
    # Salva os posts da semana automaticamente como rascunhos locais para não se perderem
    try:
        items = result.get("items") or []
        if items:
            with db_session() as db:
                for item in items:
                    draft = PostDraft(
                        topic=f"[{item.get('day_label', 'Semana')}] {(item.get('topic') or '')[:90]}",
                        format_type="weekly_pack",
                        tone=item.get("mix_label") or "70/20/10",
                        post_text=item.get("content") or "",
                        image_prompt=item.get("image_prompt") or "",
                        image_base64="",
                        model=item.get("model") or ai.model,
                    )
                    db.add(draft)
                    db.flush()
                    item["draft_id"] = draft.id
                db.commit()
    except Exception as e:
        print(f"Aviso ao persistir semana editorial em PostDraft: {e}")
    return result

@app.post("/api/ai/analyze-analytics")
@app.post("/api/gemini/analyze-analytics")
def gemini_analyze_analytics(payload: AnalyticsAIPayload, _: bool = Depends(require_auth)):
    return {"insights": ai.analyze_analytics(payload.analytics_data), "model": ai.model}

@app.post("/api/ai/analyze-followers")
@app.post("/api/gemini/analyze-followers")
def gemini_analyze_followers(payload: AnalyticsAIPayload, _: bool = Depends(require_auth)):
    return {"insights": ai.analyze_followers(payload.analytics_data), "model": ai.model}

# ── Novas Pydantic Models ───────────────────────────────────────────────────
class GenerateCarouselPayload(BaseModel):
    topic: str
    slides_count: Optional[int] = 5
    tone: Optional[str] = "engenharia_direta"
    content_objective: Optional[str] = "lideranca_pensamento"
    art_style: Optional[str] = "photo"
    overlay_style: Optional[str] = "swiss_light"
    target_audience: Optional[str] = ""
    web_research: Optional[bool] = False
    source_url: Optional[str] = ""

class PublishCarouselPayload(BaseModel):
    pdf_base64: str
    title: Optional[str] = "Carrossel Corporate"
    text: Optional[str] = ""

class SchedulePostPayload(BaseModel):
    topic: Optional[str] = ""
    text: str
    scheduled_at: str # YYYY-MM-DDTHH:MM:SS ou YYYY-MM-DD HH:MM
    image_base64: Optional[str] = None
    image_mime: Optional[str] = "image/jpeg"
    media_type: Optional[str] = "image"

# ── Background Scheduler Loop ────────────────────────────────────────────────
def scheduled_posts_worker():
    import time
    while True:
        try:
            with db_session() as db:
                now = datetime.utcnow()
                pending = db.query(ScheduledPost).filter(
                    ScheduledPost.status == "pending",
                    ScheduledPost.scheduled_at <= now
                ).all()
                for post in pending:
                    try:
                        if post.image_base64:
                            if post.media_type == "carousel" or (post.image_mime and "pdf" in post.image_mime):
                                res = li.publish_pdf_carousel(post.post_text, post.image_base64, title=post.topic or "Carrossel Corporate")
                            elif post.media_type == "video" or (post.image_mime and "video" in post.image_mime):
                                res = li.create_org_post_with_video(post.post_text, post.image_base64, post.image_mime)
                            else:
                                res = li.create_org_post_with_image(post.post_text, post.image_base64, post.image_mime)
                        else:
                            res = li.create_org_post(post.post_text)

                        if res.get("ok"):
                            post.status = "published"
                            post.published_urn = str(res.get("id", ""))
                        else:
                            post.status = "failed"
                            post.error_message = str(res.get("error", "Erro na publicação"))
                        db.commit()
                    except Exception as ex:
                        post.status = "failed"
                        post.error_message = str(ex)
                        db.commit()
        except Exception as e:
            print("Erro no worker de agendamento:", e)
        time.sleep(30)

threading.Thread(target=scheduled_posts_worker, daemon=True).start()


# ── Growth & Analytics Monitor Agent (inkling-2-small + fallback) ────────────
class ExecuteAgentActionPayload(BaseModel):
    topic: str
    objective: Optional[str] = "engenharia_campo"
    title: Optional[str] = ""


def growth_agent_daily_worker():
    import time
    time.sleep(120)
    while True:
        try:
            cfg = getattr(ai.gateway, "config", {}) or {}
            if (cfg.get("nvidia_api_key") or cfg.get("gemini_api_key")) and growth_agent.should_run_daily_audit():
                rep = growth_agent.run_audit(trigger="scheduled")
                governor.notify_audit_report(rep)
        except Exception as e:
            print(f"[GrowthAgent] Erro no worker diário: {e}")
        time.sleep(1800)


threading.Thread(target=growth_agent_daily_worker, daemon=True).start()


@app.get("/api/agent/audits")
def get_agent_audits(limit: int = 10, _: bool = Depends(require_auth)):
    history = growth_agent.list_audits(limit=max(1, min(limit, 30)))
    return {
        "ok": True,
        "agent": growth_agent.get_agent_info(),
        "latest": history[0] if history else None,
        "history": history,
    }


@app.post("/api/agent/run")
def run_agent_audit(_: bool = Depends(require_auth)):
    rep = growth_agent.run_audit(trigger="manual")
    tg = governor.notify_audit_report(rep)
    rep["telegram_notified"] = bool(tg.get("ok"))
    return rep


# ── Page Views, Comments Inbox, Governance Queue & Telegram Hub ──────────────
class CommentSuggestPayload(BaseModel):
    post_text: Optional[str] = ""
    comment_text: str


class CommentReplyPayload(BaseModel):
    post_urn: str
    reply_text: str
    as_org: Optional[bool] = True
    enqueue_only: Optional[bool] = False


class GovernanceEnqueuePayload(BaseModel):
    item_type: Optional[str] = "post_org"  # post_org | post_member | comment_reply
    title: Optional[str] = ""
    content: str
    media_type: Optional[str] = "image"
    image_base64: Optional[str] = ""
    image_mime: Optional[str] = "image/jpeg"
    target_urn: Optional[str] = ""
    source: Optional[str] = "studio"
    quality_score: Optional[str] = ""
    notify_telegram: Optional[bool] = True


class GovernanceDecisionPayload(BaseModel):
    action: str  # "publish" | "schedule" | "reject"


class TelegramConfigPayload(BaseModel):
    bot_token: Optional[str] = None
    chat_id: Optional[str] = None
    webhook_secret: Optional[str] = None
    enabled: Optional[bool] = None
    auto_notify_audits: Optional[bool] = None
    auto_notify_drafts: Optional[bool] = None


@app.get("/api/analytics/page-views")
def get_page_views(_: bool = Depends(require_auth)):
    return li.get_page_statistics_last_12m()


@app.get("/api/posts/comments")
def get_post_comments(post_urn: str, count: int = 20, _: bool = Depends(require_auth)):
    return li.get_post_comments(post_urn=post_urn, count=count)


@app.post("/api/posts/comments/suggest-reply")
def suggest_comment_reply(payload: CommentSuggestPayload, _: bool = Depends(require_auth)):
    dna = get_brand_dna_dict()
    prompt = (
        f"Você é o time técnico oficial da VisionAI ({dna.get('website_url', 'https://visionai.com.br')}).\n"
        "Escreva uma resposta curta (2 a 4 linhas), técnica, educada e sem clichê de vendas para o comentário abaixo no LinkedIn.\n"
        f"CONTEXTO DO POST: {(payload.post_text or '')[:350]}\n"
        f"COMENTÁRIO RECEBIDO: {payload.comment_text}\n"
        "Responda apenas com o texto pronto da resposta em PT-BR."
    )
    reply = ai.gateway.generate_text(prompt, temperature=0.5, max_tokens=260, tier="fast")
    return {"ok": True, "suggested_reply": (reply or "").strip()}


@app.post("/api/posts/comments/reply")
def reply_post_comment(payload: CommentReplyPayload, _: bool = Depends(require_auth)):
    if payload.enqueue_only:
        return governor.enqueue_approval(
            item_type="comment_reply",
            title=f"Resposta em {payload.post_urn[-12:]}",
            content=payload.reply_text,
            media_type="none",
            target_urn=payload.post_urn,
            source="comments_inbox",
            notify_telegram=True,
        )
    return li.reply_to_post_comment(payload.post_urn, payload.reply_text, as_org=bool(payload.as_org))


@app.get("/api/governance/queue")
def get_governance_queue(limit: int = 30, _: bool = Depends(require_auth)):
    items = governor.list_queue(limit=max(1, min(limit, 100)))
    return {
        "ok": True,
        "pending_count": sum(1 for it in items if it.get("status") == "pending"),
        "items": items,
    }


@app.post("/api/governance/queue")
def enqueue_governance_item(payload: GovernanceEnqueuePayload, _: bool = Depends(require_auth)):
    return governor.enqueue_approval(
        item_type=payload.item_type or "post_org",
        title=payload.title or (payload.content or "").split("\n")[0][:90],
        content=payload.content,
        media_type=payload.media_type or "image",
        image_base64=payload.image_base64 or "",
        image_mime=payload.image_mime or "image/jpeg",
        target_urn=payload.target_urn or "",
        source=payload.source or "studio",
        quality_score=payload.quality_score or "",
        notify_telegram=bool(payload.notify_telegram),
    )


@app.post("/api/governance/queue/{item_id}/decide")
def decide_governance_item(item_id: int, payload: GovernanceDecisionPayload, _: bool = Depends(require_auth)):
    return governor.decide_item(item_id=item_id, action=payload.action, decided_by="web_admin", li=li)


@app.get("/api/telegram/config")
def get_telegram_config(_: bool = Depends(require_auth)):
    return {"ok": True, "config": governor.get_public_config()}


@app.post("/api/telegram/config")
def save_telegram_config(payload: TelegramConfigPayload, _: bool = Depends(require_auth)):
    cfg = governor.save_config(payload.model_dump(exclude_none=True), sync_env=True)
    return {"ok": True, "config": cfg}


@app.post("/api/telegram/test")
def test_telegram_connection(_: bool = Depends(require_auth)):
    return governor.send_message(
        "✅ <b>VisionAI Governança conectada!</b>\n"
        "A partir de agora você receberá auditorias do Agente Monitor e previews com foto/vídeo para aprovação em 1 clique."
    )


@app.post("/api/telegram/register-webhook")
def register_telegram_webhook(request: Request, _: bool = Depends(require_auth)):
    proto = request.headers.get("x-forwarded-proto") or request.url.scheme or "https"
    host = request.headers.get("x-forwarded-host") or request.headers.get("host") or "corp.visionai.com.br"
    base_url = f"{proto}://{host}"
    return governor.register_webhook(base_url)


@app.post("/api/telegram/webhook")
async def telegram_webhook_endpoint(request: Request):
    secret_header = request.headers.get("X-Telegram-Bot-Api-Secret-Token", "")
    try:
        update = await request.json()
    except Exception:
        return JSONResponse({"ok": False, "error": "invalid_json"}, status_code=400)
    res = governor.handle_webhook_update(update=update, secret_header=secret_header, li=li, ai=ai)
    if res.get("status") == 403:
        return JSONResponse(res, status_code=403)
    return res


@app.post("/api/agent/execute-action")
def execute_agent_action(payload: ExecuteAgentActionPayload, _: bool = Depends(require_auth)):
    """Gera um rascunho corretivo a partir de uma recomendação do Agente Monitor (sem publicar sem aprovação)."""
    tone_map = {
        "engenharia_campo": "desmistificacao",
        "estudo_caso_factual": "estudo_de_caso",
        "convite_diagnostico": "diagnostico_executivo",
    }
    obj = payload.objective or "engenharia_campo"
    res = ai.generate_post(
        topic=payload.topic,
        format_type="insight",
        tone=tone_map.get(obj, "desmistificacao"),
        media_type="none",
        voice_mode="corporate",
        content_objective=obj,
        web_research=False,
        overlay_style="photo_pure",
        art_style="photo",
    )
    draft_id = None
    try:
        with db_session() as db:
            draft = PostDraft(
                topic=f"[Agente Monitor] {(payload.title or payload.topic)[:90]}",
                format_type="agent_action",
                tone=obj,
                post_text=res.get("content", ""),
                image_prompt=res.get("image_prompt", ""),
                image_base64="",
                model=res.get("model", ai.model),
            )
            db.add(draft)
            db.commit()
            draft_id = draft.id
    except Exception as e:
        print(f"[GrowthAgent] Aviso ao salvar rascunho da ação: {e}")

    return {"ok": True, "draft_id": draft_id, **res}

class SummarizeTrendPayload(BaseModel):
    title: str
    source_url: Optional[str] = ""
    source_name: Optional[str] = ""
    snippet: Optional[str] = ""


@app.post("/api/ai/trends/summarize")
def summarize_trend_article_route(payload: SummarizeTrendPayload, _: bool = Depends(require_auth)):
    return ai.summarize_trend_article(
        title=payload.title,
        source_url=payload.source_url or "",
        source_name=payload.source_name or "",
        snippet=payload.snippet or "",
    )


@app.get("/api/ai/web-trends")
@app.get("/api/gemini/web-trends")
def gemini_web_trends(query: Optional[str] = None, refresh: bool = False, _: bool = Depends(require_auth)):
    trends = ai.fetch_web_trends(query, force_refresh=refresh)
    return {"ok": True, **trends, "model": ai.model}

@app.get("/api/ai/trending-papers")
@app.get("/api/gemini/trending-papers")
def gemini_trending_papers(query: Optional[str] = None, _: bool = Depends(require_auth)):
    return ai.fetch_huggingface_trending_papers(query=query)

@app.post("/api/ai/web-trends/mark-used")
@app.post("/api/gemini/web-trends/mark-used")
def gemini_mark_trend_used(payload: MarkTrendUsedPayload, _: bool = Depends(require_auth)):
    marked = ai.mark_trend_used(payload.trend_id, payload.topic)
    return {"ok": True, "marked": marked}

@app.post("/api/ai/generate-carousel")
@app.post("/api/gemini/generate-carousel")
def gemini_generate_carousel(payload: GenerateCarouselPayload, _: bool = Depends(require_auth)):
    """Gera um carrossel em PDF multi-slide corporativo para o LinkedIn respeitando todas as regras de tom, estilo e marca."""
    try:
        res = ai.generate_carousel_pdf(
            topic=payload.topic,
            slide_count=payload.slides_count or 5,
            tone=payload.tone or "provocativo",
            content_objective=payload.content_objective or "lideranca_pensamento",
            art_style=payload.art_style or "tech_modern",
            overlay_style=payload.overlay_style or "cyberpunk_neon",
            target_audience=payload.target_audience or "",
            web_research=payload.web_research or False,
            source_url=payload.source_url or ""
        )
        return {"ok": True, **res, "model": ai.model}
    except Exception as e:
        import traceback
        traceback.print_exc()
        return JSONResponse({"ok": False, "detail": f"Erro ao gerar carrossel em PDF: {str(e)}"}, status_code=500)

@app.post("/api/posts/publish-carousel")
async def publish_carousel_now(payload: PublishCarouselPayload, _: bool = Depends(require_auth)):
    """Publica o PDF do carrossel imediatamente no LinkedIn."""
    if not payload.pdf_base64:
        raise HTTPException(status_code=400, detail="O código base64 do PDF do carrossel é obrigatório")
    title = payload.title or "Carrossel Corporate LinkedIn"
    text = payload.text if (payload.text and "Confira o carrossel completo em PDF" not in payload.text) else f"✦ {title}\n\nEstratégia executiva B2B e síntese prática de {title}.\n\nAnalisamos a fundo os pilares fundamentais de inovação, ganho operacional e ROI medido. Confira a análise detalhada no carrossel abaixo e compartilhe como sua empresa aborda esta transformação!"
    result = li.publish_pdf_carousel(text, payload.pdf_base64, title=title)
    if result.get("ok"):
        return {"ok": True, "urn": result.get("id"), "message": "Carrossel publicado no LinkedIn com sucesso!"}
    else:
        return JSONResponse({"ok": False, "detail": result.get("error", "Falha ao publicar carrossel")}, status_code=500)

@app.post("/api/brand/upload-document")
async def upload_document(file: UploadFile = File(...), _: bool = Depends(require_auth)):
    """Lê um PDF/Documento corporativo e desmembra em 3 a 5 posts B2B."""
    contents = await file.read()
    doc_text = ""
    if file.filename.lower().endswith(".pdf"):
        try:
            from pypdf import PdfReader
            import io
            reader = PdfReader(io.BytesIO(contents))
            for page in reader.pages:
                doc_text += page.extract_text() + "\n"
        except Exception as e:
            print(f"Erro ao extrair PDF via pypdf: {e}")
            doc_text = contents.decode("utf-8", errors="ignore")
    else:
        doc_text = contents.decode("utf-8", errors="ignore")

    res = ai.parse_document_to_posts(doc_text)
    return {"ok": True, "filename": file.filename, **res}

# ── Agendamento de Posts ────────────────────────────────────────────────────
@app.get("/api/posts/scheduled")
async def get_scheduled_posts(_: bool = Depends(require_auth)):
    with db_session() as db:
        posts = db.query(ScheduledPost).order_by(ScheduledPost.scheduled_at.asc()).all()
        return [
            {
                "id": p.id,
                "topic": p.topic,
                "post_text": p.post_text,
                "image_base64": p.image_base64,
                "image_mime": p.image_mime,
                "media_type": p.media_type,
                "scheduled_at": p.scheduled_at.isoformat(),
                "status": p.status,
                "published_urn": p.published_urn,
                "error_message": p.error_message,
                "created_at": p.created_at.isoformat() if p.created_at else None
            }
            for p in posts
        ]

@app.post("/api/posts/schedule")
async def schedule_post(payload: SchedulePostPayload, _: bool = Depends(require_auth)):
    with db_session() as db:
        clean_date_str = payload.scheduled_at.replace("Z", "").split(".")[0]
        dt = datetime.fromisoformat(clean_date_str)
        sp = ScheduledPost(
            topic=payload.topic or "Post Agendado",
            post_text=payload.text,
            image_base64=payload.image_base64,
            image_mime=payload.image_mime or "image/jpeg",
            media_type=payload.media_type or "image",
            scheduled_at=dt,
            status="pending"
        )
        db.add(sp)
        db.commit()
        db.refresh(sp)
        return {"ok": True, "id": sp.id, "scheduled_at": sp.scheduled_at.isoformat()}

@app.delete("/api/posts/scheduled/{post_id}")
async def cancel_scheduled_post(post_id: int, _: bool = Depends(require_auth)):
    with db_session() as db:
        sp = db.query(ScheduledPost).filter_by(id=post_id).first()
        if not sp:
            raise HTTPException(status_code=404, detail="Agendamento não encontrado")
        db.delete(sp)
        db.commit()
        return {"ok": True, "message": "Agendamento cancelado com sucesso"}

# ── Frontend SPA ────────────────────────────────────────────────────────────
@app.get("/")
@app.get("/dashboard")
@app.get("/posts")
@app.get("/analytics")
@app.get("/followers")
@app.get("/org")
@app.get("/studio")
@app.get("/calendar")
@app.get("/profile")
@app.get("/ai-settings")
def serve_spa():
    return FileResponse(os.path.join(BASE_DIR, "static", "index.html"))

# ── Nova interface MUI (beta), servida em /app ──────────────────────────────
# O build do frontend/ vai para static/app (ver frontend/README.md).
MUI_APP_DIR = os.path.join(BASE_DIR, "static", "app")
MUI_ASSETS_DIR = os.path.join(MUI_APP_DIR, "assets")

# Ficheiros com hash no nome podem ser cacheados; o index.html não.
if os.path.isdir(MUI_ASSETS_DIR):
    app.mount("/app/assets", StaticFiles(directory=MUI_ASSETS_DIR), name="mui-assets")


@app.get("/app")
@app.get("/app/{spa_path:path}")
def serve_mui_app(spa_path: str = ""):
    index_path = os.path.join(MUI_APP_DIR, "index.html")
    if not os.path.isfile(index_path):
        raise HTTPException(status_code=404, detail="Interface MUI indisponível")
    return FileResponse(index_path, headers={"Cache-Control": "no-cache"})

# ── Entry point ─────────────────────────────────────────────────────────────
if __name__ == "__main__":
    port = int(os.getenv("PORT", 8000))
    uvicorn.run("main:app", host="0.0.0.0", port=port, reload=False)
