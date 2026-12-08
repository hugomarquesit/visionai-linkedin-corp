"""
Web & Academic Research Fetcher for VisionAI Corporate LinkedIn Manager.
Handles live ArXiv/HuggingFace PDF extraction, HTML parsing via BeautifulSoup,
and lazy website scraping with a real 24-hour cache TTL.
"""

import datetime
import io
import re
import urllib.parse
import xml.etree.ElementTree as ET
from typing import List

import requests

from database import ScrapedKnowledge, db_session

USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) VisionAI Research Fetcher"
SCRAPE_TTL_HOURS = 24


def parse_arxiv_atom(xml_content: bytes, limit: int = 5) -> List[dict]:
    """Parses ArXiv Atom XML feed into normalized paper dicts."""
    ns = {"atom": "http://www.w3.org/2005/Atom"}
    root = ET.fromstring(xml_content)
    papers: List[dict] = []
    for entry in root.findall("atom:entry", ns)[:limit]:
        raw_id = (entry.findtext("atom:id", default="", namespaces=ns) or "").strip()
        paper_id = raw_id.rsplit("/", 1)[-1].split("v")[0] if raw_id else ""
        title = re.sub(r"\s+", " ", (entry.findtext("atom:title", default="", namespaces=ns) or "")).strip()
        summary = re.sub(r"\s+", " ", (entry.findtext("atom:summary", default="", namespaces=ns) or "")).strip()
        published = (entry.findtext("atom:published", default="", namespaces=ns) or "")[:10]
        authors = [
            (a.findtext("atom:name", default="", namespaces=ns) or "").strip()
            for a in entry.findall("atom:author", ns)
        ]
        if title:
            papers.append(
                {
                    "paper_id": paper_id,
                    "title": title,
                    "summary": summary[:320] + ("..." if len(summary) > 320 else ""),
                    "authors": ", ".join([a for a in authors if a][:3]) or "Pesquisadores ArXiv",
                    "paper_url": f"https://arxiv.org/abs/{paper_id}" if paper_id else raw_id,
                    "published_at": published,
                    "source": "ArXiv API",
                }
            )
    return papers


def search_arxiv_papers(query: str, limit: int = 5) -> List[dict]:
    """Queries the official public ArXiv API directly (zero LLM/Gemini dependency)."""
    if not query or not query.strip():
        return []
    encoded = urllib.parse.quote(query.strip())
    url = f"https://export.arxiv.org/api/query?search_query=all:{encoded}&sortBy=submittedDate&sortOrder=descending&max_results={limit}"
    try:
        resp = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=12)
        if resp.status_code == 200:
            return parse_arxiv_atom(resp.content, limit=limit)
    except Exception as e:
        print(f"Aviso na busca ArXiv API para '{query}': {e}")
    return []


def _parse_pub_timestamp(pub_str: str) -> float:
    if not pub_str:
        return 0.0
    try:
        from email.utils import parsedate_to_datetime
        return parsedate_to_datetime(pub_str).timestamp()
    except Exception:
        pass
    try:
        import datetime as _dt
        return _dt.datetime.fromisoformat(pub_str.replace("Z", "+00:00")).timestamp()
    except Exception:
        return 0.0


def _unwrap_bing_url(raw_url: str) -> str:
    """Extracts the real publisher URL from Bing News RSS redirect links."""
    if not raw_url:
        return ""
    try:
        parsed = urllib.parse.urlparse(raw_url)
        if "bing.com" in parsed.netloc:
            qs = urllib.parse.parse_qs(parsed.query)
            if qs.get("url"):
                return qs["url"][0]
    except Exception:
        pass
    return raw_url


def parse_rss_news(xml_content: bytes, limit: int = 8) -> List[dict]:
    """Parses standard RSS 2.0 XML (Google News / Bing News) into structured article dicts."""
    import html as _html
    root = ET.fromstring(xml_content)
    items: List[dict] = []
    for item in root.findall(".//item")[:limit]:
        raw_title = _html.unescape((item.findtext("title") or "").strip())
        raw_link = (item.findtext("link") or "").strip()
        link = _unwrap_bing_url(raw_link)
        pub_date = (item.findtext("pubDate") or "").strip()
        desc = _html.unescape((item.findtext("description") or "").strip())
        # Strip HTML tags & non-breaking spaces from RSS description snippet
        clean_desc = re.sub(r"<[^>]+>", " ", desc).replace("\xa0", " ")
        clean_desc = re.sub(r"\s+", " ", clean_desc).strip()[:320]

        source_el = item.find("source")
        if source_el is None:
            source_el = item.find("{http://www.bing.com/news}Source")
        source_name = (source_el.text or "").strip() if source_el is not None and source_el.text else ""
        if not source_name and " - " in raw_title:
            raw_title, source_name = [p.strip() for p in raw_title.rsplit(" - ", 1)]
        source_name = source_name or "Imprensa Web"
        if raw_title and link:
            items.append({
                "title": raw_title,
                "url": link,
                "snippet": clean_desc,
                "published": pub_date,
                "published_at": pub_date[:16] if pub_date else "",
                "published_ts": _parse_pub_timestamp(pub_date),
                "source": source_name,
                "source_name": source_name,
                "source_type": "imprensa",
                "direct_url": "news.google.com" not in link,
            })
    return items


def search_hacker_news(query: str, limit: int = 5) -> List[dict]:
    """Fetches real engineering discussions from Hacker News Algolia API (free, ranked by relevance/points)."""
    if not query:
        return []
    q = urllib.parse.quote(query.strip())
    url = f"https://hn.algolia.com/api/v1/search?query={q}&tags=story&hitsPerPage={int(limit)}"
    try:
        resp = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=8)
        if resp.status_code == 200:
            hits = (resp.json() or {}).get("hits") or []
            out: List[dict] = []
            for h in hits:
                title = (h.get("title") or "").strip()
                art_url = (h.get("url") or "").strip() or f"https://news.ycombinator.com/item?id={h.get('objectID', '')}"
                pts = int(h.get("points") or 0)
                cmts = int(h.get("num_comments") or 0)
                created = str(h.get("created_at") or "")
                if title and pts >= 5:
                    out.append({
                        "title": title,
                        "url": art_url,
                        "snippet": f"Debate técnico no Hacker News ({pts} pontos · {cmts} comentários).",
                        "published": created,
                        "published_at": created[:10],
                        "published_ts": _parse_pub_timestamp(created),
                        "source": "Hacker News",
                        "source_name": f"Hacker News ({pts} pts · {cmts} cmts)",
                        "source_type": "debate_tecnico",
                        "direct_url": True,
                    })
            return out
    except Exception as e:
        print(f"Aviso na busca Hacker News para '{query}': {e}")
    return []


def search_live_web_news(query: str = "Inteligencia Artificial B2B Edge AI", limit: int = 12) -> List[dict]:
    """
    Parallel multi-source live search across:
    - Bing News RSS (PT-BR + EN-US -> direct publisher URLs for real article extraction!)
    - Google News RSS (PT-BR + EN-US -> broad Brazilian & global press coverage)
    - Hacker News Algolia API (real engineering community debates with points/comments)
    Deduplicates and ranks by recency + direct URL quality.
    """
    from concurrent.futures import ThreadPoolExecutor

    q = urllib.parse.quote((query or "Inteligencia Artificial B2B").strip())
    rss_feeds = [
        f"https://www.bing.com/news/search?q={q}&format=rss&mkt=pt-BR",
        f"https://www.bing.com/news/search?q={q}&format=rss&mkt=en-US",
        f"https://news.google.com/rss/search?q={q}&hl=pt-BR&gl=BR&ceid=BR:pt-419",
        f"https://news.google.com/rss/search?q={q}&hl=en-US&gl=US&ceid=US:en",
    ]

    def _fetch_rss(url: str) -> List[dict]:
        try:
            resp = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=8)
            if resp.status_code == 200:
                return parse_rss_news(resp.content, limit=6)
        except Exception as e:
            print(f"Aviso RSS ({url[:45]}): {e}")
        return []

    collected: List[dict] = []
    with ThreadPoolExecutor(max_workers=5) as pool:
        futs = [pool.submit(_fetch_rss, u) for u in rss_feeds]
        futs.append(pool.submit(search_hacker_news, query or "AI", 4))
        for fut in futs:
            try:
                collected.extend(fut.result() or [])
            except Exception:
                pass

    # Deduplicate preferring direct publisher URLs
    deduped: List[dict] = []
    seen_titles = set()
    # Sort newest first, boosting direct URLs slightly over Google redirect wrappers
    collected.sort(
        key=lambda x: (x.get("published_ts", 0.0) + (86400 * 3 if x.get("direct_url") else 0)),
        reverse=True,
    )
    for it in collected:
        key = re.sub(r"[^a-z0-9]", "", it["title"].lower())[:55]
        if key and key not in seen_titles:
            seen_titles.add(key)
            deduped.append(it)
        if len(deduped) >= limit:
            break
    return deduped


def extract_pdf_text(pdf_bytes: bytes, max_pages: int = 5, max_chars: int = 15000) -> str:
    """Extracts up to max_pages of text from raw PDF bytes."""
    from pypdf import PdfReader
    reader = PdfReader(io.BytesIO(pdf_bytes))
    chunks: List[str] = []
    for page in reader.pages[:max_pages]:
        txt = page.extract_text()
        if txt:
            chunks.append(txt)
    return "\n".join(chunks)[:max_chars]


def extract_first_url(text: str) -> str:
    match = re.search(r"https?://[^\s]+", text or "")
    return match.group(0) if match else ""


def fetch_url_content(url: str, max_chars: int = 15000) -> str:
    """Fetches live text from an ArXiv paper, HuggingFace paper page, direct PDF, or web article."""
    if not url or not url.startswith("http"):
        return ""

    headers = {"User-Agent": USER_AGENT}

    arxiv_match = re.search(r"(\d{4}\.\d{4,5})", url)
    if arxiv_match:
        pdf_url = f"https://arxiv.org/pdf/{arxiv_match.group(1)}.pdf"
        try:
            r = requests.get(pdf_url, headers=headers, timeout=25)
            if r.status_code == 200 and len(r.content) > 1000:
                extracted = extract_pdf_text(r.content, max_chars=max_chars)
                if len(extracted) > 300:
                    return extracted
        except Exception as e:
            print(f"Aviso ao baixar PDF ArXiv {pdf_url}: {e}")

    if "huggingface.co/papers" in url or "arxiv.org" in url:
        try:
            r_page = requests.get(url, headers=headers, timeout=15)
            if r_page.status_code == 200:
                pdf_match = re.search(r"https?://arxiv\.org/pdf/\d{4}\.\d{4,5}(?:\.pdf)?", r_page.text)
                if pdf_match:
                    target_pdf = pdf_match.group(0)
                    if not target_pdf.endswith(".pdf"):
                        target_pdf += ".pdf"
                    r_pdf = requests.get(target_pdf, headers=headers, timeout=25)
                    if r_pdf.status_code == 200:
                        extracted = extract_pdf_text(r_pdf.content, max_chars=max_chars)
                        if len(extracted) > 300:
                            return extracted
        except Exception as e:
            print(f"Aviso ao extrair PDF de {url}: {e}")

    if url.lower().endswith(".pdf"):
        try:
            r = requests.get(url, headers=headers, timeout=25)
            if r.status_code == 200:
                extracted = extract_pdf_text(r.content, max_chars=max_chars)
                if len(extracted) > 300:
                    return extracted
        except Exception as e:
            print(f"Aviso ao ler PDF direto {url}: {e}")

    try:
        r = requests.get(url, headers=headers, timeout=15)
        if r.status_code == 200:
            from bs4 import BeautifulSoup
            soup = BeautifulSoup(r.text, "html.parser")
            for tag in soup(["script", "style", "noscript"]):
                tag.decompose()
            clean_text = re.sub(r"\s+", " ", soup.get_text(" ")).strip()
            if len(clean_text) > 200:
                return clean_text[:max_chars]
    except Exception as e:
        print(f"Aviso ao raspar URL {url}: {e}")

    return ""


def fetch_huggingface_daily_papers(limit: int = 5) -> List[dict]:
    """Fetches daily trending AI papers from HuggingFace Papers API."""
    papers: List[dict] = []
    try:
        resp = requests.get(
            "https://huggingface.co/api/daily_papers",
            headers={"User-Agent": USER_AGENT},
            timeout=8,
        )
        if resp.status_code != 200:
            return papers

        for item in resp.json()[:limit]:
            paper_data = item.get("paper", {})
            paper_id = paper_data.get("id", "")
            summary = paper_data.get("summary") or paper_data.get("abstract") or ""
            authors = [a.get("name", "") for a in paper_data.get("authors", []) if isinstance(a, dict)]
            papers.append(
                {
                    "paper_id": paper_id,
                    "title": paper_data.get("title", ""),
                    "summary": summary[:300] + ("..." if len(summary) > 300 else ""),
                    "authors": ", ".join(authors[:3]) if authors else "Pesquisadores IA",
                    "paper_url": f"https://huggingface.co/papers/{paper_id}" if paper_id else "https://huggingface.co/papers",
                    "published_at": (paper_data.get("publishedAt") or "")[:10],
                    "source": "HuggingFace Papers",
                }
            )
    except Exception as e:
        print(f"Aviso na API HuggingFace Papers: {e}")
    return papers


def scrape_website_context(website_url: str = "https://visionai.com.br") -> str:
    """Lazily scrapes institutional copy with a 24h SQLite cache."""
    cutoff = datetime.datetime.utcnow() - datetime.timedelta(hours=SCRAPE_TTL_HOURS)
    try:
        with db_session() as db:
            cached = db.query(ScrapedKnowledge).filter_by(category="institucional_v2").first()
            if cached and cached.content and cached.url == website_url and cached.updated_at and cached.updated_at >= cutoff:
                return f"\n\nCONTEÚDO DO SITE {website_url}:\n{cached.content}"

            home_resp = requests.get(website_url, timeout=4)
            js_urls = re.findall(r'/assets/[^"]+\.js', home_resp.text)
            js_denylist = {
                "function", "document", "var ", "const ", "return", "element", "import",
                "catch", "math", "void ", "==", "=>", "childlist", "undefined", "props",
                "classname", "queryselectorall", "addeventlistener", "dataset", "innerhtml",
            }
            extracted: List[str] = []
            seen = set()

            for js_path in js_urls[:2]:
                try:
                    js_resp = requests.get(f"{website_url.rstrip('/')}{js_path}", timeout=4)
                    for text in re.findall(r'"([^"\\]{25,300})"', js_resp.text):
                        t = text.strip()
                        if t in seen or t.startswith("http") or len(t.split()) < 3:
                            continue
                        if any(w in t.lower() for w in js_denylist):
                            continue
                        seen.add(t)
                        extracted.append(t)
                except Exception:
                    continue

            if extracted:
                joined = "\n".join(extracted[:50])
                if cached:
                    cached.content = joined
                    cached.updated_at = datetime.datetime.utcnow()
                else:
                    db.add(ScrapedKnowledge(category="institucional_v2", url=website_url, content=joined))
                db.commit()
                return f"\n\nCONTEÚDO DO SITE {website_url}:\n{joined}"
    except Exception as e:
        print(f"Aviso no scraping do site {website_url}: {e}")
    return ""
