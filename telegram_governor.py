"""
VisionAI Governance & Telegram Approval Hub.

Provides human-in-the-loop governance for:
- Growth Agent audit insights (1-click post + image/video generation from Telegram)
- Approval Queue items (org posts, personal posts, comment replies) with photo/video previews
- Strict webhook verification (secret token + authorized chat_id allowlist)
- Full audit trail persisted in SQLite (/app/data/visionai_corp_v2.db)
"""

import os
import json
import base64
import secrets
import datetime
import requests
from typing import Dict, Any, Optional, List

from database import (
    ApprovalQueueItem,
    AgentAuditReport,
    PostDraft,
    ScheduledPost,
    TelegramConfig,
    DATA_DIR,
    db_session,
)
from llm_gateway import mask_secret, sanitize_key, update_env_file


class TelegramGovernor:
    """Orquestrador de Governança e Aprovação Humana via Telegram + Web."""

    def __init__(self, env_path: Optional[str] = None):
        self.env_path = env_path or os.path.join(DATA_DIR, ".env")
        self.bot_token: str = ""
        self.chat_id: str = ""
        self.webhook_secret: str = ""
        self.enabled: bool = True
        self.auto_notify_audits: bool = True
        self.auto_notify_drafts: bool = True
        self.reload_config()

    def reload_config(self) -> Dict[str, Any]:
        db_vals: Dict[str, Any] = {}
        try:
            with db_session() as db:
                row = db.query(TelegramConfig).first()
                if row:
                    db_vals = {
                        "bot_token": row.bot_token or "",
                        "chat_id": row.chat_id or "",
                        "webhook_secret": row.webhook_secret or "",
                        "enabled": bool(row.enabled),
                        "auto_notify_audits": bool(row.auto_notify_audits),
                        "auto_notify_drafts": bool(row.auto_notify_drafts),
                    }
        except Exception as e:
            print(f"[TelegramGovernor] Aviso ao carregar TelegramConfig: {e}")

        self.bot_token = sanitize_key(db_vals.get("bot_token") or os.getenv("TELEGRAM_BOT_TOKEN") or "")
        self.chat_id = sanitize_key(str(db_vals.get("chat_id") or os.getenv("TELEGRAM_CHAT_ID") or ""))
        self.webhook_secret = sanitize_key(
            db_vals.get("webhook_secret") or os.getenv("TELEGRAM_WEBHOOK_SECRET") or ""
        )
        self.enabled = db_vals.get("enabled", True)
        self.auto_notify_audits = db_vals.get("auto_notify_audits", True)
        self.auto_notify_drafts = db_vals.get("auto_notify_drafts", True)
        return self.get_public_config()

    def save_config(self, updates: Dict[str, Any], sync_env: bool = True) -> Dict[str, Any]:
        env_updates: Dict[str, str] = {}
        with db_session() as db:
            row = db.query(TelegramConfig).first()
            if not row:
                row = TelegramConfig()
                db.add(row)

            if updates.get("bot_token") and "••••" not in str(updates["bot_token"]):
                clean = sanitize_key(str(updates["bot_token"]), "TELEGRAM_BOT_TOKEN")
                if clean:
                    row.bot_token = clean
                    env_updates["TELEGRAM_BOT_TOKEN"] = clean
                    os.environ["TELEGRAM_BOT_TOKEN"] = clean

            if updates.get("chat_id") is not None and str(updates["chat_id"]).strip():
                clean_chat = sanitize_key(str(updates["chat_id"]), "TELEGRAM_CHAT_ID")
                row.chat_id = clean_chat
                env_updates["TELEGRAM_CHAT_ID"] = clean_chat
                os.environ["TELEGRAM_CHAT_ID"] = clean_chat

            if updates.get("webhook_secret") and "••••" not in str(updates["webhook_secret"]):
                clean_sec = sanitize_key(str(updates["webhook_secret"]), "TELEGRAM_WEBHOOK_SECRET")
                row.webhook_secret = clean_sec
                env_updates["TELEGRAM_WEBHOOK_SECRET"] = clean_sec
                os.environ["TELEGRAM_WEBHOOK_SECRET"] = clean_sec
            elif not (row.webhook_secret or self.webhook_secret):
                gen_sec = secrets.token_hex(16)
                row.webhook_secret = gen_sec
                env_updates["TELEGRAM_WEBHOOK_SECRET"] = gen_sec
                os.environ["TELEGRAM_WEBHOOK_SECRET"] = gen_sec

            for bfield in ("enabled", "auto_notify_audits", "auto_notify_drafts"):
                if updates.get(bfield) is not None:
                    setattr(row, bfield, bool(updates[bfield]))

            db.commit()

        if sync_env and env_updates:
            update_env_file(self.env_path, env_updates)
        return self.reload_config()

    def get_public_config(self) -> Dict[str, Any]:
        return {
            "configured": bool(self.bot_token and self.chat_id),
            "bot_token_configured": bool(self.bot_token),
            "bot_token_masked": mask_secret(self.bot_token),
            "chat_id": self.chat_id,
            "webhook_secret_configured": bool(self.webhook_secret),
            "enabled": self.enabled,
            "auto_notify_audits": self.auto_notify_audits,
            "auto_notify_drafts": self.auto_notify_drafts,
        }

    def is_ready(self) -> bool:
        return bool(self.enabled and self.bot_token and self.chat_id)

    def _api_url(self, method: str) -> str:
        return f"https://api.telegram.org/bot{self.bot_token}/{method}"

    def send_message(self, text: str, reply_markup: Optional[dict] = None) -> dict:
        if not self.is_ready():
            return {"ok": False, "error": "Telegram não configurado ou desativado."}
        payload: Dict[str, Any] = {
            "chat_id": self.chat_id,
            "text": text[:4000],
            "parse_mode": "HTML",
        }
        if reply_markup:
            payload["reply_markup"] = reply_markup
        try:
            r = requests.post(self._api_url("sendMessage"), json=payload, timeout=15)
            data = r.json() if r.text else {}
            if r.status_code == 200 and data.get("ok"):
                return {"ok": True, "message_id": str(data.get("result", {}).get("message_id", ""))}
            return {"ok": False, "status": r.status_code, "error": str(data)[:240]}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    def send_media_for_approval(
        self, caption: str, media_b64: str, media_mime: str, reply_markup: dict
    ) -> dict:
        if not self.is_ready():
            return {"ok": False, "error": "Telegram não configurado."}
        if not media_b64:
            return self.send_message(caption, reply_markup=reply_markup)
        try:
            raw = base64.b64decode(media_b64)
            is_video = "video" in (media_mime or "").lower()
            if is_video:
                method = "sendVideo"
                files = {"video": ("visionai_editorial.mp4", raw, "video/mp4")}
            else:
                if "svg" in (media_mime or "").lower() or raw.lstrip().startswith(b"<svg"):
                    import cairosvg
                    raw = cairosvg.svg2png(bytestring=raw)
                    fname, fmime = "visionai_post.png", "image/png"
                else:
                    fname, fmime = "visionai_post.jpg", media_mime or "image/jpeg"
                method = "sendPhoto"
                files = {"photo": (fname, raw, fmime)}

            data_form = {
                "chat_id": self.chat_id,
                "caption": caption[:1000],
                "parse_mode": "HTML",
                "reply_markup": json.dumps(reply_markup),
            }
            r = requests.post(self._api_url(method), data=data_form, files=files, timeout=30)
            res = r.json() if r.text else {}
            if r.status_code == 200 and res.get("ok"):
                return {"ok": True, "message_id": str(res.get("result", {}).get("message_id", ""))}
            # Fallback para texto se a mídia exceder limite ou falhar
            return self.send_message(caption, reply_markup=reply_markup)
        except Exception as e:
            print(f"[TelegramGovernor] Erro ao enviar mídia ({e}), enviando texto.")
            return self.send_message(caption, reply_markup=reply_markup)

    def register_webhook(self, public_base_url: str) -> dict:
        if not self.bot_token:
            return {"ok": False, "error": "Configure o Bot Token antes de registrar o webhook."}
        if not self.webhook_secret:
            self.save_config({}, sync_env=True)
        webhook_url = f"{public_base_url.rstrip('/')}/api/telegram/webhook"
        try:
            r = requests.post(
                self._api_url("setWebhook"),
                json={"url": webhook_url, "secret_token": self.webhook_secret},
                timeout=15,
            )
            data = r.json() if r.text else {}
            return {"ok": bool(data.get("ok")), "webhook_url": webhook_url, "telegram": data}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    def notify_audit_report(self, report: Dict[str, Any]) -> dict:
        """Envia o relatório do Agente Monitor no Telegram com botões para gerar posts + foto/vídeo."""
        if not (self.is_ready() and self.auto_notify_audits):
            return {"ok": False, "skipped": True}

        audit_id = report.get("id") or 0
        score = report.get("health_score", 0)
        summary = (report.get("summary") or "").replace("<", "&lt;").replace(">", "&gt;")
        actions = report.get("actions") or []

        lines = [
            f"🤖 <b>Agente Monitor VisionAI — Auditoria #{audit_id}</b>",
            f"📊 Saúde Editorial: <b>{score}/100</b>",
            "",
            summary,
            "",
            "<b>Ações Recomendadas (toque para gerar rascunho + mídia):</b>",
        ]
        keyboard = []
        for idx, act in enumerate(actions[:3]):
            title = (act.get("title") or "").replace("<", "&lt;").replace(">", "&gt;")
            lines.append(f"{idx + 1}. <b>{title}</b> ({act.get('priority', 'media')})")
            keyboard.append([
                {"text": f"🏢 Foto #{idx + 1}", "callback_data": f"agent_gen:{audit_id}:{idx}:image:org"},
                {"text": f"🎥 Vídeo #{idx + 1}", "callback_data": f"agent_gen:{audit_id}:{idx}:video:org"},
                {"text": f"👤 Hugo #{idx + 1}", "callback_data": f"agent_gen:{audit_id}:{idx}:image:member"},
            ])

        return self.send_message("\n".join(lines), reply_markup={"inline_keyboard": keyboard})

    def enqueue_approval(
        self,
        *,
        item_type: str,
        title: str,
        content: str,
        media_type: str = "image",
        image_base64: str = "",
        image_mime: str = "image/jpeg",
        target_urn: str = "",
        source: str = "studio",
        quality_score: str = "",
        notify_telegram: bool = True,
    ) -> Dict[str, Any]:
        """Cria item na Fila de Governança e envia preview com botões de aprovação no Telegram."""
        with db_session() as db:
            row = ApprovalQueueItem(
                item_type=item_type,
                status="pending",
                title=(title or "")[:180],
                content=content or "",
                media_type=media_type or "image",
                image_base64=image_base64 or "",
                image_mime=image_mime or "image/jpeg",
                target_urn=target_urn or "",
                source=source or "studio",
                quality_score=str(quality_score or ""),
            )
            db.add(row)
            db.commit()
            db.refresh(row)
            item_id = row.id

        tg_res = {"ok": False, "skipped": True}
        if notify_telegram and self.is_ready() and self.auto_notify_drafts:
            target_label = {
                "post_org": "🏢 Página VisionAI",
                "post_member": "👤 Perfil Hugo Marques",
                "comment_reply": "💬 Resposta de Comentário (VisionAI)",
            }.get(item_type, item_type)
            safe_content = (content or "").replace("<", "&lt;").replace(">", "&gt;")
            caption = (
                f"🛡️ <b>Aprovação VisionAI #{item_id}</b>\n"
                f"Destino: <b>{target_label}</b>"
                + (f" · Nota {quality_score}/10" if quality_score else "")
                + f"\n\n{safe_content[:750]}"
            )
            kb = {
                "inline_keyboard": [
                    [
                        {"text": "✅ Aprovar e Publicar", "callback_data": f"gov_pub:{item_id}"},
                        {"text": "📅 Agendar (09h)", "callback_data": f"gov_sched:{item_id}"},
                    ],
                    [{"text": "❌ Rejeitar", "callback_data": f"gov_rej:{item_id}"}],
                ]
            }
            if image_base64:
                tg_res = self.send_media_for_approval(caption, image_base64, image_mime, kb)
            else:
                tg_res = self.send_message(caption, reply_markup=kb)

            if tg_res.get("ok") and tg_res.get("message_id"):
                with db_session() as db:
                    r_up = db.query(ApprovalQueueItem).filter_by(id=item_id).first()
                    if r_up:
                        r_up.telegram_message_id = tg_res["message_id"]
                        db.commit()

        return {"ok": True, "id": item_id, "telegram_notified": bool(tg_res.get("ok"))}

    def list_queue(self, limit: int = 30) -> List[Dict[str, Any]]:
        try:
            with db_session() as db:
                rows = (
                    db.query(ApprovalQueueItem)
                    .order_by(ApprovalQueueItem.created_at.desc())
                    .limit(limit)
                    .all()
                )
                return [
                    {
                        "id": r.id,
                        "item_type": r.item_type,
                        "status": r.status,
                        "title": r.title,
                        "content": r.content,
                        "media_type": r.media_type,
                        "has_media": bool(r.image_base64),
                        "image_mime": r.image_mime,
                        "target_urn": r.target_urn,
                        "source": r.source,
                        "quality_score": r.quality_score,
                        "published_urn": r.published_urn,
                        "error_message": r.error_message,
                        "decided_by": r.decided_by,
                        "decided_at": r.decided_at.isoformat() if r.decided_at else None,
                        "created_at": r.created_at.isoformat() if r.created_at else None,
                    }
                    for r in rows
                ]
        except Exception as e:
            print(f"[TelegramGovernor] Erro ao listar fila: {e}")
            return []

    def decide_item(self, item_id: int, action: str, decided_by: str, li) -> Dict[str, Any]:
        """Executa decisão de governança: publish | schedule | reject."""
        with db_session() as db:
            item = db.query(ApprovalQueueItem).filter_by(id=item_id).first()
            if not item:
                return {"ok": False, "error": "Item de aprovação não encontrado."}

            now = datetime.datetime.utcnow()
            if action == "reject":
                item.status = "rejected"
                item.decided_by = decided_by
                item.decided_at = now
                db.commit()
                return {"ok": True, "status": "rejected", "id": item_id}

            if action == "schedule":
                next_morning = (now + datetime.timedelta(days=1)).replace(hour=12, minute=0, second=0, microsecond=0)
                sp = ScheduledPost(
                    topic=item.title or "Aprovado via Governança",
                    post_text=item.content,
                    image_base64=item.image_base64 or "",
                    image_mime=item.image_mime or "image/jpeg",
                    media_type=item.media_type or "image",
                    scheduled_at=next_morning,
                    status="pending",
                )
                db.add(sp)
                item.status = "approved"
                item.decided_by = decided_by
                item.decided_at = now
                db.commit()
                return {"ok": True, "status": "approved", "scheduled_at": next_morning.isoformat(), "id": item_id}

            if action == "publish":
                if item.item_type == "comment_reply":
                    res = li.reply_to_post_comment(item.target_urn, item.content, as_org=True)
                else:
                    target = "member" if item.item_type == "post_member" else "organization"
                    personal = getattr(self, "li_personal", None)
                    if target == "member" and personal is not None and getattr(personal, "token", ""):
                        li = personal
                    if item.image_base64:
                        if item.media_type == "video" or "video" in (item.image_mime or ""):
                            res = li.create_org_post_with_video(
                                item.content, item.image_base64, item.image_mime or "video/mp4", target=target
                            )
                        else:
                            res = li.create_org_post_with_image(
                                item.content, item.image_base64, item.image_mime or "image/jpeg", target=target
                            )
                    else:
                        res = li.create_org_post(item.content, target=target)

                item.decided_by = decided_by
                item.decided_at = now
                if res.get("ok"):
                    item.status = "published"
                    item.published_urn = str(res.get("id") or "")
                    item.error_message = ""
                    db.commit()
                    return {"ok": True, "status": "published", "urn": item.published_urn, "id": item_id}
                item.status = "failed"
                item.error_message = str(res.get("error") or "Erro na publicação")[:240]
                db.commit()
                return {"ok": False, "status": "failed", "error": item.error_message, "id": item_id}

            return {"ok": False, "error": f"Ação inválida: {action}"}

    def handle_webhook_update(
        self, update: dict, secret_header: str, li, ai
    ) -> Dict[str, Any]:
        """Processa callbacks do Telegram com validação estrita de secret_token e chat_id."""
        if self.webhook_secret and secret_header != self.webhook_secret:
            return {"ok": False, "error": "unauthorized_secret", "status": 403}

        cb = update.get("callback_query")
        if not cb:
            return {"ok": True, "ignored": True}

        incoming_chat = str((cb.get("message") or {}).get("chat", {}).get("id", ""))
        if not self.chat_id or incoming_chat != str(self.chat_id):
            return {"ok": False, "error": "unauthorized_chat", "status": 403}

        cb_id = cb.get("id", "")
        data_str = str(cb.get("data") or "")
        # Confirma recebimento do clique no Telegram
        try:
            requests.post(self._api_url("answerCallbackQuery"), json={"callback_query_id": cb_id}, timeout=8)
        except Exception:
            pass

        if data_str.startswith("gov_pub:"):
            item_id = int(data_str.split(":")[1])
            res = self.decide_item(item_id, "publish", "telegram", li)
            if res.get("ok"):
                urn = res.get("urn", "")
                link = f"\n🔗 https://www.linkedin.com/feed/update/{urn}" if urn else ""
                self.send_message(f"✅ <b>Item #{item_id} aprovado e publicado no LinkedIn!</b>{link}")
            else:
                self.send_message(f"❌ <b>Falha ao publicar #{item_id}:</b> {res.get('error', '')}")
            return res

        if data_str.startswith("gov_sched:"):
            item_id = int(data_str.split(":")[1])
            res = self.decide_item(item_id, "schedule", "telegram", li)
            self.send_message(f"📅 <b>Item #{item_id} aprovado e agendado</b> para a próxima janela de 09:00!")
            return res

        if data_str.startswith("gov_rej:"):
            item_id = int(data_str.split(":")[1])
            res = self.decide_item(item_id, "reject", "telegram", li)
            self.send_message(f"🗑️ <b>Item #{item_id} rejeitado</b> e arquivado na trilha de governança.")
            return res

        if data_str.startswith("agent_gen:"):
            parts = data_str.split(":")
            audit_id = int(parts[1])
            act_idx = int(parts[2])
            media_type = parts[3] if len(parts) > 3 else "image"
            dest = parts[4] if len(parts) > 4 else "org"
            is_member = dest == "member"

            action_obj = None
            with db_session() as db:
                rep = db.query(AgentAuditReport).filter_by(id=audit_id).first()
                if rep:
                    acts = json.loads(rep.actions_json or "[]")
                    if 0 <= act_idx < len(acts):
                        action_obj = acts[act_idx]

            if not action_obj:
                self.send_message("⚠️ Ação do agente não encontrada.")
                return {"ok": False, "error": "action_not_found"}

            dest_label = "👤 Perfil Hugo Marques" if is_member else "🏢 Página VisionAI"
            self.send_message(
                f"⏳ Gerando post ({dest_label}) + {'vídeo MP4' if media_type == 'video' else 'foto FLUX'} para: <b>{action_obj.get('title', '')}</b>..."
            )
            obj = action_obj.get("suggested_objective") or "engenharia_campo"
            res = ai.generate_post(
                topic=action_obj.get("suggested_topic") or action_obj.get("title") or "",
                format_type="insight",
                tone="desmistificacao",
                media_type=media_type,
                voice_mode="founder" if is_member else "corporate",
                content_objective=obj,
                web_research=False,
                overlay_style="photo_pure",
                art_style="photo",
            )
            # Persiste em PostDraft + Fila de Aprovação e envia preview com foto/vídeo no Telegram!
            try:
                with db_session() as db:
                    db.add(PostDraft(
                        topic=f"[Telegram/{'Hugo' if is_member else 'VisionAI'}] {(action_obj.get('title') or '')[:85]}",
                        format_type="agent_action",
                        tone=obj,
                        post_text=res.get("content", ""),
                        image_prompt=res.get("image_prompt", ""),
                        image_base64=res.get("image_base64", "") if res.get("media_type") != "video" else "",
                        model=res.get("model", ""),
                    ))
                    db.commit()
            except Exception:
                pass

            return self.enqueue_approval(
                item_type="post_member" if is_member else "post_org",
                title=action_obj.get("title") or "Post do Agente Monitor",
                content=res.get("content", ""),
                media_type=res.get("media_type", "image"),
                image_base64=res.get("image_base64", ""),
                image_mime=res.get("image_mime", "image/jpeg"),
                source="growth_agent",
                quality_score=str(res.get("quality_score", "")),
                notify_telegram=True,
            )

        return {"ok": True, "ignored": True}
