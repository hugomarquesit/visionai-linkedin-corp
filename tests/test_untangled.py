"""
Behavioral regression tests for the untangled LinkDin codebase.
Uses isolated temporary SQLite databases and mocked HTTP — no network calls,
no mutation of live databases or .env files.
"""

import base64
import os
import sys
import tempfile
import unittest

CORP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT_DIR = os.path.dirname(CORP_DIR)
if CORP_DIR not in sys.path:
    sys.path.insert(0, CORP_DIR)
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import database
from llm_gateway import (
    LLMGateway,
    MODEL_CATALOG,
    mask_secret,
    parse_llm_json,
    resolve_model_spec,
    strip_thinking_tags,
    update_env_file,
)
from media_renderer import generate_svg_banner, wrap_svg_tspans


class TestLLMJsonParser(unittest.TestCase):
    def test_parses_fenced_json_with_thinking_and_trailing_comma(self):
        raw = '<think>plan step</think>\n```json\n{"content": "Post true value", "score": 92,}\n```'
        parsed = parse_llm_json(raw, expect="object")
        self.assertEqual(parsed, {"content": "Post true value", "score": 92})

    def test_preserves_boolean_words_inside_strings(self):
        raw = '{"text": "Keep true, false, and null inside copy intact"}'
        parsed = parse_llm_json(raw, expect="object")
        self.assertEqual(parsed["text"], "Keep true, false, and null inside copy intact")

    def test_recovers_truncated_array(self):
        raw = 'Here is the list:\n[{"id": 1, "title": "A"}, {"id": 2, "title": "B"}'
        parsed = parse_llm_json(raw, expect="array")
        self.assertIsInstance(parsed, list)
        self.assertEqual(len(parsed), 2)

    def test_rejects_wrong_expected_container(self):
        self.assertIsNone(parse_llm_json('{"a": 1}', expect="array"))
        self.assertIsNone(parse_llm_json('[1, 2]', expect="object"))


class TestModelAdaptersAndKeyPersistence(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp_env = os.path.join(self._tmp.name, ".env")
        self.tmp_db = os.path.join(self._tmp.name, "test.db")
        with open(self.tmp_env, "w", encoding="utf-8") as f:
            f.write("# preserve comment\nKEEP_ME=unchanged\nNVIDIA_API_KEY=old_val\n")

        self._orig_engine = database.engine
        self._orig_session = database.SessionLocal
        test_engine = create_engine(f"sqlite:///{self.tmp_db}", connect_args={"check_same_thread": False})
        database.engine = test_engine
        database.SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)
        database.Base.metadata.create_all(bind=test_engine)

    def tearDown(self):
        database.engine = self._orig_engine
        database.SessionLocal = self._orig_session
        self._tmp.cleanup()

    def test_adapters_adapt_payload_per_model_family(self):
        gw = LLMGateway(env_path=self.tmp_env)
        gw.config["enable_thinking"] = True
        gw.config["reasoning_effort"] = "high"

        nemotron = gw._build_nvidia_chat_payload("nvidia/nemotron-3.5-lightning-30b-a3b", "hi", 0.7, 512, json_mode=False)
        self.assertEqual(nemotron["chat_template_kwargs"], {"enable_thinking": True})
        self.assertEqual(nemotron["reasoning_budget"], 4096)
        self.assertNotIn("reasoning_effort", nemotron)

        nemotron_json = gw._build_nvidia_chat_payload("nvidia/nemotron-3.5-super-vl-120b-a12b", "hi", 0.7, 512, json_mode=True)
        self.assertEqual(nemotron_json["chat_template_kwargs"], {"enable_thinking": False})
        self.assertEqual(nemotron_json["response_format"], {"type": "json_object"})

        mistral = gw._build_nvidia_chat_payload("mistralai/mistral-large-4-1t-a52b", "hi", 0.7, 512, json_mode=False)
        self.assertEqual(mistral["reasoning_effort"], "high")
        self.assertNotIn("chat_template_kwargs", mistral)

        glm = gw._build_nvidia_chat_payload("z-ai/glm-5.3-flash", "hi", 0.7, 512, json_mode=False)
        self.assertNotIn("reasoning_effort", glm)
        self.assertNotIn("chat_template_kwargs", glm)

    def test_custom_and_image_model_resolution(self):
        self.assertEqual(resolve_model_spec("black-forest-labs/flux.2-klein-4b")["default_steps"], 4)
        self.assertEqual(resolve_model_spec("black-forest-labs/flux-3-image-klein")["default_steps"], 50)
        self.assertEqual(resolve_model_spec("nvidia/nemotron-future-v9")["reasoning_style"], "nemotron_thinking")
        self.assertGreaterEqual(len(MODEL_CATALOG), 20)

    def test_save_config_persists_db_env_and_masks_secrets(self):
        gw = LLMGateway(env_path=self.tmp_env)
        pub = gw.save_config(
            {
                "text_provider": "nvidia",
                "text_model": "mistralai/mistral-large-4-1t-a52b",
                "nvidia_api_key": "nvapi-secret12345678\nINJECT=evil",
            },
            sync_env=True,
        )
        self.assertNotIn("nvidia_api_key", pub)
        self.assertTrue(pub["nvidia_key_configured"])
        self.assertIn("••••", pub["nvidia_key_masked"])

        with open(self.tmp_env, encoding="utf-8") as f:
            env_content = f.read()
        self.assertIn("KEEP_ME=unchanged", env_content)
        self.assertNotIn("\nINJECT=evil", env_content)
        self.assertEqual(mask_secret("nvapi-1234567890"), "nvapi-••••••7890")
        self.assertEqual(strip_thinking_tags("<think>x</think>OK"), "OK")

    def test_clearing_gemini_key_disables_all_gemini_models_and_switches_to_nvidia(self):
        gw = LLMGateway(env_path=self.tmp_env)
        gw.save_config(
            {
                "text_provider": "gemini",
                "text_model": "gemini-2.5-flash",
                "image_provider": "gemini",
                "image_model": "gemini-2.5-flash-image",
                "nvidia_api_key": "nvapi-activekey12345",
                "gemini_api_key": "AIzaTempKey123456789",
            },
            sync_env=True,
        )
        pub = gw.save_config({"clear_gemini_key": True}, sync_env=True)
        self.assertFalse(pub["gemini_key_configured"])
        self.assertTrue(pub["nvidia_key_configured"])
        self.assertEqual(pub["text_provider"], "nvidia")
        self.assertEqual(pub["image_provider"], "nvidia")

        catalog = gw.get_catalog_with_status()
        gemini_models = [m for m in catalog if m["provider"] == "gemini"]
        nvidia_models = [m for m in catalog if m["provider"] == "nvidia"]
        self.assertTrue(all(m["enabled"] is False for m in gemini_models))
        self.assertTrue(all(m["enabled"] is True for m in nvidia_models))


class TestMediaRendererAndBrandDNA(unittest.TestCase):
    def test_svg_banner_escapes_html_and_wraps_text(self):
        b64 = generate_svg_banner("AI & ROI <2026> para C-Levels", database.DEFAULT_BRAND_DNA)
        svg = base64.b64decode(b64).decode("utf-8")
        self.assertIn("<svg", svg)
        self.assertIn("AI &amp; ROI &lt;2026&gt;", svg)
        self.assertIn("#15803D", svg)
        self.assertEqual(database.DEFAULT_BRAND_DNA["company_name"], "VisionAI")
        tspans = wrap_svg_tspans("one two three four five six", max_chars=10, x=50, dy=20, max_lines=2)
        self.assertEqual(tspans.count("<tspan"), 2)

        # Founder voice_mode must be 100% isolated from VisionAI / RTSP / <50ms corporate branding
        b64_founder = generate_svg_banner(
            "SAP Joule e Microsoft Copilot na prática",
            database.DEFAULT_BRAND_DNA,
            category="Arquitetura Enterprise",
            voice_mode="founder",
        )
        svg_founder = base64.b64decode(b64_founder).decode("utf-8")
        self.assertIn("Hugo Marques", svg_founder)
        self.assertIn("linkedin.com/in/hugomarques", svg_founder)
        self.assertNotIn("VisionAI", svg_founder)
        self.assertNotIn("visionai.com.br", svg_founder)
        self.assertNotIn("RTSP", svg_founder)
        self.assertNotIn("50ms", svg_founder)

    def test_clean_post_content_preserves_hashtags_and_fixes_missing_first_hash(self):
        from gemini_studio import _clean_post_content
        raw = "## Título\n\nTexto **forte**.\n\nVisaoComputacional #EdgeAI #VisionAI"
        cleaned = _clean_post_content(raw)
        self.assertNotIn("##", cleaned)
        self.assertNotIn("**", cleaned)
        self.assertIn("#VisaoComputacional #EdgeAI #VisionAI", cleaned)


class TestRootTrendEngine(unittest.TestCase):
    def test_empty_themes_returns_empty_list(self):
        from trend_engine import TrendEngine
        self.assertEqual(TrendEngine().get_latest_trends([]), [])
        self.assertEqual(TrendEngine().get_latest_trends(None), [])


class TestProviderAgnosticResearchAndGuards(unittest.TestCase):
    def test_arxiv_atom_and_rss_news_parsers(self):
        from research_fetcher import parse_arxiv_atom, parse_rss_news

        atom_xml = b"""<?xml version="1.0" encoding="UTF-8"?>
        <feed xmlns="http://www.w3.org/2005/Atom">
          <entry>
            <id>http://arxiv.org/abs/2605.12345v1</id>
            <title>Edge Vision Transformers for Industrial Safety</title>
            <summary>Real-time PPE detection on edge GPUs.</summary>
            <published>2026-05-10T00:00:00Z</published>
            <author><name>Jane Doe</name></author>
          </entry>
        </feed>"""
        papers = parse_arxiv_atom(atom_xml, limit=5)
        self.assertEqual(len(papers), 1)
        self.assertEqual(papers[0]["paper_id"], "2605.12345")
        self.assertEqual(papers[0]["paper_url"], "https://arxiv.org/abs/2605.12345")

        rss_xml = b"""<rss><channel><item>
          <title>Edge AI cresce 40% na industria</title>
          <link>https://example.com/news/1</link>
          <description>&lt;a href=&quot;https://example.com&quot;&gt;SAP Joule &amp;amp; Copilot&lt;/a&gt;&amp;nbsp;&amp;nbsp;TechNews</description>
          <source>TechNews</source>
        </item></channel></rss>"""
        news = parse_rss_news(rss_xml, limit=5)
        self.assertEqual(len(news), 1)
        self.assertNotIn("&nbsp;", news[0]["snippet"])
        self.assertIn("SAP Joule & Copilot", news[0]["snippet"])
        self.assertEqual(news[0]["source"], "TechNews")

    def test_zero_active_providers_fails_fast(self):
        with tempfile.TemporaryDirectory() as td:
            gw = LLMGateway(env_path=os.path.join(td, ".env"))
            gw.config["nvidia_api_key"] = ""
            gw.config["gemini_api_key"] = ""
            out = gw.generate_text("hello")
            self.assertIn("Nenhum provedor ativo", out)

    def test_linkedin_config_persistence_and_oauth_url(self):
        from linkedin_corp import LinkedInCorporate
        with tempfile.TemporaryDirectory() as td:
            tmp_env = os.path.join(td, ".env")
            tmp_db = os.path.join(td, "li_test.db")
            orig_e, orig_s = database.engine, database.SessionLocal
            try:
                te = create_engine(f"sqlite:///{tmp_db}", connect_args={"check_same_thread": False})
                database.engine = te
                database.SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=te)
                database.Base.metadata.create_all(bind=te)

                li = LinkedInCorporate(env_path=tmp_env)
                saved = li.save_config(
                    {
                        "client_id": "77testclient",
                        "client_secret": "supersecretvalue123",
                        "access_token": "AQV_token_1234567890",
                        "org_id": "106355456",
                        "api_version": "202604",
                    },
                    sync_env=True,
                )
                self.assertTrue(saved["access_token_configured"])
                self.assertNotIn("access_token", saved)
                self.assertIn("••••", saved["access_token_masked"])
                url = li.get_oauth_authorize_url("https://corp.visionai.com.br/api/linkedin/oauth/callback")
                self.assertIn("client_id=77testclient", url)
                self.assertIn("redirect_uri=https%3A%2F%2Fcorp.visionai.com.br", url)
            finally:
                database.engine, database.SessionLocal = orig_e, orig_s

    def test_linkedin_dashboard_follower_fallback_and_restli2_share_stats(self):
        from unittest.mock import patch
        import linkedin_corp

        li = linkedin_corp.LinkedInCorporate()
        li.org_id = "106355456"
        li._rebuild_headers()

        # 1. Follower count falls back to follower_statistics when networkSizes returns 0
        count = li.resolve_follower_count(
            followers_res={"ok": False, "status": 400},
            stats_res={
                "ok": True,
                "data": {
                    "elements": [
                        {
                            "followerCountsByStaffCountRange": [
                                {"followerCounts": {"organicFollowerCount": 5, "paidFollowerCount": 0}},
                                {"followerCounts": {"organicFollowerCount": 2, "paidFollowerCount": 0}},
                            ]
                        }
                    ]
                },
            },
        )
        self.assertEqual(count, 7)

        # 2. get_share_statistics calls /rest/organizationalEntityShareStatistics with Rest.li 2.0 tuple syntax
        called_paths = []

        def fake_get(path, params=None, _retry=True):
            called_paths.append(path)
            if "timeIntervals=(timeRange:" in path:
                return {
                    "ok": True,
                    "data": {
                        "elements": [
                            {
                                "timeRange": {"start": 1767225600000},
                                "totalShareStatistics": {
                                    "impressionCount": 420,
                                    "likeCount": 18,
                                    "commentCount": 4,
                                    "shareCount": 2,
                                    "clickCount": 11,
                                    "uniqueImpressionsCount": 310,
                                    "engagement": 0.083,
                                },
                            }
                        ]
                    },
                }
            return {"ok": False, "status": 404}

        with patch.object(li, "_get", side_effect=fake_get):
            res = li.get_share_statistics(1735689600000, 1767225600000, "MONTH")
            self.assertTrue(res["ok"])
            self.assertEqual(res["source"], "rest_timebound")
            self.assertTrue(any("urn%3Ali%3Aorganization%3A106355456" in p for p in called_paths))
            self.assertTrue(any("timeGranularityType:MONTH" in p for p in called_paths))

    def test_growth_agent_uses_inkling_primary_and_falls_back_cleanly(self):
        import json
        import tempfile
        import database
        import llm_gateway
        import growth_agent
        from sqlalchemy import create_engine
        from sqlalchemy.orm import sessionmaker

        # Verify thinkingmachines/inkling-2-small is registered in MODEL_CATALOG
        ids = {m["id"] for m in llm_gateway.MODEL_CATALOG}
        self.assertIn("thinkingmachines/inkling-2-small", ids)

        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = os.path.join(tmpdir, "agent_test.db")
            orig_e, orig_s = database.engine, database.SessionLocal
            try:
                database.engine = create_engine(f"sqlite:///{db_path}", connect_args={"check_same_thread": False})
                database.SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=database.engine)
                database.Base.metadata.create_all(bind=database.engine)

                class FakeGateway:
                    config = {
                        "nvidia_api_key": "nvapi-fake",
                        "text_model": "nvidia/nemotron-3.5-super-vl-120b-a12b",
                    }
                    last_used_model = "nvidia/nemotron-3.5-super-vl-120b-a12b"
                    called_primary = False

                    def _call_nvidia_chat(self, model_id, prompt, **kwargs):
                        self.called_primary = (model_id == "thinkingmachines/inkling-2-small")
                        raise TimeoutError("simulated timeout")

                    def generate_text(self, prompt, **kwargs):
                        assert "SKILL 1: CONHECIMENTO DA EMPRESA" in prompt
                        assert "SKILL 2: ENGENHARIA" in prompt
                        assert "SKILL 3: MARKETING ATIVO" in prompt
                        return json.dumps({
                            "health_score": 68,
                            "summary": "Página VisionAI com 7 seguidores e 698 impressões.",
                            "diagnosis": [{"area": "Funil", "severity": "alta", "finding": "Zero comentários."}],
                            "actions": [{
                                "title": "Destravar comentários técnicos",
                                "category": "engenharia",
                                "priority": "alta",
                                "rationale": "Falta pergunta aberta.",
                                "suggested_topic": "Falsos alarmes em CFTV via RTSP",
                                "suggested_objective": "engenharia_campo",
                                "cta_label": "Gerar Post Corretivo",
                            }],
                        })

                class FakeLI:
                    def get_dashboard_summary(self):
                        return {"org": {"name": "VisionAI"}, "kpis": {"followers": 7, "total_impressions_12m": 698, "total_likes_12m": 3, "total_comments_12m": 0, "avg_engagement_pct": 3.67}, "monthly_data": []}
                    def get_org_posts(self, count=10):
                        return {"ok": True, "posts": [{"lifecycle_state": "PUBLISHED", "created_at": 1767225600000, "text": "Post teste VisionAI"}]}

                gw = FakeGateway()
                agent = growth_agent.VisionAIGrowthAgent(gw, FakeLI())
                rep = agent.run_audit(trigger="manual")
                self.assertTrue(gw.called_primary)
                self.assertTrue(rep["ok"])
                self.assertTrue(rep["fallback_used"])
                self.assertEqual(rep["health_score"], 68)
                self.assertEqual(len(agent.list_audits()), 1)
            finally:
                database.engine, database.SessionLocal = orig_e, orig_s

    def test_telegram_governor_security_and_approval_queue_lifecycle(self):
        import tempfile
        import database
        import telegram_governor
        from sqlalchemy import create_engine
        from sqlalchemy.orm import sessionmaker

        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = os.path.join(tmpdir, "gov_test.db")
            env_path = os.path.join(tmpdir, ".env")
            orig_e, orig_s = database.engine, database.SessionLocal
            try:
                database.engine = create_engine(f"sqlite:///{db_path}", connect_args={"check_same_thread": False})
                database.SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=database.engine)
                database.Base.metadata.create_all(bind=database.engine)

                gov = telegram_governor.TelegramGovernor(env_path=env_path)
                gov.save_config(
                    {"bot_token": "123456:ABCDEF_SECRET_TOKEN", "chat_id": "99887766", "webhook_secret": "sec123", "enabled": True},
                    sync_env=True,
                )
                pub = gov.get_public_config()
                self.assertTrue(pub["configured"])
                self.assertIn("••••", pub["bot_token_masked"])

                # Enqueue item (no network)
                enq = gov.enqueue_approval(
                    item_type="post_org",
                    title="Teste Governança",
                    content="Post técnico VisionAI sobre CFTV/RTSP",
                    notify_telegram=False,
                )
                self.assertTrue(enq["ok"])
                item_id = enq["id"]

                # Reject unauthorized secret & unauthorized chat_id
                r_bad_sec = gov.handle_webhook_update({"callback_query": {}}, "wrong_sec", None, None)
                self.assertEqual(r_bad_sec.get("status"), 403)
                r_bad_chat = gov.handle_webhook_update(
                    {"callback_query": {"id": "1", "data": f"gov_rej:{item_id}", "message": {"chat": {"id": "111111"}}}},
                    "sec123",
                    None,
                    None,
                )
                self.assertEqual(r_bad_chat.get("status"), 403)

                # Authorized reject via web_admin
                dec = gov.decide_item(item_id, "reject", "web_admin", None)
                self.assertEqual(dec["status"], "rejected")
                queue = gov.list_queue()
                self.assertEqual(queue[0]["status"], "rejected")
                self.assertEqual(queue[0]["decided_by"], "web_admin")
            finally:
                database.engine, database.SessionLocal = orig_e, orig_s

    def test_growth_agent_anti_duplication_discards_org_and_personal_overlaps(self):
        import growth_agent

        existing = [
            "Como transformar câmeras de segurança CFTV em visão computacional industrial via RTSP sem troca de hardware",
            "SAP Joule agentes autônomos integrados ao ERP corporativo com governança humana",
        ]
        candidates = [
            {"title": "Câmeras CFTV com visão computacional industrial via RTSP", "snippet": "Sem troca de hardware"},
            {"title": "SAP Joule e agentes autônomos no ERP corporativo", "snippet": "Governança"},
            {"title": "Novos sensores térmicos offline para detecção de estresse hídrico em soja", "snippet": "Produtividade no campo"},
        ]
        fresh, discarded = growth_agent.filter_duplicate_candidates(candidates, existing)
        self.assertEqual(discarded, 2)
        self.assertEqual(len(fresh), 1)
        self.assertIn("soja", fresh[0]["title"])


if __name__ == "__main__":
    unittest.main()
