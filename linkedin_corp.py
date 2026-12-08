import os
import urllib.parse
import requests
import json
from datetime import datetime
from typing import Optional, Dict, Any

LI_API_VERSION = os.getenv("LINKEDIN_API_VERSION", "202604")
LI_BASE = "https://api.linkedin.com"
LI_OAUTH_SCOPES = (
    "r_basicprofile r_1st_connections_size r_member_postAnalytics "
    "r_member_profileAnalytics r_organization_followers r_organization_social "
    "r_organization_social_feed rw_organization_admin w_member_social "
    "w_member_social_feed w_organization_social w_organization_social_feed"
)


class LinkedInCorporate:
    """
    Cliente LinkedIn API para a App Corporativa VisionAI.
    Suporta configuração persistida em SQLite (/app/data) + .env, hot-reload,
    auto-refresh de access_token em 401 e fluxo OAuth 2.0.
    """

    CONFIG_MODEL_NAME = "LinkedInConfig"
    ENV_PREFIX = "LINKEDIN_"
    OAUTH_SCOPES = LI_OAUTH_SCOPES
    DEFAULT_CLIENT_ID = "77ow1venbjuuqo"

    def __init__(self, env_path: Optional[str] = None):
        from database import DATA_DIR
        self.env_path = env_path or os.path.join(DATA_DIR, ".env")
        self.client_id = ""
        self.client_secret = ""
        self.token = ""
        self.refresh_token = ""
        self.org_id = "106355456"
        self.org_urn = f"urn:li:organization:{self.org_id}"
        self.person_urn = "urn:li:person:7y8dp014B6"
        self.api_version = LI_API_VERSION
        self.headers: Dict[str, str] = {}
        self.reload_config()

    def _rebuild_headers(self):
        self.org_urn = f"urn:li:organization:{self.org_id}"
        self.headers = {
            "Authorization": f"Bearer {self.token}",
            "LinkedIn-Version": self.api_version,
            "X-Restli-Protocol-Version": "2.0.0",
            "Content-Type": "application/json",
        }

    def reload_config(self) -> Dict[str, Any]:
        from llm_gateway import sanitize_key
        db_vals: Dict[str, str] = {}
        p = self.ENV_PREFIX
        try:
            import database as _dbm
            model = getattr(_dbm, self.CONFIG_MODEL_NAME)
            with _dbm.db_session() as db:
                row = db.query(model).first()
                if row:
                    db_vals = {
                        "client_id": row.client_id or "",
                        "client_secret": row.client_secret or "",
                        "access_token": row.access_token or "",
                        "refresh_token": row.refresh_token or "",
                        "org_id": getattr(row, "org_id", "") or "",
                        "person_urn": row.person_urn or "",
                        "api_version": row.api_version or "",
                    }
        except Exception as e:
            print(f"Aviso ao carregar LinkedInConfig do DB: {e}")

        self.client_id = sanitize_key(db_vals.get("client_id") or os.getenv(f"{p}CLIENT_ID") or self.DEFAULT_CLIENT_ID)
        self.client_secret = sanitize_key(db_vals.get("client_secret") or os.getenv(f"{p}CLIENT_SECRET") or "")
        self.token = sanitize_key(db_vals.get("access_token") or os.getenv(f"{p}ACCESS_TOKEN") or "")
        self.refresh_token = sanitize_key(db_vals.get("refresh_token") or os.getenv(f"{p}REFRESH_TOKEN") or "")
        self.org_id = sanitize_key(db_vals.get("org_id") or os.getenv("LINKEDIN_ORG_ID") or "106355456")
        self.person_urn = sanitize_key(db_vals.get("person_urn") or os.getenv(f"{p}PERSON_URN") or os.getenv("LINKEDIN_PERSON_URN") or "urn:li:person:7y8dp014B6")
        self.api_version = sanitize_key(db_vals.get("api_version") or os.getenv(f"{p}API_VERSION") or os.getenv("LINKEDIN_API_VERSION") or "202604")
        self._rebuild_headers()
        return self.get_public_config()

    def save_config(self, updates: Dict[str, Any], sync_env: bool = True) -> Dict[str, Any]:
        import database as _dbm
        from llm_gateway import sanitize_key, update_env_file

        model = getattr(_dbm, self.CONFIG_MODEL_NAME)
        p = self.ENV_PREFIX
        env_updates: Dict[str, str] = {}
        with _dbm.db_session() as db:
            row = db.query(model).first()
            if not row:
                row = model()
                db.add(row)

            plain_fields = {
                "client_id": f"{p}CLIENT_ID",
                "person_urn": f"{p}PERSON_URN",
                "api_version": f"{p}API_VERSION",
            }
            if hasattr(row, "org_id"):
                plain_fields["org_id"] = "LINKEDIN_ORG_ID"
            for field, env_key in plain_fields.items():
                if updates.get(field):
                    clean = sanitize_key(str(updates[field]), env_key)
                    setattr(row, field, clean)
                    env_updates[env_key] = clean
                    os.environ[env_key] = clean

            secret_fields = {
                "client_secret": f"{p}CLIENT_SECRET",
                "access_token": f"{p}ACCESS_TOKEN",
                "refresh_token": f"{p}REFRESH_TOKEN",
            }
            for field, env_key in secret_fields.items():
                val = updates.get(field)
                if val and "••••" not in str(val):
                    clean = sanitize_key(str(val), env_key)
                    if clean:
                        setattr(row, field, clean)
                        env_updates[env_key] = clean
                        os.environ[env_key] = clean

            db.commit()

        if sync_env and env_updates:
            update_env_file(self.env_path, env_updates)

        return self.reload_config()

    def get_public_config(self) -> Dict[str, Any]:
        from llm_gateway import mask_secret
        return {
            "client_id": self.client_id,
            "org_id": self.org_id,
            "org_urn": self.org_urn,
            "person_urn": self.person_urn,
            "api_version": self.api_version,
            "access_token_configured": bool(self.token),
            "access_token_masked": mask_secret(self.token),
            "refresh_token_configured": bool(self.refresh_token),
            "refresh_token_masked": mask_secret(self.refresh_token),
            "client_secret_configured": bool(self.client_secret),
            "client_secret_masked": mask_secret(self.client_secret),
        }

    def get_oauth_authorize_url(self, redirect_uri: str) -> str:
        params = urllib.parse.urlencode(
            {
                "response_type": "code",
                "client_id": self.client_id,
                "redirect_uri": redirect_uri,
                "scope": self.OAUTH_SCOPES,
            }
        )
        return f"https://www.linkedin.com/oauth/v2/authorization?{params}"

    def exchange_oauth_code(self, code: str, redirect_uri: str) -> dict:
        if not self.client_id or not self.client_secret:
            return {"ok": False, "error": "LINKEDIN_CLIENT_ID e LINKEDIN_CLIENT_SECRET são obrigatórios para OAuth."}
        try:
            r = requests.post(
                "https://www.linkedin.com/oauth/v2/accessToken",
                data={
                    "grant_type": "authorization_code",
                    "code": code,
                    "redirect_uri": redirect_uri,
                    "client_id": self.client_id,
                    "client_secret": self.client_secret,
                },
                headers={"Content-Type": "application/x-www-form-urlencoded"},
                timeout=15,
            )
            if r.status_code != 200:
                return {"ok": False, "status": r.status_code, "error": r.text}
            data = r.json()
            updates = {"access_token": data.get("access_token", "")}
            if data.get("refresh_token"):
                updates["refresh_token"] = data["refresh_token"]
            self.save_config(updates, sync_env=True)
            return {"ok": True, "expires_in": data.get("expires_in"), "config": self.get_public_config()}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    def refresh_access_token(self) -> dict:
        if not self.refresh_token or not self.client_id or not self.client_secret:
            return {
                "ok": False,
                "error": "Para renovar automaticamente é necessário configurar Client ID, Client Secret e Refresh Token.",
            }
        try:
            r = requests.post(
                "https://www.linkedin.com/oauth/v2/accessToken",
                data={
                    "grant_type": "refresh_token",
                    "refresh_token": self.refresh_token,
                    "client_id": self.client_id,
                    "client_secret": self.client_secret,
                },
                headers={"Content-Type": "application/x-www-form-urlencoded"},
                timeout=15,
            )
            if r.status_code != 200:
                return {"ok": False, "status": r.status_code, "error": r.text}
            data = r.json()
            new_access = data.get("access_token", "")
            if not new_access:
                return {"ok": False, "error": "Resposta do LinkedIn sem access_token"}
            updates = {"access_token": new_access}
            if data.get("refresh_token"):
                updates["refresh_token"] = data["refresh_token"]
            self.save_config(updates, sync_env=True)
            return {"ok": True, "expires_in": data.get("expires_in"), "config": self.get_public_config()}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    def _try_auto_refresh(self, status_code: int, body_text: str) -> bool:
        if status_code == 401 and "EXPIRED_ACCESS_TOKEN" in (body_text or ""):
            if self.refresh_token and self.client_secret:
                res = self.refresh_access_token()
                return bool(res.get("ok"))
        return False

    def test_connection(self) -> dict:
        me = self.get_me()
        org = self.get_org_info()
        followers = self.get_follower_count()
        follower_count = self.resolve_follower_count(followers_res=followers)
        connected = bool(me.get("ok") or org.get("ok"))
        person_name = ""
        if me.get("ok"):
            person_name = f"{me['data'].get('localizedFirstName', '')} {me['data'].get('localizedLastName', '')}".strip()
        org_name = org["data"].get("localizedName", "") if org.get("ok") else ""
        error_detail = ""
        if not connected:
            error_detail = org.get("error") or me.get("error") or "Falha na autenticação com o LinkedIn."
        return {
            "ok": connected,
            "connected": connected,
            "person_name": person_name,
            "org_name": org_name,
            "followers": follower_count,
            "api_version": self.api_version,
            "error": error_detail,
        }

    def _get(self, path: str, params: dict = None, _retry: bool = True) -> dict:
        try:
            url = f"{LI_BASE}{path}"
            r = requests.get(url, headers=self.headers, params=params, timeout=15)
            if r.status_code == 200:
                return {"ok": True, "data": r.json()}
            if _retry and self._try_auto_refresh(r.status_code, r.text):
                return self._get(path, params=params, _retry=False)
            return {"ok": False, "status": r.status_code, "error": r.text}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    def _get_legacy_v2(self, path: str, params: dict = None, _retry: bool = True) -> dict:
        """GET para endpoints /v2 legados usando Rest.li 1.0 (sem X-Restli-Protocol-Version 2.0.0)."""
        try:
            url = f"{LI_BASE}{path}"
            headers = {"Authorization": f"Bearer {self.token}"}
            r = requests.get(url, headers=headers, params=params, timeout=15)
            if r.status_code == 200:
                return {"ok": True, "data": r.json()}
            if _retry and self._try_auto_refresh(r.status_code, r.text):
                return self._get_legacy_v2(path, params=params, _retry=False)
            return {"ok": False, "status": r.status_code, "error": r.text}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    def _post(self, path: str, payload: dict, _retry: bool = True) -> dict:
        try:
            url = f"{LI_BASE}{path}"
            r = requests.post(url, headers=self.headers, json=payload, timeout=15)
            if r.status_code in [200, 201]:
                post_id = r.headers.get("x-restli-id") or r.headers.get("X-RestLi-Id")
                body = {}
                try:
                    body = r.json()
                except Exception:
                    pass
                return {"ok": True, "id": post_id, "data": body}
            if _retry and self._try_auto_refresh(r.status_code, r.text):
                return self._post(path, payload=payload, _retry=False)
            return {"ok": False, "status": r.status_code, "error": r.text}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    def _delete(self, path: str, _retry: bool = True) -> dict:
        try:
            url = f"{LI_BASE}{path}"
            r = requests.delete(url, headers=self.headers, timeout=15)
            if r.status_code in [200, 204]:
                return {"ok": True}
            if _retry and self._try_auto_refresh(r.status_code, r.text):
                return self._delete(path, _retry=False)
            return {"ok": False, "status": r.status_code, "error": r.text}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    # ─── r_basicprofile ───────────────────────────────────────────────────────
    def get_me(self) -> dict:
        """Perfil básico do utilizador autenticado."""
        return self._get("/v2/me")

    # ─── r_organization_followers ─────────────────────────────────────────────
    def get_follower_count(self) -> dict:
        """Número total de seguidores da organização (REST v202604 com fallback v2)."""
        encoded_org = urllib.parse.quote(self.org_urn, safe="")
        res = self._get(f"/rest/networkSizes/{encoded_org}?edgeType=COMPANY_FOLLOWED_BY_MEMBER")
        if res.get("ok"):
            return res
        return self._get_legacy_v2(
            f"/v2/networkSizes/{encoded_org}",
            params={"edgeType": "CompanyFollowedByMember"},
        )

    def resolve_follower_count(
        self, followers_res: Optional[dict] = None, stats_res: Optional[dict] = None
    ) -> int:
        """Retorna total de seguidores com fallback automático para followerStatistics."""
        f_res = followers_res if followers_res is not None else self.get_follower_count()
        if f_res.get("ok"):
            size = f_res.get("data", {}).get("firstDegreeSize", 0)
            if size:
                return int(size)

        s_res = stats_res if stats_res is not None else self.get_follower_statistics()
        stats_data = s_res.get("data", {}) if s_res.get("ok") else {}
        elements = stats_data.get("elements") or []
        if elements:
            el = elements[0]
            for bucket_key in (
                "followerCountsByStaffCountRange",
                "followerCountsByIndustry",
                "followerCountsByFunction",
                "followerCountsBySeniority",
                "followerCountsByGeoCountry",
            ):
                buckets = el.get(bucket_key) or []
                if buckets:
                    total = sum(
                        (
                            b.get("followerCounts", {}).get("organicFollowerCount", 0)
                            + b.get("followerCounts", {}).get("paidFollowerCount", 0)
                        )
                        for b in buckets
                    )
                    if total:
                        return int(total)
        return 0

    # ─── r_organization_social ────────────────────────────────────────────────
    def get_follower_statistics(self) -> dict:
        """Breakdown de seguidores por indústria, seniority, função, etc."""
        encoded_org = urllib.parse.quote(self.org_urn, safe="")
        res = self._get(
            f"/rest/organizationalEntityFollowerStatistics?q=organizationalEntity&organizationalEntity={encoded_org}"
        )
        if res.get("ok"):
            return res
        return self._get_legacy_v2(
            "/v2/organizationalEntityFollowerStatistics",
            params={"q": "organizationalEntity", "organizationalEntity": self.org_urn},
        )

    # ─── r_organization_social_feed ───────────────────────────────────────────
    def get_share_statistics(self, start_ms: int, end_ms: int, granularity: str = "MONTH") -> dict:
        """Analytics de posts: impressões, engagement, shares por período (Rest.li 2.0 + fallback v2 + lifetime)."""
        encoded_org = urllib.parse.quote(self.org_urn, safe="")
        # 1. Versioned REST API (Rest.li 2.0 tuple syntax — não percent-encodar parênteses/vírgulas)
        rest_path = (
            f"/rest/organizationalEntityShareStatistics"
            f"?q=organizationalEntity&organizationalEntity={encoded_org}"
            f"&timeIntervals=(timeRange:(start:{int(start_ms)},end:{int(end_ms)}),timeGranularityType:{granularity})"
        )
        res = self._get(rest_path)
        if res.get("ok") and res.get("data", {}).get("elements"):
            res["source"] = "rest_timebound"
            return res

        # 2. Legacy /v2 com headers Rest.li 1.0 (dot-notation)
        v2_res = self._get_legacy_v2(
            "/v2/organizationalEntityShareStatistics",
            params={
                "q": "organizationalEntity",
                "organizationalEntity": self.org_urn,
                "timeIntervals.timeGranularityType": granularity,
                "timeIntervals.timeRange.start": int(start_ms),
                "timeIntervals.timeRange.end": int(end_ms),
            },
        )
        if v2_res.get("ok") and v2_res.get("data", {}).get("elements"):
            v2_res["source"] = "v2_timebound"
            return v2_res

        # 3. Fallback lifetime (sem timeIntervals) — garante totais acumulados mesmo se janela mensal vier vazia
        life_rest = self._get(
            f"/rest/organizationalEntityShareStatistics?q=organizationalEntity&organizationalEntity={encoded_org}"
        )
        if life_rest.get("ok") and life_rest.get("data", {}).get("elements"):
            life_rest["source"] = "rest_lifetime"
            return life_rest

        life_v2 = self._get_legacy_v2(
            "/v2/organizationalEntityShareStatistics",
            params={"q": "organizationalEntity", "organizationalEntity": self.org_urn},
        )
        if life_v2.get("ok") and life_v2.get("data", {}).get("elements"):
            life_v2["source"] = "v2_lifetime"
            return life_v2

        # Se algum respondeu 200 com elements=[], retornar ok=True (página sem posts/métricas no período)
        for candidate in (res, v2_res, life_rest, life_v2):
            if candidate.get("ok"):
                candidate["source"] = "empty"
                return candidate

        return res if not res.get("ok") else v2_res

    def get_share_statistics_last_12m(self) -> dict:
        """Últimos 12 meses de analytics de posts."""
        now = int(datetime.utcnow().timestamp() * 1000)
        # 360 dias em ms (seguro dentro do limite máximo de 12 meses da API)
        start = now - (360 * 24 * 60 * 60 * 1000)
        return self.get_share_statistics(start, now, "MONTH")

    # ─── w_organization_social + w_member_social ──────────────────────────────
    def create_org_post(self, text: str, visibility: str = "PUBLIC", target: str = "organization") -> dict:
        """Publica um post na página da organização VisionAI ou no perfil pessoal (target='member')."""
        author = self.person_urn if target == "member" else self.org_urn
        payload = {
            "author": author,
            "commentary": text,
            "visibility": visibility,
            "distribution": {"feedDistribution": "MAIN_FEED"},
            "lifecycleState": "PUBLISHED",
            "isReshareDisabledByAuthor": False,
        }
        return self._post("/rest/posts", payload)

    def create_org_post_draft(self, text: str) -> dict:
        """Cria rascunho de post da organização (não publicado)."""
        payload = {
            "author": self.org_urn,
            "commentary": text,
            "visibility": "PUBLIC",
            "distribution": {"feedDistribution": "MAIN_FEED"},
            "lifecycleState": "DRAFT",
            "isReshareDisabledByAuthor": False,
        }
        return self._post("/rest/posts", payload)

    def delete_org_post(self, post_urn: str) -> dict:
        """Apaga um post da organização."""
        encoded = urllib.parse.quote(post_urn, safe="")
        return self._delete(f"/rest/posts/{encoded}")

    def get_org_posts(self, count: int = 20) -> dict:
        """Lista posts publicados/rascunhos da organização diretamente da API do LinkedIn."""
        encoded_org = urllib.parse.quote(self.org_urn, safe="")
        rest_path = (
            f"/rest/posts?author={encoded_org}&q=author&count={int(count)}&sortBy=LAST_MODIFIED"
        )
        res = self._get(rest_path)
        items = []
        if res.get("ok"):
            for el in res.get("data", {}).get("elements", []) or []:
                urn = el.get("id", "")
                items.append({
                    "urn": urn,
                    "text": el.get("commentary", "") or "",
                    "created_at": el.get("publishedAt") or el.get("createdAt") or el.get("lastModifiedAt"),
                    "lifecycle_state": el.get("lifecycleState", "PUBLISHED"),
                    "visibility": el.get("visibility", "PUBLIC"),
                    "url": f"https://www.linkedin.com/feed/update/{urn}" if urn else "",
                    "source": "linkedin_rest",
                })
            return {"ok": True, "posts": items, "source": "rest_posts"}

        # Fallback legado /v2/ugcPosts
        v2_res = self._get_legacy_v2(
            f"/v2/ugcPosts?q=authors&authors=List({encoded_org})&count={int(count)}"
        )
        if v2_res.get("ok"):
            for el in v2_res.get("data", {}).get("elements", []) or []:
                urn = el.get("id", "")
                specific = (el.get("specificContent") or {}).get("com.linkedin.ugc.ShareContent") or {}
                text = (specific.get("shareCommentary") or {}).get("text", "")
                items.append({
                    "urn": urn,
                    "text": text,
                    "created_at": (el.get("created") or {}).get("time"),
                    "lifecycle_state": el.get("lifecycleState", "PUBLISHED"),
                    "visibility": "PUBLIC",
                    "url": f"https://www.linkedin.com/feed/update/{urn}" if urn else "",
                    "source": "linkedin_v2",
                })
            return {"ok": True, "posts": items, "source": "v2_ugc"}

        return {
            "ok": False,
            "posts": [],
            "status": res.get("status"),
            "error": (res.get("error") or v2_res.get("error") or "")[:240],
        }

    def get_member_posts(self, count: int = 15) -> dict:
        """Lista posts recentes do perfil pessoal (para deduplicação no Agente Monitor)."""
        encoded_person = urllib.parse.quote(self.person_urn, safe="")
        res = self._get(
            f"/rest/posts?author={encoded_person}&q=author&count={int(count)}&sortBy=LAST_MODIFIED"
        )
        items = []
        if res.get("ok"):
            for el in res.get("data", {}).get("elements", []) or []:
                urn = el.get("id", "")
                items.append({
                    "urn": urn,
                    "text": el.get("commentary", "") or "",
                    "created_at": el.get("publishedAt") or el.get("createdAt") or el.get("lastModifiedAt"),
                    "lifecycle_state": el.get("lifecycleState", "PUBLISHED"),
                    "source": "linkedin_member_rest",
                })
            return {"ok": True, "posts": items}
        return {"ok": False, "posts": [], "status": res.get("status")}

    def _upload_image(self, image_bytes: bytes, mime_type: str = "image/jpeg", owner_urn: Optional[str] = None) -> dict:
        """
        Faz upload de uma imagem para o LinkedIn e retorna o imageUrn.
        Fluxo: initializeUpload → PUT bytes → retorna urn
        """
        import base64 as b64_mod

        # Step 1: Initialize upload
        init_payload = {
            "initializeUploadRequest": {
                "owner": owner_urn or self.org_urn,
            }
        }
        init_headers = {**self.headers, "Content-Type": "application/json"}
        init_url = f"{LI_BASE}/rest/images?action=initializeUpload"
        try:
            r = requests.post(init_url, headers=init_headers, json=init_payload, timeout=15)
            if r.status_code not in [200, 201]:
                return {"ok": False, "error": f"initializeUpload failed: {r.status_code} {r.text}"}
            data = r.json().get("value", {})
            upload_url = data.get("uploadUrl")
            image_urn = data.get("image")
            if not upload_url or not image_urn:
                return {"ok": False, "error": f"Missing uploadUrl or imageUrn: {data}"}
        except Exception as e:
            return {"ok": False, "error": f"initializeUpload exception: {e}"}

        # Step 2: PUT the image bytes
        try:
            put_headers = {"Authorization": f"Bearer {self.token}", "Content-Type": mime_type}
            r2 = requests.put(upload_url, headers=put_headers, data=image_bytes, timeout=30)
            if r2.status_code not in [200, 201, 204]:
                return {"ok": False, "error": f"Image PUT failed: {r2.status_code} {r2.text}"}
        except Exception as e:
            return {"ok": False, "error": f"Image PUT exception: {e}"}

        return {"ok": True, "image_urn": image_urn}

    def create_org_post_with_image(
        self,
        text: str,
        image_b64: str,
        image_mime: str = "image/jpeg",
        alt_text: str = "VisionAI — Inteligência Artificial Aplicada",
        visibility: str = "PUBLIC",
        target: str = "organization",
    ) -> dict:
        """
        Publica um post com imagem na página da organização VisionAI ou perfil pessoal (target='member').
        Aceita imagem em base64 (JPEG, PNG ou SVG). Converte SVG para PNG automaticamente via cairosvg.
        """
        import base64 as b64_mod

        author = self.person_urn if target == "member" else self.org_urn
        if not image_b64:
            return self.create_org_post(text, visibility, target=target)

        # Se for SVG, converte para PNG via cairosvg para o LinkedIn aceitar 100% dos uploads com imagem!
        if image_mime == "image/svg+xml" or "<svg" in image_b64.lower() or image_b64.startswith("PHN2Z"):
            try:
                import cairosvg
                svg_bytes = b64_mod.b64decode(image_b64)
                img_bytes = cairosvg.svg2png(bytestring=svg_bytes)
                image_mime = "image/png"
                print("SVG convertido com sucesso para PNG (cairosvg) para envio ao LinkedIn.")
            except Exception as e:
                print(f"Erro ao converter SVG para PNG: {e} — tentando decode simples")
                try:
                    img_bytes = b64_mod.b64decode(image_b64)
                except Exception:
                    return self.create_org_post(text, visibility, target=target)
        else:
            try:
                img_bytes = b64_mod.b64decode(image_b64)
            except Exception as e:
                return {"ok": False, "error": f"Base64 decode failed: {e}"}

        # Faz upload da imagem no LinkedIn (retorna imageUrn)
        upload_result = self._upload_image(img_bytes, image_mime, owner_urn=author)
        if not upload_result.get("ok"):
            # Fallback se upload falhar: publica só texto
            print(f"Upload de imagem falhou ({upload_result.get('error')}). Publicando só texto.")
            return self.create_org_post(text, visibility, target=target)

        image_urn = upload_result["image_urn"]

        # Cria post com imagem
        payload = {
            "author": author,
            "commentary": text,
            "visibility": visibility,
            "distribution": {"feedDistribution": "MAIN_FEED"},
            "lifecycleState": "PUBLISHED",
            "isReshareDisabledByAuthor": False,
            "content": {
                "media": {
                    "altText": alt_text,
                    "id": image_urn,
                }
            },
        }
        return self._post("/rest/posts", payload)

    def _upload_video(self, video_bytes: bytes, mime_type: str = "video/mp4", owner_urn: Optional[str] = None) -> dict:
        """
        Faz upload de um vídeo para o LinkedIn REST API e retorna o videoUrn.
        Fluxo: initializeUpload (videos) → PUT bytes → finalizeUpload → retorna urn
        """
        init_payload = {
            "initializeUploadRequest": {
                "owner": owner_urn or self.org_urn,
                "fileSizeBytes": len(video_bytes),
            }
        }
        init_headers = {**self.headers, "Content-Type": "application/json"}
        init_url = f"{LI_BASE}/rest/videos?action=initializeUpload"
        try:
            r = requests.post(init_url, headers=init_headers, json=init_payload, timeout=15)
            if r.status_code not in [200, 201]:
                return {"ok": False, "error": f"initializeUpload video failed: {r.status_code} {r.text}"}
            val = r.json().get("value", {})
            upload_url = val.get("uploadUrl") or (val.get("uploadInstructions", [{}])[0].get("uploadUrl"))
            video_urn = val.get("video")
            if not upload_url or not video_urn:
                return {"ok": False, "error": f"Missing uploadUrl or videoUrn in response: {val}"}
        except Exception as e:
            return {"ok": False, "error": f"initializeUpload video exception: {e}"}

        # Step 2: PUT video bytes
        try:
            put_headers = {"Authorization": f"Bearer {self.token}", "Content-Type": mime_type}
            r2 = requests.put(upload_url, headers=put_headers, data=video_bytes, timeout=60)
            if r2.status_code not in [200, 201, 204]:
                return {"ok": False, "error": f"Video PUT failed: {r2.status_code} {r2.text}"}
            etag = (r2.headers.get("ETag") or r2.headers.get("etag") or "").strip('"')
        except Exception as e:
            return {"ok": False, "error": f"Video PUT exception: {e}"}

        # Step 3: Finalize upload (required by LinkedIn REST Videos API)
        try:
            finalize_payload = {
                "finalizeUploadRequest": {
                    "video": video_urn,
                    "uploadToken": "",
                    "uploadedPartIds": [etag] if etag else [],
                }
            }
            r3 = requests.post(
                f"{LI_BASE}/rest/videos?action=finalizeUpload",
                headers=init_headers,
                json=finalize_payload,
                timeout=15,
            )
            if r3.status_code not in [200, 201, 204]:
                return {"ok": False, "error": f"Video finalizeUpload failed: {r3.status_code} {r3.text}"}
        except Exception as e:
            return {"ok": False, "error": f"Video finalizeUpload exception: {e}"}

        return {"ok": True, "video_urn": video_urn}

    def create_org_post_with_video(
        self,
        text: str,
        video_b64: str,
        video_mime: str = "video/mp4",
        title: str = "VisionAI — Vídeo Institucional",
        visibility: str = "PUBLIC",
        target: str = "organization",
    ) -> dict:
        """Publica um post com vídeo na página VisionAI ou perfil pessoal (target='member')."""
        import base64 as b64_mod

        author = self.person_urn if target == "member" else self.org_urn
        if not video_b64:
            return self.create_org_post(text, visibility, target=target)

        try:
            v_bytes = b64_mod.b64decode(video_b64)
        except Exception as e:
            return {"ok": False, "error": f"Base64 decode video failed: {e}"}

        upload_result = self._upload_video(v_bytes, video_mime, owner_urn=author)
        if not upload_result.get("ok"):
            print(f"Upload de vídeo falhou ({upload_result.get('error')}). Publicando texto.")
            return self.create_org_post(text, visibility, target=target)

        video_urn = upload_result["video_urn"]

        payload = {
            "author": author,
            "commentary": text,
            "visibility": visibility,
            "distribution": {"feedDistribution": "MAIN_FEED"},
            "lifecycleState": "PUBLISHED",
            "isReshareDisabledByAuthor": False,
            "content": {
                "media": {
                    "title": title,
                    "id": video_urn,
                }
            },
        }
        return self._post("/rest/posts", payload)

    # ─── r_organization_social_feed + w_organization_social_feed (Comments) ──
    def get_post_comments(self, post_urn: str, count: int = 20) -> dict:
        """Lista comentários de um post da organização via Social Actions API."""
        encoded = urllib.parse.quote(post_urn, safe="")
        res = self._get(f"/rest/socialActions/{encoded}/comments?count={int(count)}")
        if not res.get("ok"):
            res = self._get_legacy_v2(f"/v2/socialActions/{encoded}/comments", params={"count": int(count)})
        if not res.get("ok"):
            return {"ok": False, "comments": [], "status": res.get("status"), "error": (res.get("error") or "")[:240]}
        comments = []
        for el in (res.get("data") or {}).get("elements", []) or []:
            comments.append({
                "id": el.get("id") or el.get("$URN") or "",
                "actor": el.get("actor", ""),
                "text": (el.get("message") or {}).get("text", ""),
                "created_at": (el.get("created") or {}).get("time"),
            })
        return {"ok": True, "comments": comments}

    def reply_to_post_comment(self, post_urn: str, text: str, as_org: bool = True) -> dict:
        """Publica um comentário/resposta em um post como a organização VisionAI ou perfil pessoal."""
        encoded = urllib.parse.quote(post_urn, safe="")
        actor = self.org_urn if as_org else self.person_urn
        payload = {
            "actor": actor,
            "object": post_urn,
            "message": {"text": text},
        }
        res = self._post(f"/rest/socialActions/{encoded}/comments", payload)
        if not res.get("ok"):
            # Fallback v2
            try:
                r = requests.post(
                    f"{LI_BASE}/v2/socialActions/{encoded}/comments",
                    headers={"Authorization": f"Bearer {self.token}", "Content-Type": "application/json"},
                    json=payload,
                    timeout=15,
                )
                if r.status_code in [200, 201]:
                    return {"ok": True, "data": r.json() if r.text else {}}
                return {"ok": False, "status": r.status_code, "error": r.text[:240]}
            except Exception as e:
                return {"ok": False, "error": str(e)}
        return res

    # ─── rw_organization_admin (Page Statistics — Visitas & Cliques no Site) ─
    def get_page_statistics_last_12m(self) -> dict:
        """Retorna visitas à página VisionAI e cliques no botão do site (visionai.com.br)."""
        encoded_org = urllib.parse.quote(self.org_urn, safe="")
        res = self._get(
            f"/rest/organizationPageStatistics?q=organization&organization={encoded_org}"
        )
        if not res.get("ok"):
            res = self._get_legacy_v2(
                "/v2/organizationPageStatistics",
                params={"q": "organization", "organization": self.org_urn},
            )
        if not res.get("ok"):
            return {"ok": False, "page_views": 0, "unique_views": 0, "website_clicks": 0, "status": res.get("status")}

        total_views = 0
        unique_views = 0
        website_clicks = 0
        for el in (res.get("data") or {}).get("elements", []) or []:
            tps = el.get("totalPageStatistics") or {}
            views = (tps.get("views") or {}).get("allPageViews") or {}
            total_views += int(views.get("pageViews", 0) or 0)
            unique_views += int(views.get("uniquePageViews", 0) or 0)
            clicks = tps.get("clicks") or {}
            for bucket in ("desktopCustomButtonClickCounts", "mobileCustomButtonClickCounts"):
                for item in clicks.get(bucket) or []:
                    website_clicks += int(item.get("clicks", 0) or 0)

        return {
            "ok": True,
            "page_views": total_views,
            "unique_views": unique_views,
            "website_clicks": website_clicks,
        }

    def _upload_document(self, pdf_bytes: bytes, title: str = "Document") -> dict:
        """
        Faz upload de um documento PDF para a API do LinkedIn (/rest/documents) e retorna o documentUrn.
        """
        init_payload = {
            "initializeUploadRequest": {
                "owner": self.org_urn
            }
        }
        init_headers = {**self.headers, "Content-Type": "application/json"}
        init_url = f"{LI_BASE}/rest/documents?action=initializeUpload"
        try:
            r = requests.post(init_url, headers=init_headers, json=init_payload, timeout=15)
            if r.status_code in [200, 201]:
                val = r.json().get("value", {})
                upload_url = val.get("uploadUrl")
                document_urn = val.get("document")
                if upload_url and document_urn:
                    put_headers = {"Authorization": f"Bearer {self.token}", "Content-Type": "application/pdf"}
                    r2 = requests.put(upload_url, headers=put_headers, data=pdf_bytes, timeout=45)
                    if r2.status_code in [200, 201, 204]:
                        return {"ok": True, "document_urn": document_urn}
                    else:
                        print(f"Document PUT failed: {r2.status_code} {r2.text}")
            else:
                print(f"initializeUpload document failed: {r.status_code} {r.text}")
        except Exception as e:
            print(f"Exception em _upload_document: {e}")

        # Fallback via assets API (/v2/assets?action=registerUpload)
        try:
            register_payload = {
                "registerUploadRequest": {
                    "recipes": ["urn:li:digitalmediaRecipe:feedshare-document"],
                    "owner": self.org_urn,
                    "serviceRelationships": [{"relationshipType": "OWNER", "identifier": "urn:li:userGeneratedContent"}]
                }
            }
            reg_resp = requests.post(f"{LI_BASE}/v2/assets?action=registerUpload", headers=self.headers, json=register_payload, timeout=15)
            if reg_resp.status_code in [200, 201]:
                data = reg_resp.json().get("value", {})
                doc_asset = data.get("asset")
                upload_mechanism = data.get("uploadMechanism", {}).get("com.linkedin.digitalmedia.uploading.MediaUploadHttpRequest", {})
                upload_url = upload_mechanism.get("uploadUrl")
                if upload_url and doc_asset:
                    put_headers = {"Authorization": f"Bearer {self.token}", "Content-Type": "application/pdf"}
                    r3 = requests.put(upload_url, headers=put_headers, data=pdf_bytes, timeout=45)
                    if r3.status_code in [200, 201, 204]:
                        return {"ok": True, "document_urn": doc_asset}
        except Exception as ex:
            print(f"Fallback _upload_document via assets failed: {ex}")

        return {"ok": False, "error": "Upload de documento PDF não suportado ou falhou na API do LinkedIn"}

    def publish_pdf_carousel(
        self,
        text: str,
        pdf_b64: str,
        title: str = "Carrossel Corporate",
        visibility: str = "PUBLIC"
    ) -> dict:
        """
        Publica um carrossel em documento PDF na página da organização LinkedIn.
        """
        import base64 as b64_mod

        if not pdf_b64:
            return self.create_org_post(text, visibility)

        try:
            pdf_bytes = b64_mod.b64decode(pdf_b64)
        except Exception as e:
            return {"ok": False, "error": f"Decode base64 do PDF falhou: {e}"}

        upload_result = self._upload_document(pdf_bytes, title=title)
        if not upload_result.get("ok"):
            print(f"Upload de carrossel PDF falhou ({upload_result.get('error')}). Publicando como post com texto.")
            return self.create_org_post(text, visibility)

        doc_urn = upload_result["document_urn"]
        payload = {
            "author": self.org_urn,
            "commentary": text,
            "visibility": visibility,
            "distribution": {"feedDistribution": "MAIN_FEED"},
            "lifecycleState": "PUBLISHED",
            "isReshareDisabledByAuthor": False,
            "content": {
                "media": {
                    "title": title,
                    "id": doc_urn,
                }
            },
        }
        return self._post("/rest/posts", payload)

    # ─── rw_organization_admin ────────────────────────────────────────────────
    def get_org_admins(self) -> dict:
        """Lista administradores da organização."""
        return self._get(
            "/v2/organizationAcls",
            params={
                "q": "roleAssignee",
                "role": "ADMINISTRATOR",
                "projection": "(elements*(organization~(id,localizedName,vanityName,logoV2),roleAssignee~(id,firstName,lastName)))",
            },
        )

    def get_org_info(self) -> dict:
        """Detalhes da organização (nome, bio, website, etc.)."""
        return self._get(
            f"/v2/organizations/{self.org_id}",
            params={
                "projection": "(id,localizedName,vanityName,description,websiteUrl,staffCountRange,specialities,logoV2)"
            },
        )

    # ─── r_1st_connections_size ───────────────────────────────────────────────
    def get_network_size(self) -> dict:
        """Retorna total de conexões de 1º grau via Connections Size API."""
        encoded_person = urllib.parse.quote(self.person_urn, safe="")
        for path, use_v2 in (
            (f"/rest/connections/{encoded_person}", False),
            (f"/v2/connections/{self.person_urn}", True),
            (f"/v2/connections/{encoded_person}", True),
            (f"/rest/networkSizes/{encoded_person}?edgeType=FIRST_DEGREE_CONNECTIONS", False),
        ):
            res = self._get_legacy_v2(path) if use_v2 else self._get(path)
            if res.get("ok") and "firstDegreeSize" in (res.get("data") or {}):
                return res
        return res

    # ─── r_member_profileAnalytics ────────────────────────────────────────────
    def get_profile_views(self) -> dict:
        """Seguidores do perfil pessoal (lifetime + evolução últimos 30 dias via memberFollowersCount)."""
        from datetime import timedelta
        life = self._get("/rest/memberFollowersCount?q=me")
        end_dt = datetime.utcnow()
        start_dt = end_dt - timedelta(days=30)
        dr = (
            f"(start:(year:{start_dt.year},month:{start_dt.month},day:{start_dt.day}),"
            f"end:(year:{end_dt.year},month:{end_dt.month},day:{end_dt.day}))"
        )
        daily = self._get(f"/rest/memberFollowersCount?q=dateRange&dateRange={dr}")

        lifetime_count = 0
        if life.get("ok"):
            els = (life.get("data") or {}).get("elements") or []
            if els:
                lifetime_count = int(els[0].get("memberFollowersCount", 0) or 0)

        daily_elements = (daily.get("data") or {}).get("elements") or [] if daily.get("ok") else []
        ok = bool(life.get("ok") or daily.get("ok"))
        return {
            "ok": ok,
            "data": {
                "followers_count": lifetime_count,
                "elements": daily_elements,
            },
            "status": None if ok else (life.get("status") or daily.get("status")),
            "error": "" if ok else (life.get("error") or daily.get("error") or "")[:240],
        }

    # ─── r_member_postAnalytics ───────────────────────────────────────────────
    def get_member_post_analytics(self) -> dict:
        """Analytics agregados dos posts pessoais (últimos 30 dias via memberCreatorPostAnalytics)."""
        from concurrent.futures import ThreadPoolExecutor
        from datetime import timedelta

        end_dt = datetime.utcnow()
        start_dt = end_dt - timedelta(days=30)
        dr = (
            f"(start:(year:{start_dt.year},month:{start_dt.month},day:{start_dt.day}),"
            f"end:(year:{end_dt.year},month:{end_dt.month},day:{end_dt.day}))"
        )
        metrics = [
            ("IMPRESSION", "impressions"),
            ("MEMBERS_REACHED", "members_reached"),
            ("REACTION", "reactions"),
            ("COMMENT", "comments"),
            ("RESHARE", "reshares"),
        ]

        def _fetch_metric(pair):
            qtype, key = pair
            path = (
                f"/rest/memberCreatorPostAnalytics?q=me&queryType={qtype}"
                f"&aggregation=TOTAL&dateRange={dr}"
            )
            r = self._get(path)
            val = 0
            if r.get("ok"):
                for el in (r.get("data") or {}).get("elements") or []:
                    val += int(el.get("count", 0) or 0)
            return key, val, r

        totals = {}
        any_ok = False
        first_err = ""
        first_status = None
        with ThreadPoolExecutor(max_workers=5) as pool:
            for key, val, r in pool.map(_fetch_metric, metrics):
                totals[key] = val
                if r.get("ok"):
                    any_ok = True
                elif not first_err:
                    first_status = r.get("status")
                    first_err = (r.get("error") or "")[:240]

        return {
            "ok": any_ok,
            "data": {"totals": totals, "period_days": 30},
            "status": None if any_ok else first_status,
            "error": "" if any_ok else first_err,
        }

    # ─── Dashboard combinado ──────────────────────────────────────────────────
    def get_dashboard_summary(self) -> dict:
        """Agrega dados principais para o dashboard executivo."""
        followers = self.get_follower_count()
        follower_count = self.resolve_follower_count(followers_res=followers)
        stats = self.get_share_statistics_last_12m()
        org = self.get_org_info()
        me = self.get_me()

        total_impressions = 0
        total_engagement = 0.0
        total_likes = 0
        total_comments = 0
        monthly_data = []

        if stats.get("ok"):
            elements = stats["data"].get("elements", [])
            for el in elements:
                s = el.get("totalShareStatistics", {})
                total_impressions += s.get("impressionCount", 0)
                total_likes += s.get("likeCount", 0)
                total_comments += s.get("commentCount", 0)
                total_engagement += s.get("engagement", 0.0)
                monthly_data.append({
                    "period_start": el.get("timeRange", {}).get("start"),
                    "impressions": s.get("impressionCount", 0),
                    "likes": s.get("likeCount", 0),
                    "comments": s.get("commentCount", 0),
                    "shares": s.get("shareCount", 0),
                    "clicks": s.get("clickCount", 0),
                    "unique_impressions": s.get("uniqueImpressionsCount", 0),
                    "engagement": round(s.get("engagement", 0.0) * 100, 2),
                })

        org_name = "VisionAI"
        org_vanity = "visionaicombr"
        if org.get("ok"):
            org_name = org["data"].get("localizedName", org_name)
            org_vanity = org["data"].get("vanityName", org_vanity)

        person_name = "Hugo Marques"
        if me.get("ok"):
            person_name = f"{me['data'].get('localizedFirstName','')} {me['data'].get('localizedLastName','')}".strip()

        return {
            "org": {
                "id": self.org_id,
                "name": org_name,
                "vanity": org_vanity,
                "url": f"https://www.linkedin.com/company/{org_vanity}",
            },
            "person": {
                "urn": self.person_urn,
                "name": person_name,
            },
            "kpis": {
                "followers": follower_count,
                "total_impressions_12m": total_impressions,
                "total_likes_12m": total_likes,
                "total_comments_12m": total_comments,
                "avg_engagement_pct": round(total_engagement / max(len(monthly_data), 1) * 100, 2),
            },
            "monthly_data": monthly_data,
            "diagnostics": {
                "share_stats_ok": bool(stats.get("ok")),
                "share_stats_source": stats.get("source", ""),
                "share_stats_status": stats.get("status"),
                "share_stats_error": (stats.get("error") or "")[:240] if not stats.get("ok") else "",
            },
        }


class LinkedInPersonal(LinkedInCorporate):
    """
    Cliente LinkedIn para o PERFIL PESSOAL (App Hugo_Marques_app 245590406).
    Configuração isolada (tabela linkedin_personal_config + LINKEDIN_PERSONAL_*),
    escopos mínimos: openid profile email w_member_social.
    """

    CONFIG_MODEL_NAME = "PersonalLinkedInConfig"
    ENV_PREFIX = "LINKEDIN_PERSONAL_"
    OAUTH_SCOPES = "openid profile email w_member_social"
    DEFAULT_CLIENT_ID = "77ui5kjw4f7t96"

    def get_userinfo(self) -> dict:
        """OpenID Connect userinfo (nome, foto, e-mail e sub -> person URN)."""
        try:
            r = requests.get(
                f"{LI_BASE}/v2/userinfo",
                headers={"Authorization": f"Bearer {self.token}"},
                timeout=15,
            )
            if r.status_code == 200:
                return {"ok": True, "data": r.json()}
            return {"ok": False, "status": r.status_code, "error": r.text[:240]}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    def _sync_person_urn(self) -> None:
        info = self.get_userinfo()
        sub = (info.get("data") or {}).get("sub") if info.get("ok") else ""
        if sub:
            urn = f"urn:li:person:{sub}"
            if urn != self.person_urn:
                self.save_config({"person_urn": urn}, sync_env=True)

    def exchange_oauth_code(self, code: str, redirect_uri: str) -> dict:
        res = super().exchange_oauth_code(code, redirect_uri)
        if res.get("ok"):
            self._sync_person_urn()
            res["config"] = self.get_public_config()
        return res

    def test_connection(self) -> dict:
        if not self.token:
            return {"ok": False, "connected": False, "error": "Perfil pessoal ainda não conectado via OAuth."}
        info = self.get_userinfo()
        if not info.get("ok"):
            return {"ok": False, "connected": False, "error": info.get("error") or "Token inválido ou expirado."}
        data = info["data"]
        if data.get("sub") and f"urn:li:person:{data['sub']}" != self.person_urn:
            self._sync_person_urn()
        return {
            "ok": True,
            "connected": True,
            "person_name": data.get("name", ""),
            "email": data.get("email", ""),
            "picture": data.get("picture", ""),
            "person_urn": self.person_urn,
            "api_version": self.api_version,
            "error": "",
        }
