"""
Multi-Provider LLM & Image Gateway for VisionAI Corporate LinkedIn Manager.
Supports NVIDIA Build / NIM (Chat, Reasoning, Multimodal, GenAI Image) and Google Gemini,
with automatic per-model payload adaptation, fallback chains, and runtime API key hot-reload.
"""

import os
import re
import time
import base64
import requests
from typing import Optional, Dict, Any, List, Tuple

NVIDIA_CHAT_URL = "https://integrate.api.nvidia.com/v1/chat/completions"
NVIDIA_MODELS_URL = "https://integrate.api.nvidia.com/v1/models"
NVIDIA_GENAI_IMAGE_BASE = "https://ai.api.nvidia.com/v1/genai"

# ── Verified Catalog from https://build.nvidia.com/models + Google Gemini ────
MODEL_CATALOG: List[Dict[str, Any]] = [
    # ── NVIDIA Flagship Text / Reasoning / Multimodal ────────────────────────
    {
        "id": "mistralai/mistral-large-4-1t-a52b",
        "label": "Mistral Large 4 (1T MoE · PT-BR & JSON)",
        "provider": "nvidia",
        "modality": "text",
        "tier": "flagship",
        "adapter": "nvidia_chat",
        "reasoning_style": "mistral_effort",
        "supports_vision": True,
        "supports_json_mode": True,
        "free_endpoint": True,
        "context_window": "262K",
    },
    {
        "id": "thinkingmachines/inkling-2-small",
        "label": "Thinking Machines Inkling 2 Small (594B MoE · Agente 1M)",
        "provider": "nvidia",
        "modality": "text",
        "tier": "flagship",
        "adapter": "nvidia_chat",
        "reasoning_style": "none",
        "supports_vision": True,
        "supports_json_mode": True,
        "free_endpoint": True,
        "context_window": "1M",
    },
    {
        "id": "nvidia/nemotron-3.5-super-vl-120b-a12b",
        "label": "NVIDIA Nemotron 3.5 Super VL (120B MoE · Multimodal)",
        "provider": "nvidia",
        "modality": "text",
        "tier": "flagship",
        "adapter": "nvidia_chat",
        "reasoning_style": "nemotron_thinking",
        "supports_vision": True,
        "supports_json_mode": True,
        "free_endpoint": True,
        "context_window": "262K",
    },
    {
        "id": "nvidia/nemotron-3-ultra-550b-a55b",
        "label": "NVIDIA Nemotron 3 Ultra (550B MoE · Raciocínio Profundo)",
        "provider": "nvidia",
        "modality": "text",
        "tier": "flagship",
        "adapter": "nvidia_chat",
        "reasoning_style": "nemotron_thinking",
        "supports_vision": False,
        "supports_json_mode": True,
        "free_endpoint": True,
        "context_window": "128K",
    },
    {
        "id": "moonshotai/kimi-k3.1-pro",
        "label": "Moonshot Kimi K3.1 Pro (1M Contexto)",
        "provider": "nvidia",
        "modality": "text",
        "tier": "flagship",
        "adapter": "nvidia_chat",
        "reasoning_style": "none",
        "supports_vision": False,
        "supports_json_mode": True,
        "free_endpoint": True,
        "context_window": "1M",
    },
    {
        "id": "stepfun-ai/step-5-preview",
        "label": "StepFun Step 5 Preview (Multimodal · 1M Contexto)",
        "provider": "nvidia",
        "modality": "text",
        "tier": "flagship",
        "adapter": "nvidia_chat",
        "reasoning_style": "none",
        "supports_vision": True,
        "supports_json_mode": True,
        "free_endpoint": True,
        "context_window": "1M",
    },
    # ── NVIDIA Fast / High-Throughput Models ─────────────────────────────────
    {
        "id": "nvidia/nemotron-3.5-lightning-30b-a3b",
        "label": "NVIDIA Nemotron 3.5 Lightning (30B A3B · Rápido)",
        "provider": "nvidia",
        "modality": "text",
        "tier": "fast",
        "adapter": "nvidia_chat",
        "reasoning_style": "nemotron_thinking",
        "reasoning_budget": 4096,
        "supports_vision": False,
        "supports_json_mode": True,
        "free_endpoint": True,
        "context_window": "128K",
    },
    {
        "id": "z-ai/glm-5.3-flash",
        "label": "Z.ai GLM-5.3 Flash (Multimodal · Rápido)",
        "provider": "nvidia",
        "modality": "text",
        "tier": "fast",
        "adapter": "nvidia_chat",
        "reasoning_style": "none",
        "supports_vision": True,
        "supports_json_mode": True,
        "free_endpoint": True,
        "context_window": "128K",
    },
    {
        "id": "minimaxai/minimax-m3.1-flash",
        "label": "MiniMax M3.1 Flash (Multimodal · Agêntico)",
        "provider": "nvidia",
        "modality": "text",
        "tier": "fast",
        "adapter": "nvidia_chat",
        "reasoning_style": "none",
        "supports_vision": True,
        "supports_json_mode": True,
        "free_endpoint": True,
        "context_window": "128K",
    },
    {
        "id": "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning",
        "label": "NVIDIA Nemotron 3 Nano Omni Reasoning (30B A3B)",
        "provider": "nvidia",
        "modality": "text",
        "tier": "fast",
        "adapter": "nvidia_chat",
        "reasoning_style": "nemotron_thinking",
        "supports_vision": False,
        "supports_json_mode": True,
        "free_endpoint": True,
        "context_window": "128K",
    },
    {
        "id": "nvidia/nemotron-3.5-bolt-e4b",
        "label": "NVIDIA Nemotron 3.5 Bolt (Compacto · Ultra-Rápido)",
        "provider": "nvidia",
        "modality": "text",
        "tier": "fast",
        "adapter": "nvidia_chat",
        "reasoning_style": "nemotron_thinking",
        "supports_vision": False,
        "supports_json_mode": True,
        "free_endpoint": True,
        "context_window": "64K",
    },
    {
        "id": "google/gemma-3-12b-it",
        "label": "Google Gemma 3 12B (via NVIDIA Free Endpoint)",
        "provider": "nvidia",
        "modality": "text",
        "tier": "fast",
        "adapter": "nvidia_chat",
        "reasoning_style": "none",
        "supports_vision": False,
        "supports_json_mode": False,
        "free_endpoint": True,
        "context_window": "128K",
    },
    {
        "id": "nvidia/riva-translate-4b-instruct-v2",
        "label": "NVIDIA Riva Translate 4B v2 (Especialista Tradução)",
        "provider": "nvidia",
        "modality": "text",
        "tier": "fast",
        "adapter": "nvidia_chat",
        "reasoning_style": "none",
        "supports_vision": False,
        "supports_json_mode": False,
        "free_endpoint": True,
        "context_window": "32K",
    },
    {
        "id": "poolside/laguna-xs-2.1",
        "label": "Poolside Laguna XS 2.1 (33B MoE · Técnico/Código)",
        "provider": "nvidia",
        "modality": "text",
        "tier": "fast",
        "adapter": "nvidia_chat",
        "reasoning_style": "none",
        "supports_vision": False,
        "supports_json_mode": True,
        "free_endpoint": True,
        "context_window": "128K",
    },
    {
        "id": "thinkingmachines/inkling-2-small",
        "label": "ThinkingMachines Inkling 2 Small",
        "provider": "nvidia",
        "modality": "text",
        "tier": "fast",
        "adapter": "nvidia_chat",
        "reasoning_style": "none",
        "supports_vision": False,
        "supports_json_mode": True,
        "free_endpoint": True,
        "context_window": "128K",
    },
    # ── Google Gemini Text Models ────────────────────────────────────────────
    {
        "id": "gemini-2.5-flash",
        "label": "Google Gemini 2.5 Flash (Pago · Suporta Google Search)",
        "provider": "gemini",
        "modality": "text",
        "tier": "fast",
        "adapter": "gemini_text",
        "reasoning_style": "none",
        "supports_vision": True,
        "supports_json_mode": True,
        "supports_grounding": True,
        "free_endpoint": False,
        "context_window": "1M",
    },
    {
        "id": "gemini-3-pro-preview",
        "label": "Google Gemini 3 Pro Preview (Pago)",
        "provider": "gemini",
        "modality": "text",
        "tier": "flagship",
        "adapter": "gemini_text",
        "reasoning_style": "none",
        "supports_vision": True,
        "supports_json_mode": True,
        "supports_grounding": True,
        "free_endpoint": False,
        "context_window": "1M",
    },
    {
        "id": "gemini-3.5-flash",
        "label": "Google Gemini 3.5 Flash (Pago)",
        "provider": "gemini",
        "modality": "text",
        "tier": "flagship",
        "adapter": "gemini_text",
        "reasoning_style": "none",
        "supports_vision": True,
        "supports_json_mode": True,
        "supports_grounding": True,
        "free_endpoint": False,
        "context_window": "1M",
    },
    # ── NVIDIA GenAI Image Generation Models ─────────────────────────────────
    {
        "id": "black-forest-labs/flux.2-klein-4b",
        "label": "NVIDIA FLUX.2 Klein 4B (4 steps · Ultra-Rápido)",
        "provider": "nvidia",
        "modality": "image",
        "tier": "image",
        "adapter": "nvidia_genai_image",
        "default_steps": 4,
        "default_width": 1024,
        "default_height": 1024,
        "free_endpoint": True,
    },
    {
        "id": "black-forest-labs/flux-3-image-klein",
        "label": "NVIDIA FLUX 3 Image Klein (50 steps · Alta Qualidade)",
        "provider": "nvidia",
        "modality": "image",
        "tier": "image",
        "adapter": "nvidia_genai_image",
        "default_steps": 50,
        "default_width": 1024,
        "default_height": 1024,
        "free_endpoint": True,
    },
    # ── Google Gemini Image Generation Models ────────────────────────────────
    {
        "id": "gemini-2.5-flash-image",
        "label": "Google Gemini 2.5 Flash Image (Pago)",
        "provider": "gemini",
        "modality": "image",
        "tier": "image",
        "adapter": "gemini_image",
        "free_endpoint": False,
    },
    {
        "id": "gemini-3.1-flash-image",
        "label": "Google Gemini 3.1 Flash Image (Pago)",
        "provider": "gemini",
        "modality": "image",
        "tier": "image",
        "adapter": "gemini_image",
        "free_endpoint": False,
    },
]

CATALOG_BY_ID: Dict[str, Dict[str, Any]] = {m["id"]: m for m in MODEL_CATALOG}


def mask_secret(secret: Optional[str]) -> str:
    """Never expose raw API keys in UI or logs; returns masked preview only."""
    if not secret:
        return ""
    s = secret.strip()
    if len(s) <= 8:
        return "••••••••"
    return f"{s[:6]}••••••{s[-4:]}"


def sanitize_key(raw: Optional[str], env_name: str = "") -> str:
    if not raw:
        return ""
    val = raw.strip().strip("'").strip('"')
    if env_name and f"{env_name}=" in val:
        val = val.split(f"{env_name}=")[-1].strip().strip("'").strip('"')
    # Strip any newlines to prevent .env injection
    val = val.replace("\r", "").replace("\n", "").strip()
    return val


def update_env_file(env_path: str, updates: Dict[str, str]) -> bool:
    """Safely updates or appends key=value pairs in a .env file without clobbering other vars."""
    if not updates:
        return True
    try:
        lines: List[str] = []
        if os.path.exists(env_path):
            with open(env_path, "r", encoding="utf-8") as f:
                lines = f.read().splitlines()

        remaining = {k: sanitize_key(v, k) for k, v in updates.items() if k}
        new_lines: List[str] = []
        for line in lines:
            stripped = line.strip()
            if not stripped or stripped.startswith("#") or "=" not in line:
                new_lines.append(line)
                continue
            key_part = line.split("=", 1)[0].strip()
            if key_part in remaining:
                new_lines.append(f"{key_part}={remaining.pop(key_part)}")
            else:
                new_lines.append(line)

        for k, v in remaining.items():
            new_lines.append(f"{k}={v}")

        os.makedirs(os.path.dirname(os.path.abspath(env_path)), exist_ok=True)
        tmp_path = f"{env_path}.tmp"
        with open(tmp_path, "w", encoding="utf-8") as f:
            f.write("\n".join(new_lines) + "\n")
        os.replace(tmp_path, env_path)
        return True
    except Exception as e:
        print(f"Aviso ao atualizar arquivo .env ({env_path}): {e}")
        return False


def resolve_model_spec(model_id: str, fallback_modality: str = "text") -> Dict[str, Any]:
    """
    Returns metadata & adapter rules for any catalog or custom model ID.
    Automatically infers the right adapter for custom NVIDIA/Gemini slugs.
    """
    if model_id in CATALOG_BY_ID:
        return CATALOG_BY_ID[model_id]

    lower = (model_id or "").lower()
    if lower.startswith("gemini") or lower.startswith("models/gemini"):
        is_img = "image" in lower or fallback_modality == "image"
        return {
            "id": model_id,
            "label": model_id,
            "provider": "gemini",
            "modality": "image" if is_img else "text",
            "adapter": "gemini_image" if is_img else "gemini_text",
            "reasoning_style": "none",
            "supports_json_mode": not is_img,
            "supports_grounding": not is_img,
        }

    # Custom NVIDIA Build model slug
    if "flux" in lower or "stable-diffusion" in lower or fallback_modality == "image":
        return {
            "id": model_id,
            "label": model_id,
            "provider": "nvidia",
            "modality": "image",
            "adapter": "nvidia_genai_image",
            "default_steps": 4 if "klein-4b" in lower or "schnell" in lower else 30,
            "default_width": 1024,
            "default_height": 1024,
        }

    reasoning_style = "none"
    if "nemotron" in lower:
        reasoning_style = "nemotron_thinking"
    elif "mistral-large" in lower:
        reasoning_style = "mistral_effort"

    return {
        "id": model_id,
        "label": model_id,
        "provider": "nvidia",
        "modality": "text",
        "adapter": "nvidia_chat",
        "reasoning_style": reasoning_style,
        "supports_json_mode": True,
    }


def strip_thinking_tags(text: str) -> str:
    """Removes <think>...</think> reasoning blocks if a model emits them inline."""
    if not text:
        return ""
    cleaned = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL | re.IGNORECASE)
    return cleaned.strip()


def parse_llm_json(raw_text: str, expect: Optional[str] = None):
    """
    Single deterministic JSON extractor for LLM outputs.
    Strips markdown fences, <think> blocks, citation brackets ([1]), and trailing commas,
    then extracts the requested JSON container ("object", "array", or auto).
    """
    import json

    if not raw_text or not isinstance(raw_text, str):
        return None

    clean = strip_thinking_tags(raw_text)
    clean = re.sub(r"^```(?:json|text|markdown)?\s*", "", clean, flags=re.IGNORECASE)
    clean = re.sub(r"\s*```$", "", clean).strip()
    clean = re.sub(r"\[\d+\]", "", clean)

    def _try_loads(candidate: str):
        if not candidate:
            return None
        for text_variant in (
            candidate,
            re.sub(r",(?=\s*[\}\]])", "", candidate),
            re.sub(r"[\r\n\t]+", " ", re.sub(r",(?=\s*[\}\]])", "", candidate)),
        ):
            try:
                parsed = json.loads(text_variant, strict=False)
                if expect == "array" and not isinstance(parsed, list):
                    continue
                if expect == "object" and not isinstance(parsed, dict):
                    continue
                return parsed
            except json.JSONDecodeError:
                continue
        return None

    direct = _try_loads(clean)
    if direct is not None:
        return direct

    pairs = [("[", "]"), ("{", "}")] if expect == "array" else [("{", "}"), ("[", "]")]
    for open_ch, close_ch in pairs:
        start = clean.find(open_ch)
        if start == -1:
            continue
        end = clean.rfind(close_ch)
        if end > start:
            parsed = _try_loads(clean[start:end + 1])
            if parsed is not None:
                return parsed
        elif open_ch == "[":
            last_obj = clean.rfind("}")
            if last_obj > start:
                parsed = _try_loads(clean[start:last_obj + 1] + "]")
                if parsed is not None:
                    return parsed

    return None


class LLMGateway:
    """
    Unified multi-provider gateway with per-model API adaptation.
    Reads runtime configuration from DB (AIConfig) with fallback to env vars,
    and hot-reloads whenever the user changes models or API keys in the UI.
    """

    def __init__(self, env_path: Optional[str] = None):
        from database import DATA_DIR
        self.env_path = env_path or os.path.join(DATA_DIR, ".env")
        self.last_used_model: str = ""
        self.last_used_provider: str = ""
        self._gemini_client = None
        self._gemini_key_cached: str = ""
        self.config: Dict[str, Any] = {}
        self.reload_config()

    def _load_db_config(self) -> Optional[Dict[str, Any]]:
        try:
            from database import SessionLocal, AIConfig
            db = SessionLocal()
            try:
                cfg = db.query(AIConfig).first()
                if not cfg:
                    return None
                return {
                    "text_provider": cfg.text_provider or "nvidia",
                    "text_model": cfg.text_model or "mistralai/mistral-large-4-1t-a52b",
                    "fast_model": cfg.fast_model or "nvidia/nemotron-3.5-lightning-30b-a3b",
                    "image_provider": cfg.image_provider or "nvidia",
                    "image_model": cfg.image_model or "black-forest-labs/flux.2-klein-4b",
                    "enable_thinking": bool(cfg.enable_thinking),
                    "reasoning_effort": cfg.reasoning_effort or "medium",
                    "fallback_to_gemini": bool(cfg.fallback_to_gemini),
                    "nvidia_api_key": sanitize_key(cfg.nvidia_api_key, "NVIDIA_API_KEY"),
                    "gemini_api_key": sanitize_key(cfg.gemini_api_key, "GEMINI_API_KEY"),
                }
            finally:
                db.close()
        except Exception as e:
            print(f"Aviso ao carregar AIConfig do DB: {e}")
            return None

    def reload_config(self) -> Dict[str, Any]:
        """Reloads active models & keys from SQLite + env vars and refreshes clients."""
        db_cfg = self._load_db_config() or {}

        env_nvidia = sanitize_key(os.getenv("NVIDIA_API_KEY") or os.getenv("NVIDIA_NIM_API_KEY") or "", "NVIDIA_API_KEY")
        env_gemini = sanitize_key(os.getenv("GEMINI_API_KEY") or os.getenv("GEMINI_KEY") or "", "GEMINI_API_KEY")

        raw_db_nv = db_cfg.get("nvidia_api_key")
        raw_db_gm = db_cfg.get("gemini_api_key")
        nvidia_key = "" if raw_db_nv == "__DISABLED__" else (raw_db_nv or env_nvidia)
        gemini_key = "" if raw_db_gm == "__DISABLED__" else (raw_db_gm or env_gemini)

        # Sync runtime os.environ so any module reading env sees the latest key immediately
        if nvidia_key:
            os.environ["NVIDIA_API_KEY"] = nvidia_key
        if gemini_key:
            os.environ["GEMINI_API_KEY"] = gemini_key

        default_provider = "nvidia" if nvidia_key else ("gemini" if gemini_key else "nvidia")

        self.config = {
            "text_provider": db_cfg.get("text_provider") or os.getenv("LLM_PROVIDER") or default_provider,
            "text_model": db_cfg.get("text_model") or os.getenv("NVIDIA_TEXT_MODEL") or "mistralai/mistral-large-4-1t-a52b",
            "fast_model": db_cfg.get("fast_model") or os.getenv("NVIDIA_FAST_MODEL") or "nvidia/nemotron-3.5-lightning-30b-a3b",
            "image_provider": db_cfg.get("image_provider") or os.getenv("IMAGE_PROVIDER") or default_provider,
            "image_model": db_cfg.get("image_model") or os.getenv("NVIDIA_IMAGE_MODEL") or "black-forest-labs/flux.2-klein-4b",
            "enable_thinking": db_cfg.get("enable_thinking", False),
            "reasoning_effort": db_cfg.get("reasoning_effort", "medium"),
            "fallback_to_gemini": db_cfg.get("fallback_to_gemini", True),
            "nvidia_api_key": nvidia_key,
            "gemini_api_key": gemini_key,
        }

        self._init_gemini_client(gemini_key)
        return self.config

    def _init_gemini_client(self, gemini_key: str):
        if not gemini_key:
            self._gemini_client = None
            self._gemini_key_cached = ""
            return
        if self._gemini_client is not None and self._gemini_key_cached == gemini_key:
            return
        try:
            from google import genai
            try:
                self._gemini_client = genai.Client(api_key=gemini_key, http_options={"api_version": "v1alpha"})
            except Exception:
                self._gemini_client = genai.Client(api_key=gemini_key)
            self._gemini_key_cached = gemini_key
        except Exception as e:
            print(f"Aviso ao inicializar cliente Gemini: {e}")
            self._gemini_client = None

    def save_config(self, updates: Dict[str, Any], sync_env: bool = True) -> Dict[str, Any]:
        """Persists model selection & API keys to SQLite, updates os.environ, and writes .env."""
        from database import SessionLocal, AIConfig
        db = SessionLocal()
        try:
            cfg = db.query(AIConfig).first()
            if not cfg:
                cfg = AIConfig()
                db.add(cfg)

            env_updates: Dict[str, str] = {}

            if "text_provider" in updates and updates["text_provider"]:
                cfg.text_provider = str(updates["text_provider"]).strip()
                env_updates["LLM_PROVIDER"] = cfg.text_provider
            if "text_model" in updates and updates["text_model"]:
                cfg.text_model = str(updates["text_model"]).strip()
                env_updates["NVIDIA_TEXT_MODEL"] = cfg.text_model
            if "fast_model" in updates and updates["fast_model"]:
                cfg.fast_model = str(updates["fast_model"]).strip()
                env_updates["NVIDIA_FAST_MODEL"] = cfg.fast_model
            if "image_provider" in updates and updates["image_provider"]:
                cfg.image_provider = str(updates["image_provider"]).strip()
                env_updates["IMAGE_PROVIDER"] = cfg.image_provider
            if "image_model" in updates and updates["image_model"]:
                cfg.image_model = str(updates["image_model"]).strip()
                env_updates["NVIDIA_IMAGE_MODEL"] = cfg.image_model
            if "enable_thinking" in updates and updates["enable_thinking"] is not None:
                cfg.enable_thinking = bool(updates["enable_thinking"])
            if "reasoning_effort" in updates and updates["reasoning_effort"]:
                cfg.reasoning_effort = str(updates["reasoning_effort"]).strip()
            if "fallback_to_gemini" in updates and updates["fallback_to_gemini"] is not None:
                cfg.fallback_to_gemini = bool(updates["fallback_to_gemini"])

            if updates.get("clear_nvidia_key"):
                cfg.nvidia_api_key = "__DISABLED__"
                env_updates["NVIDIA_API_KEY"] = ""
                os.environ.pop("NVIDIA_API_KEY", None)
            elif updates.get("nvidia_api_key"):
                clean_nv = sanitize_key(updates["nvidia_api_key"], "NVIDIA_API_KEY")
                if clean_nv and "••••" not in clean_nv:
                    cfg.nvidia_api_key = clean_nv
                    env_updates["NVIDIA_API_KEY"] = clean_nv
                    os.environ["NVIDIA_API_KEY"] = clean_nv

            if updates.get("clear_gemini_key"):
                cfg.gemini_api_key = "__DISABLED__"
                env_updates["GEMINI_API_KEY"] = ""
                os.environ.pop("GEMINI_API_KEY", None)
            elif updates.get("gemini_api_key"):
                clean_gm = sanitize_key(updates["gemini_api_key"], "GEMINI_API_KEY")
                if clean_gm and "••••" not in clean_gm:
                    cfg.gemini_api_key = clean_gm
                    env_updates["GEMINI_API_KEY"] = clean_gm
                    os.environ["GEMINI_API_KEY"] = clean_gm

            # Auto-switch away from any provider whose key was just cleared
            has_nv = bool(cfg.nvidia_api_key and cfg.nvidia_api_key != "__DISABLED__") or (cfg.nvidia_api_key != "__DISABLED__" and bool(os.getenv("NVIDIA_API_KEY")))
            has_gm = bool(cfg.gemini_api_key and cfg.gemini_api_key != "__DISABLED__") or (cfg.gemini_api_key != "__DISABLED__" and bool(os.getenv("GEMINI_API_KEY")))
            if cfg.text_provider == "gemini" and not has_gm and has_nv:
                cfg.text_provider = "nvidia"
                cfg.text_model = "mistralai/mistral-large-4-1t-a52b"
                cfg.fast_model = "nvidia/nemotron-3.5-lightning-30b-a3b"
            elif cfg.text_provider == "nvidia" and not has_nv and has_gm:
                cfg.text_provider = "gemini"
                cfg.text_model = "gemini-2.5-flash"
                cfg.fast_model = "gemini-2.5-flash"

            if cfg.image_provider == "gemini" and not has_gm and has_nv:
                cfg.image_provider = "nvidia"
                cfg.image_model = "black-forest-labs/flux.2-klein-4b"
            elif cfg.image_provider == "nvidia" and not has_nv and has_gm:
                cfg.image_provider = "gemini"
                cfg.image_model = "gemini-2.5-flash-image"

            db.commit()
            if sync_env and env_updates:
                update_env_file(self.env_path, env_updates)
        finally:
            db.close()

        self.reload_config()
        return self.get_public_config()

    def get_catalog_with_status(self) -> List[Dict[str, Any]]:
        """Returns MODEL_CATALOG annotated with enabled=True/False based on configured API keys."""
        provider_ready = {
            "nvidia": bool(self.config.get("nvidia_api_key")),
            "gemini": bool(self.config.get("gemini_api_key")),
        }
        return [
            {**m, "enabled": provider_ready.get(m["provider"], False)}
            for m in MODEL_CATALOG
        ]

    def get_public_config(self) -> Dict[str, Any]:
        """Returns safe config for UI (API keys masked, never raw)."""
        nv_key = self.config.get("nvidia_api_key", "")
        gm_key = self.config.get("gemini_api_key", "")
        return {
            "text_provider": self.config.get("text_provider", "nvidia"),
            "text_model": self.config.get("text_model", "mistralai/mistral-large-4-1t-a52b"),
            "fast_model": self.config.get("fast_model", "nvidia/nemotron-3.5-lightning-30b-a3b"),
            "image_provider": self.config.get("image_provider", "nvidia"),
            "image_model": self.config.get("image_model", "black-forest-labs/flux.2-klein-4b"),
            "enable_thinking": self.config.get("enable_thinking", False),
            "reasoning_effort": self.config.get("reasoning_effort", "medium"),
            "fallback_to_gemini": self.config.get("fallback_to_gemini", True),
            "nvidia_key_configured": bool(nv_key),
            "nvidia_key_masked": mask_secret(nv_key),
            "gemini_key_configured": bool(gm_key),
            "gemini_key_masked": mask_secret(gm_key),
            "last_used_provider": self.last_used_provider or self.config.get("text_provider", "nvidia"),
            "last_used_model": self.last_used_model or self.config.get("text_model", ""),
        }

    # ── NVIDIA Chat Adapter (auto-adapts per model family) ───────────────────
    def _build_nvidia_chat_payload(
        self,
        model_id: str,
        prompt: str,
        temperature: float,
        max_tokens: int,
        json_mode: bool,
        system_prompt: Optional[str] = None,
    ) -> Dict[str, Any]:
        spec = resolve_model_spec(model_id, fallback_modality="text")
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        payload: Dict[str, Any] = {
            "model": spec["id"],
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": False,
        }

        style = spec.get("reasoning_style", "none")
        enable_thinking = self.config.get("enable_thinking", False) and not json_mode

        if style == "nemotron_thinking":
            payload["chat_template_kwargs"] = {"enable_thinking": enable_thinking}
            if enable_thinking and spec.get("reasoning_budget"):
                payload["reasoning_budget"] = spec["reasoning_budget"]
        elif style == "mistral_effort":
            effort = "low" if json_mode else self.config.get("reasoning_effort", "medium")
            if effort in ("low", "medium", "high"):
                payload["reasoning_effort"] = effort

        if json_mode and spec.get("supports_json_mode", True):
            payload["response_format"] = {"type": "json_object"}

        return payload

    def _call_nvidia_chat(
        self,
        model_id: str,
        prompt: str,
        temperature: float = 0.7,
        max_tokens: int = 2048,
        json_mode: bool = False,
        timeout: int = 35,
    ) -> str:
        api_key = self.config.get("nvidia_api_key", "")
        if not api_key:
            raise RuntimeError("NVIDIA_API_KEY não configurada.")

        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        payload = self._build_nvidia_chat_payload(model_id, prompt, temperature, max_tokens, json_mode)

        resp = requests.post(NVIDIA_CHAT_URL, headers=headers, json=payload, timeout=timeout)

        # Graceful retry without response_format or reasoning extras if a model rejects them
        if resp.status_code in (400, 422) and (
            "response_format" in payload or "reasoning_effort" in payload or "chat_template_kwargs" in payload
        ):
            minimal_payload = {
                "model": payload["model"],
                "messages": payload["messages"],
                "temperature": temperature,
                "max_tokens": max_tokens,
                "stream": False,
            }
            resp = requests.post(NVIDIA_CHAT_URL, headers=headers, json=minimal_payload, timeout=timeout)

        if resp.status_code != 200:
            raise RuntimeError(f"NVIDIA API {resp.status_code}: {resp.text[:300]}")

        data = resp.json()
        choices = data.get("choices") or []
        if not choices:
            raise RuntimeError("NVIDIA API retornou lista de choices vazia.")

        msg = choices[0].get("message") or {}
        content = strip_thinking_tags(msg.get("content") or "")

        # Never leak raw reasoning_content to the UI; if thinking exhausted max_tokens, retry once with thinking disabled.
        if not content and payload.get("chat_template_kwargs", {}).get("enable_thinking"):
            retry_payload = {
                **payload,
                "chat_template_kwargs": {"enable_thinking": False},
            }
            retry_payload.pop("reasoning_budget", None)
            r2 = requests.post(NVIDIA_CHAT_URL, headers=headers, json=retry_payload, timeout=timeout)
            if r2.status_code == 200:
                c2 = (r2.json().get("choices") or [{}])[0].get("message", {}).get("content") or ""
                content = strip_thinking_tags(c2)

        if not content:
            raise RuntimeError(f"Modelo {model_id} retornou content vazio (reasoning consumiu tokens).")

        self.last_used_provider = "nvidia"
        self.last_used_model = model_id
        return content

    # ── Gemini Text Adapter ──────────────────────────────────────────────────
    def _call_gemini_text(
        self,
        model_id: str,
        prompt: str,
        temperature: float = 0.7,
        max_tokens: int = 2048,
        json_mode: bool = False,
        use_search: bool = False,
    ) -> str:
        if not self._gemini_client:
            raise RuntimeError("GEMINI_API_KEY não configurada.")
        from google.genai import types

        cfg_kwargs: Dict[str, Any] = {
            "temperature": temperature,
            "max_output_tokens": max_tokens,
        }
        if json_mode and not use_search:
            cfg_kwargs["response_mime_type"] = "application/json"
        if use_search:
            cfg_kwargs["tools"] = [{"google_search": {}}]

        resp = self._gemini_client.models.generate_content(
            model=model_id,
            contents=prompt,
            config=types.GenerateContentConfig(**cfg_kwargs),
        )
        self.last_used_provider = "gemini"
        self.last_used_model = model_id
        return resp.text or ""

    # ── Candidate Chain Builder ──────────────────────────────────────────────
    def _build_text_candidates(self, tier: str = "flagship", model_override: Optional[str] = None) -> List[str]:
        candidates: List[str] = []
        if model_override:
            candidates.append(model_override)

        primary = self.config.get("fast_model") if tier == "fast" else self.config.get("text_model")
        if primary and primary not in candidates:
            candidates.append(primary)

        provider = self.config.get("text_provider", "nvidia")
        has_nvidia = bool(self.config.get("nvidia_api_key"))
        has_gemini = bool(self.config.get("gemini_api_key"))

        nvidia_fallbacks = [
            "nvidia/nemotron-3.5-super-vl-120b-a12b",
            "nvidia/nemotron-3.5-lightning-30b-a3b",
            "mistralai/mistral-large-4-1t-a52b",
            "z-ai/glm-5.3-flash",
            "moonshotai/kimi-k3.1-pro",
        ]
        gemini_fallbacks = ["gemini-2.5-flash", "gemini-3-pro-preview", "gemini-3.5-flash", "gemini-3.1-flash-lite"]

        if provider == "nvidia" and has_nvidia:
            for m in nvidia_fallbacks:
                if m not in candidates:
                    candidates.append(m)
            if self.config.get("fallback_to_gemini", True) and has_gemini:
                for m in gemini_fallbacks:
                    if m not in candidates:
                        candidates.append(m)
        else:
            if has_gemini:
                for m in gemini_fallbacks:
                    if m not in candidates:
                        candidates.append(m)
            if has_nvidia:
                for m in nvidia_fallbacks:
                    if m not in candidates:
                        candidates.append(m)

        return candidates

    # ── Public Text Generation Entrypoints ───────────────────────────────────
    def generate_text(
        self,
        prompt: str,
        temperature: float = 0.8,
        max_tokens: int = 2048,
        json_mode: bool = False,
        tier: str = "flagship",
        model_override: Optional[str] = None,
    ) -> str:
        if not self.config.get("nvidia_api_key") and not self.config.get("gemini_api_key"):
            return "[Erro IA: Nenhum provedor ativo. Configure uma API Key na aba IA & Modelos.]"

        candidates = self._build_text_candidates(tier=tier, model_override=model_override)
        errors: List[str] = []

        for model_id in candidates:
            spec = resolve_model_spec(model_id, fallback_modality="text")
            try:
                if spec["provider"] == "nvidia":
                    if not self.config.get("nvidia_api_key"):
                        continue
                    return self._call_nvidia_chat(
                        model_id=spec["id"],
                        prompt=prompt,
                        temperature=temperature,
                        max_tokens=max_tokens,
                        json_mode=json_mode,
                    )
                else:
                    if not self._gemini_client:
                        continue
                    return self._call_gemini_text(
                        model_id=spec["id"],
                        prompt=prompt,
                        temperature=temperature,
                        max_tokens=max_tokens,
                        json_mode=json_mode,
                    )
            except Exception as e:
                print(f"[LLMGateway] Modelo {model_id} falhou: {e}")
                errors.append(f"{model_id}: {e}")
                continue

        return f"[Erro IA: Nenhum modelo disponível ({'; '.join(errors[:2])})]"

    def generate_with_search(
        self,
        prompt: str,
        temperature: float = 0.8,
        max_tokens: int = 2048,
        search_query: Optional[str] = None,
    ) -> str:
        """
        Provider-agnostic grounded generation:
        - If Gemini is the active text provider and has a key, uses Google Search Grounding.
        - Otherwise fetches real live news via RSS and injects them as grounded context into the active NVIDIA LLM.
        """
        if self.config.get("text_provider") == "gemini" and self._gemini_client:
            for gm in ["gemini-2.5-flash", "gemini-3-pro-preview", "gemini-3.5-flash"]:
                try:
                    return self._call_gemini_text(
                        model_id=gm,
                        prompt=prompt,
                        temperature=temperature,
                        max_tokens=max_tokens,
                        use_search=True,
                    )
                except Exception as e:
                    print(f"[LLMGateway] Search Grounding em {gm} falhou: {e}")
                    continue

        grounded_prompt = prompt
        try:
            from research_fetcher import search_live_web_news
            news = search_live_web_news(search_query or "Inteligencia Artificial B2B Edge AI", limit=8)
            if news:
                bullet_lines = "\n".join(
                    f"- {n['title']} ({n['source']}) — {n['url']}" for n in news
                )
                grounded_prompt = (
                    f"NOTÍCIAS REAIS COLETADAS AGORA DA WEB (use apenas fatos e URLs abaixo como referência):\n"
                    f"{bullet_lines}\n\n{prompt}"
                )
        except Exception as e:
            print(f"[LLMGateway] Busca RSS fallback falhou: {e}")

        return self.generate_text(grounded_prompt, temperature=temperature, max_tokens=max_tokens, tier="flagship")

    # ── Image Generation Adapters (NVIDIA GenAI FLUX + Gemini Image) ─────────
    def _call_nvidia_image(self, model_id: str, prompt: str, timeout: int = 32) -> bytes:
        api_key = self.config.get("nvidia_api_key", "")
        if not api_key:
            raise RuntimeError("NVIDIA_API_KEY não configurada.")

        spec = resolve_model_spec(model_id, fallback_modality="image")
        url = f"{NVIDIA_GENAI_IMAGE_BASE}/{spec['id']}"
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Accept": "application/json",
            "Content-Type": "application/json",
        }
        # NVIDIA FLUX API enforces max 800 characters on prompt (HTTP 422 otherwise)
        safe_prompt = re.sub(r"\s+", " ", (prompt or "")).strip()[:720]

        # Fast-fail timeout for flux.2-klein-4b (known to hang on NVIDIA edge) so flux-3-image-klein takes over fast
        effective_timeout = 14 if "flux.2-klein" in spec["id"] else timeout
        def _invoke(p_text: str):
            payload = {
                "prompt": p_text[:720],
                "width": spec.get("default_width", 1024),
                "height": spec.get("default_height", 1024),
                "steps": spec.get("default_steps", 4),
            }
            resp = requests.post(url, headers=headers, json=payload, timeout=effective_timeout)
            if resp.status_code != 200:
                raise RuntimeError(f"NVIDIA Image API {resp.status_code}: {resp.text[:300]}")
            data = resp.json()
            b64_img = None
            if isinstance(data.get("artifacts"), list) and data["artifacts"]:
                b64_img = data["artifacts"][0].get("base64")
            elif data.get("image"):
                b64_img = data["image"]
            elif isinstance(data.get("data"), list) and data["data"]:
                b64_img = data["data"][0].get("b64_json")
            return b64_img, data

        b64_img, data = _invoke(safe_prompt)
        if not b64_img:
            # Retry once with a simplified, neutral version of the SAME topic prompt (never a static unrelated scene)
            cleaned_retry = re.sub(r"\b(no|without|never)\s+[a-z0-9\-]+", "", safe_prompt, flags=re.IGNORECASE)
            cleaned_retry = re.sub(r"[^A-Za-z0-9,.\- ]+", " ", cleaned_retry)
            cleaned_retry = re.sub(r"\s+", " ", cleaned_retry).strip()[:320]
            fallback_prompt = f"{cleaned_retry}, documentary editorial photography, natural lighting, 50mm lens"
            b64_img, data = _invoke(fallback_prompt)

        if not b64_img:
            raise RuntimeError(f"Resposta da NVIDIA Image API sem base64: chaves={list(data.keys())}")

        if "," in b64_img and b64_img.startswith("data:"):
            b64_img = b64_img.split(",", 1)[1]

        return base64.b64decode(b64_img)

    def _call_gemini_image(self, model_id: str, prompt: str) -> bytes:
        if not self._gemini_client:
            raise RuntimeError("GEMINI_API_KEY não configurada.")
        from google.genai import types

        resp = self._gemini_client.models.generate_content(
            model=model_id,
            contents=prompt,
            config=types.GenerateContentConfig(response_modalities=["IMAGE"], temperature=0.7),
        )
        if resp.candidates and resp.candidates[0].content and resp.candidates[0].content.parts:
            for part in resp.candidates[0].content.parts:
                if part.inline_data and part.inline_data.data:
                    return part.inline_data.data
        raise RuntimeError(f"Gemini Image ({model_id}) não retornou imagem.")

    def generate_image_bytes(self, prompt: str, model_override: Optional[str] = None) -> Tuple[Optional[bytes], str]:
        """Generates raw image bytes adapting between NVIDIA GenAI FLUX and Gemini Image."""
        candidates: List[str] = []
        if model_override:
            candidates.append(model_override)
        primary = self.config.get("image_model")
        if primary and primary not in candidates:
            candidates.append(primary)

        nv_imgs = ["black-forest-labs/flux.2-klein-4b", "black-forest-labs/flux-3-image-klein"]
        gm_imgs = ["gemini-2.5-flash-image", "gemini-3.1-flash-image", "gemini-3.1-flash-image-preview"]

        if self.config.get("image_provider", "nvidia") == "nvidia":
            for m in nv_imgs:
                if m not in candidates:
                    candidates.append(m)
            if self.config.get("fallback_to_gemini", True):
                for m in gm_imgs:
                    if m not in candidates:
                        candidates.append(m)
        else:
            for m in gm_imgs:
                if m not in candidates:
                    candidates.append(m)
            for m in nv_imgs:
                if m not in candidates:
                    candidates.append(m)

        for model_id in candidates:
            spec = resolve_model_spec(model_id, fallback_modality="image")
            try:
                if spec["provider"] == "nvidia":
                    if not self.config.get("nvidia_api_key"):
                        continue
                    img_bytes = self._call_nvidia_image(spec["id"], prompt)
                    print(f"[LLMGateway] Imagem gerada via NVIDIA {spec['id']} ({len(img_bytes)} bytes)")
                    return img_bytes, spec["id"]
                else:
                    if not self._gemini_client:
                        continue
                    img_bytes = self._call_gemini_image(spec["id"], prompt)
                    print(f"[LLMGateway] Imagem gerada via Gemini {spec['id']} ({len(img_bytes)} bytes)")
                    return img_bytes, spec["id"]
            except Exception as e:
                print(f"[LLMGateway] Imagem em {model_id} falhou: {e}")
                continue

        return None, ""

    # ── Live Connection Test ─────────────────────────────────────────────────
    def test_model(self, model_id: str, api_key_override: Optional[str] = None) -> Dict[str, Any]:
        """Tests a specific model & optional unsaved API key directly from the UI."""
        spec = resolve_model_spec(model_id)
        t0 = time.time()

        old_nv = self.config.get("nvidia_api_key", "")
        old_gm = self.config.get("gemini_api_key", "")

        try:
            if api_key_override and "••••" not in api_key_override:
                if spec["provider"] == "nvidia":
                    self.config["nvidia_api_key"] = sanitize_key(api_key_override, "NVIDIA_API_KEY")
                else:
                    clean_gm = sanitize_key(api_key_override, "GEMINI_API_KEY")
                    self.config["gemini_api_key"] = clean_gm
                    self._init_gemini_client(clean_gm)

            if spec["modality"] == "image":
                if spec["provider"] == "nvidia":
                    img = self._call_nvidia_image(spec["id"], "Minimalist dark tech geometric cube, 8k", timeout=45)
                else:
                    img = self._call_gemini_image(spec["id"], "Minimalist dark tech geometric cube, 8k")
                elapsed = round((time.time() - t0) * 1000)
                return {
                    "ok": True,
                    "model": spec["id"],
                    "provider": spec["provider"],
                    "modality": "image",
                    "latency_ms": elapsed,
                    "preview": f"Imagem gerada com sucesso ({len(img)} bytes)",
                }
            else:
                test_prompt = "Responda apenas: OK VisionAI"
                if spec["provider"] == "nvidia":
                    out = self._call_nvidia_chat(spec["id"], test_prompt, temperature=0.1, max_tokens=256, json_mode=False, timeout=45)
                else:
                    out = self._call_gemini_text(spec["id"], test_prompt, temperature=0.1, max_tokens=256, json_mode=False)
                elapsed = round((time.time() - t0) * 1000)
                return {
                    "ok": True,
                    "model": spec["id"],
                    "provider": spec["provider"],
                    "modality": "text",
                    "latency_ms": elapsed,
                    "preview": (out or "")[:120],
                }
        except Exception as e:
            elapsed = round((time.time() - t0) * 1000)
            return {
                "ok": False,
                "model": spec["id"],
                "provider": spec["provider"],
                "latency_ms": elapsed,
                "error": str(e),
            }
        finally:
            # Restore saved keys so an unsaved test key never mutates state
            self.config["nvidia_api_key"] = old_nv
            self.config["gemini_api_key"] = old_gm
            self._init_gemini_client(old_gm)
