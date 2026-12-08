from contextlib import contextmanager
from sqlalchemy import create_engine, Column, Integer, String, Text, DateTime, Boolean
from sqlalchemy.orm import declarative_base, sessionmaker
import datetime
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.getenv("DATA_DIR") or (os.path.join(BASE_DIR, "data") if os.path.isdir(os.path.join(BASE_DIR, "data")) else BASE_DIR)
os.makedirs(DATA_DIR, exist_ok=True)
DB_PATH = os.path.join(DATA_DIR, "visionai_corp_v2.db")

engine = create_engine(f"sqlite:///{DB_PATH}", connect_args={"check_same_thread": False, "timeout": 30})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

DEFAULT_BRAND_DNA = {
    "company_name": "VisionAI",
    "website_url": "https://visionai.com.br",
    "industry": "Engenharia de IA Aplicada, Visão Computacional & Edge AI",
    "target_audience": "Diretores de Operações, Gerentes Industriais, CTOs, Heads de TI e Líderes de Agronegócio, Logística, Varejo e Saúde no Brasil",
    "tone_of_voice": "Engenharia aplicada, direto, sóbrio, zero hype, orientado a operação real e resultados medidos",
    "core_services": (
        "1. Visão Computacional & Edge (RTSP/CCTV) — Fiscalização automática de EPIs, áreas restritas, logística/paletes e mapas de calor nas câmeras já instaladas, com latência <50ms.\n"
        "2. Monitoramento Agro-Industrial na Borda (Offline) — Detecção precoce de pragas e estresse hídrico via drone/câmera (+15% produtividade na safra, menos defensivos) e manutenção preditiva sem depender de internet.\n"
        "3. Automação Conversacional & Voz (WhatsApp/ERP) — Agentes multimodais 24/7 (áudio, foto, texto e documentos com 95% de precisão na triagem) integrados ao ERP/CRM, substituindo URAs engessadas.\n"
        "4. Realidade Estendida & Acessibilidade (Meta Quest 3 / Unity XR) — Simulações sensoriais de liderança e neurodiversidade, treinamentos de alto risco e acessibilidade indoor sem GPS.\n"
        "5. Aplicativos, Portais & Soluções de IA sob Medida — Apps ponta a ponta, dashboards operacionais unificados substituindo planilhas e agentes especialistas embarcados em sistemas legados.\n"
        "6. Treinamentos Corporativos & Capacitação Aplicada em IA — Workshops in-company mão na massa sobre processos reais, engenharia de agentes e governança LGPD."
    ),
    "differentials": (
        "Engenharia de IA desenvolvida no Brasil; software rodando na infraestrutura do cliente sem troca de hardware; "
        "produção monitorada 24/7 em 6 semanas (Semana 1 Diagnóstico nos dados reais → Semana 3 Piloto assistido → Semana 6 Produção); "
        "99,8% precisão, <50ms Edge local, LGPD sem vendor lock-in."
    ),
    "content_pillars": "Visão Computacional na Operação Real, Edge AI Offline, Automação WhatsApp/ERP, Realidade Estendida (XR), Engenharia de Apps/IA sob Medida e Capacitação Corporativa.",
}


@contextmanager
def db_session():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_brand_dna_dict() -> dict:
    """Single source of truth for BrandDNA with fallback to DEFAULT_BRAND_DNA."""
    try:
        with db_session() as db:
            dna = db.query(BrandDNA).first()
            if dna:
                return {
                    key: getattr(dna, key) or default_val
                    for key, default_val in DEFAULT_BRAND_DNA.items()
                }
    except Exception as e:
        print(f"Aviso ao carregar BrandDNA do DB: {e}")
    return dict(DEFAULT_BRAND_DNA)

class ScrapedKnowledge(Base):
    __tablename__ = "scraped_knowledge"
    
    id = Column(Integer, primary_key=True, index=True)
    category = Column(String, index=True) # "institucional", "produtos", etc
    content = Column(Text)
    url = Column(String)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)

class BrandDNA(Base):
    __tablename__ = "brand_dna"
    
    id = Column(Integer, primary_key=True, index=True)
    company_name = Column(String, default="VisionAI")
    website_url = Column(String, default="https://visionai.com.br")
    industry = Column(String, default="Inteligência Artificial & Computação de Borda")
    target_audience = Column(String, default="C-Levels, Diretores de TI, Heads de Operações e Gestores Industriais")
    tone_of_voice = Column(String, default="Visionário, Técnico, Pragmático e Orientado a ROI")
    core_services = Column(Text)
    differentials = Column(Text)
    content_pillars = Column(Text)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)

class PostDraft(Base):
    __tablename__ = "post_drafts"
    
    id = Column(Integer, primary_key=True, index=True)
    topic = Column(String)
    format_type = Column(String)
    tone = Column(String)
    post_text = Column(Text)
    image_prompt = Column(Text)
    image_base64 = Column(Text)
    media_type = Column(String, default="image") # "image", "video", "custom"
    media_mime = Column(String, default="image/jpeg")
    model = Column(String)
    source_url = Column(String, nullable=True)
    source_name = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

class ScheduledPost(Base):
    __tablename__ = "scheduled_posts"
    
    id = Column(Integer, primary_key=True, index=True)
    topic = Column(String)
    post_text = Column(Text)
    image_base64 = Column(Text)
    image_mime = Column(String, default="image/jpeg")
    media_type = Column(String, default="image") # "image", "video", "carousel"
    scheduled_at = Column(DateTime, index=True)
    status = Column(String, default="pending") # "pending", "published", "failed"
    published_urn = Column(String, nullable=True)
    error_message = Column(Text, nullable=True)
    source_url = Column(String, nullable=True)
    source_name = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

class WebTrendItem(Base):
    __tablename__ = "web_trend_items"
    
    id = Column(Integer, primary_key=True, index=True)
    title = Column(String, index=True)
    category = Column(String)
    summary = Column(Text)
    impact_b2b = Column(Text)
    suggested_topic = Column(String)
    source_url = Column(String, nullable=True)
    used = Column(Boolean, default=False, index=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

class AIConfig(Base):
    __tablename__ = "ai_config"

    id = Column(Integer, primary_key=True, index=True)
    text_provider = Column(String, default="nvidia")  # "nvidia" | "gemini"
    text_model = Column(String, default="mistralai/mistral-large-4-1t-a52b")
    fast_model = Column(String, default="nvidia/nemotron-3.5-lightning-30b-a3b")
    image_provider = Column(String, default="nvidia")  # "nvidia" | "gemini"
    image_model = Column(String, default="black-forest-labs/flux.2-klein-4b")
    enable_thinking = Column(Boolean, default=False)
    reasoning_effort = Column(String, default="medium")  # "low" | "medium" | "high"
    fallback_to_gemini = Column(Boolean, default=True)
    nvidia_api_key = Column(Text, default="")
    gemini_api_key = Column(Text, default="")
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)


class LinkedInConfig(Base):
    __tablename__ = "linkedin_config"

    id = Column(Integer, primary_key=True, index=True)
    client_id = Column(String, default="")
    client_secret = Column(Text, default="")
    access_token = Column(Text, default="")
    refresh_token = Column(Text, default="")
    org_id = Column(String, default="106355456")
    person_urn = Column(String, default="urn:li:person:7y8dp014B6")
    api_version = Column(String, default="202604")
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)


class AgentAuditReport(Base):
    __tablename__ = "agent_audit_reports"

    id = Column(Integer, primary_key=True, index=True)
    trigger = Column(String, default="manual")  # "manual" | "scheduled"
    primary_model = Column(String, default="thinkingmachines/inkling-2-small")
    model_used = Column(String, default="")
    fallback_used = Column(Boolean, default=False)
    health_score = Column(Integer, default=0)  # 0..100
    summary = Column(Text, default="")
    diagnosis_json = Column(Text, default="[]")
    actions_json = Column(Text, default="[]")
    metrics_snapshot_json = Column(Text, default="{}")
    created_at = Column(DateTime, default=datetime.datetime.utcnow)


class PersonalLinkedInConfig(Base):
    __tablename__ = "linkedin_personal_config"

    id = Column(Integer, primary_key=True, index=True)
    client_id = Column(String, default="")
    client_secret = Column(Text, default="")
    access_token = Column(Text, default="")
    refresh_token = Column(Text, default="")
    person_urn = Column(String, default="")
    api_version = Column(String, default="202604")
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)


class TelegramConfig(Base):
    __tablename__ = "telegram_config"

    id = Column(Integer, primary_key=True, index=True)
    bot_token = Column(Text, default="")
    chat_id = Column(String, default="")
    webhook_secret = Column(String, default="")
    enabled = Column(Boolean, default=True)
    auto_notify_audits = Column(Boolean, default=True)
    auto_notify_drafts = Column(Boolean, default=True)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)


class ApprovalQueueItem(Base):
    __tablename__ = "approval_queue"

    id = Column(Integer, primary_key=True, index=True)
    item_type = Column(String, default="post_org")  # "post_org" | "post_member" | "comment_reply"
    status = Column(String, default="pending")  # "pending" | "approved" | "published" | "rejected" | "failed"
    title = Column(String, default="")
    content = Column(Text, default="")
    media_type = Column(String, default="image")  # "image" | "video" | "none"
    image_base64 = Column(Text, default="")
    image_mime = Column(String, default="image/jpeg")
    target_urn = Column(String, default="")  # post_urn for comment_reply
    source = Column(String, default="studio")  # "growth_agent" | "weekly_pack" | "studio" | "comments_inbox"
    quality_score = Column(String, default="")
    telegram_message_id = Column(String, default="")
    published_urn = Column(String, default="")
    error_message = Column(Text, default="")
    decided_by = Column(String, default="")  # "web_admin" | "telegram"
    decided_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)


def init_db():
    try:
        Base.metadata.create_all(bind=engine)
        # Garante a existência do registro padrão do BrandDNA da VizionAI
        db = SessionLocal()
        try:
            b = db.query(BrandDNA).first()
            if not b:
                default_services = (
                    "1. Computação de Borda & Visão Computacional (Edge-AI em câmeras industriais e sensores)\n"
                    "2. Automação de Processos com Agentes LLM B2B e RAG Enterprise\n"
                    "3. EdTech AI (Plataformas inteligentes de capacitação e ensino adaptativo)\n"
                    "4. Data Analytics & Inteligência Preditiva para Tomada de Decisão\n"
                    "5. Governança, Segurança e Guardrails de Privacidade (LGPD em IA)\n"
                    "6. Integração Cloud & Hybrid com Pipelines de Baixa Latência"
                )
                b = BrandDNA(
                    company_name="VizionAI",
                    website_url="https://visionai.com.br",
                    industry="Inteligência Artificial Corporativa, Visão Computacional & EdTech AI",
                    target_audience="C-Levels, Diretores de Tecnologia (CTO/CIO), Heads de Inovação e Gerentes de Operações",
                    tone_of_voice="Visionário, Altamente Técnico, Didático, Pragmático e Focado em ROI Corporativo",
                    core_services=default_services,
                    differentials="Soluções proprietárias integrando Edge-AI, LLMs locais com RAG avançado, plataformas adaptativas EdTech e modelos de Visão Computacional de altíssima precisão.",
                    content_pillars="Casos de Uso B2B, Inovações Acadêmicas Traduzidas para Negócios, ROI em IA, Computação de Borda e EdTech AI."
                )
                db.add(b)
                db.commit()
        except Exception as err:
            db.rollback()
            print(f"Aviso no seed do BrandDNA: {err}")
        finally:
            db.close()
    except Exception as e:
        print(f"Warning: init_db encounter: {e}")

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
