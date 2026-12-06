"""
Web & Academic Research Fetcher for VisionAI Corporate LinkedIn Manager.
Handles live ArXiv/HuggingFace PDF extraction, HTML parsing via BeautifulSoup,
and lazy website scraping with a real 24-hour cache TTL.
"""

import datetime
import io
import re
from typing import List

import requests
from bs4 import BeautifulSoup
from pypdf import PdfReader

from database import ScrapedKnowledge, db_session

USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) VisionAI Research Fetcher"
SCRAPE_TTL_HOURS = 24


def extract_pdf_text(pdf_bytes: bytes, max_pages: int = 5, max_chars: int = 15000) -> str:
    """Extracts up to max_pages of text from raw PDF bytes."""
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
