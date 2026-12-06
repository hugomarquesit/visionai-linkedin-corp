"""
Visual, SVG, and PDF Carousel rendering for VisionAI Corporate LinkedIn Manager.
Isolates PIL/CairoSVG/pypdf graphics from LLM prompt orchestration.
"""

import base64
import html
import io
import os
from typing import Dict, List, Optional, Tuple

from PIL import Image

BRAND_PALETTE = {
    "primary": "#00E5FF",
    "accent": "#9EFF00",
    "secondary": "#0055FF",
    "dark_bg": "#050811",
    "card_bg": "#0f172a",
}

CAROUSEL_THEMES: Dict[str, Tuple[str, str, str]] = {
    "cyberpunk_neon": ("#030712", "#0f172a", "#9EFF00"),
    "editorial_magazine": ("#090d16", "#161f33", "#00E5FF"),
    "ad_banner": ("#050811", "#0c1e38", "#9EFF00"),
    "corporate_blue": ("#061020", "#0e2240", "#38BDF8"),
    "photo_pure": ("#050811", "#0f172a", "#9EFF00"),
}


def load_official_logo_b64() -> str:
    """Loads the brand logo from local corporate/ or container /app path."""
    candidates = [
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "logo.png"),
        "/app/logo.png",
    ]
    for path in candidates:
        if os.path.exists(path):
            try:
                img = Image.open(path).resize((96, 96), Image.Resampling.LANCZOS)
                buf = io.BytesIO()
                img.save(buf, format="PNG")
                return base64.b64encode(buf.getvalue()).decode("utf-8")
            except Exception as e:
                print(f"Aviso ao carregar logo de {path}: {e}")
    return ""


def wrap_svg_tspans(text: str, max_chars: int, x: int, dy: int, max_lines: int = 6) -> str:
    """Wraps plain text into escaped SVG <tspan> lines."""
    words = (text or "").split()
    lines: List[str] = []
    curr = ""
    for word in words:
        if len(curr) + len(word) + 1 <= max_chars:
            curr = f"{curr} {word}".strip()
        else:
            if curr:
                lines.append(curr)
            curr = word
    if curr:
        lines.append(curr)

    lines = lines[:max_lines]
    return "".join(
        f'<tspan x="{x}" dy="{0 if i == 0 else dy}">{html.escape(line)}</tspan>'
        for i, line in enumerate(lines)
    )


def generate_svg_banner(title: str, brand_dna: dict, category: str = "VisionAI Insights") -> str:
    """Generates a 1200x630 corporate SVG banner encoded as base64."""
    logo_b64 = load_official_logo_b64()
    logo_tag = (
        f'<image href="data:image/png;base64,{logo_b64}" x="0" y="0" width="44" height="44"/>'
        if logo_b64
        else '<rect x="0" y="0" width="44" height="44" rx="10" fill="url(#vision-grad)"/>'
    )

    first_line = (title or "VisionAI Insights").strip().split("\n")[0]
    clean_title = first_line.replace("#", "").replace("**", "").strip()
    if len(clean_title) > 85:
        clean_title = clean_title[:82] + "..."

    company = html.escape(brand_dna.get("company_name", "VisionAI").upper())
    website = html.escape(
        brand_dna.get("website_url", "visionai.com.br")
        .replace("https://", "")
        .replace("http://", "")
        .rstrip("/")
    )
    industry = html.escape(brand_dna.get("industry", "Inteligência Artificial & Edge AI")[:60])
    accent = BRAND_PALETTE["accent"]
    secondary = BRAND_PALETTE["secondary"]
    title_tspans = wrap_svg_tspans(clean_title, max_chars=34, x=130, dy=52, max_lines=3)

    svg_code = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 630" width="1200" height="630">
  <defs>
    <linearGradient id="bg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#050505"/>
      <stop offset="50%" stop-color="{BRAND_PALETTE['card_bg']}"/>
      <stop offset="100%" stop-color="#111111"/>
    </linearGradient>
    <linearGradient id="vision-grad" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{accent}"/>
      <stop offset="100%" stop-color="{secondary}"/>
    </linearGradient>
  </defs>
  <rect width="1200" height="630" fill="url(#bg)"/>
  <rect x="80" y="75" width="1040" height="480" rx="24" fill="rgba(255,255,255,0.04)" stroke="rgba(158,255,0,0.28)" stroke-width="1.5"/>
  <g transform="translate(130, 120)">
    {logo_tag}
    <text x="58" y="31" font-family="DejaVu Sans, Arial, sans-serif" font-weight="900" font-size="26" fill="#ffffff">{company}</text>
  </g>
  <g transform="translate(880, 125)">
    <rect width="195" height="34" rx="17" fill="rgba(158,255,0,0.12)" stroke="rgba(158,255,0,0.45)" stroke-width="1.5"/>
    <text x="97" y="22" font-family="DejaVu Sans, Arial, sans-serif" font-weight="700" font-size="11" fill="{accent}" text-anchor="middle">{html.escape(category.upper()[:24])}</text>
  </g>
  <text x="130" y="245" font-family="DejaVu Sans, Arial, sans-serif" font-weight="700" font-size="40" fill="#f8fafc">{title_tspans}</text>
  <rect x="130" y="455" width="150" height="4" rx="2" fill="url(#vision-grad)"/>
  <text x="130" y="500" font-family="DejaVu Sans, Arial, sans-serif" font-weight="500" font-size="16" fill="#94a3b8">{industry}</text>
  <text x="1070" y="500" font-family="DejaVu Sans, Arial, sans-serif" font-weight="800" font-size="15" fill="{accent}" text-anchor="end">{website} ✦</text>
</svg>"""
    return base64.b64encode(svg_code.encode("utf-8")).decode("utf-8")


def composite_creative(
    raw_img_bytes: bytes,
    pt_headline: str,
    brand_dna: dict,
    category: str = "VisionAI Insights",
    overlay_style: str = "photo_pure",
) -> Tuple[str, str]:
    """Optimizes a pure photo or composites an editorial/ad-banner SVG overlay onto it."""
    if overlay_style == "photo_pure":
        try:
            img = Image.open(io.BytesIO(raw_img_bytes))
            img.thumbnail((1200, 1200), Image.Resampling.LANCZOS)
            out = io.BytesIO()
            img.convert("RGB").save(out, format="JPEG", quality=85)
            return base64.b64encode(out.getvalue()).decode("utf-8"), "image/jpeg"
        except Exception:
            return base64.b64encode(raw_img_bytes).decode("utf-8"), "image/jpeg"

    try:
        import cairosvg

        bg = Image.open(io.BytesIO(raw_img_bytes)).convert("RGB").resize((1200, 630), Image.Resampling.LANCZOS)
        logo_b64 = load_official_logo_b64()
        company_upper = html.escape(brand_dna.get("company_name", "VisionAI").upper())
        website = html.escape(
            brand_dna.get("website_url", "visionai.com.br")
            .replace("https://", "")
            .replace("http://", "")
            .rstrip("/")
        )
        industry = html.escape(brand_dna.get("industry", "IA & Edge Computing")[:55])
        headline_clean = (pt_headline or "").strip().split("\n")[0].replace("#", "").replace("**", "").strip()
        if len(headline_clean) > 78:
            headline_clean = headline_clean[:75] + "..."

        accent = BRAND_PALETTE["accent"]
        tspans = wrap_svg_tspans(headline_clean, max_chars=38, x=60, dy=46, max_lines=3)
        logo_tag = (
            f'<image href="data:image/png;base64,{logo_b64}" x="60" y="38" width="42" height="42"/>'
            if logo_b64
            else ""
        )

        if overlay_style == "editorial_magazine":
            overlay_svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="630">
  <defs>
    <linearGradient id="fade" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="rgba(5,8,17,0.15)"/>
      <stop offset="55%" stop-color="rgba(5,8,17,0.35)"/>
      <stop offset="100%" stop-color="rgba(5,8,17,0.92)"/>
    </linearGradient>
  </defs>
  <rect width="1200" height="630" fill="url(#fade)"/>
  <rect x="60" y="42" width="210" height="32" rx="16" fill="rgba(5,8,17,0.75)" stroke="{accent}" stroke-width="1.2"/>
  <text x="165" y="63" font-family="DejaVu Sans, Arial, sans-serif" font-weight="700" font-size="12" fill="{accent}" text-anchor="middle">{html.escape(category.upper()[:24])}</text>
  <text x="60" y="470" font-family="DejaVu Sans, Arial, sans-serif" font-weight="800" font-size="36" fill="#ffffff">{tspans}</text>
  <text x="1140" y="595" font-family="DejaVu Sans, Arial, sans-serif" font-weight="700" font-size="14" fill="{accent}" text-anchor="end">{company_upper} · {website}</text>
</svg>"""
        else:
            overlay_svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="630">
  <defs>
    <linearGradient id="fade" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="rgba(5,8,17,0.85)"/>
      <stop offset="60%" stop-color="rgba(5,8,17,0.55)"/>
      <stop offset="100%" stop-color="rgba(5,8,17,0.92)"/>
    </linearGradient>
  </defs>
  <rect width="1200" height="630" fill="url(#fade)"/>
  {logo_tag}
  <text x="{114 if logo_b64 else 60}" y="68" font-family="DejaVu Sans, Arial, sans-serif" font-weight="900" font-size="24" fill="#ffffff">{company_upper}</text>
  <text x="60" y="390" font-family="DejaVu Sans, Arial, sans-serif" font-weight="800" font-size="38" fill="#ffffff">{tspans}</text>
  <rect x="60" y="545" width="130" height="4" rx="2" fill="{accent}"/>
  <text x="60" y="588" font-family="DejaVu Sans, Arial, sans-serif" font-weight="500" font-size="15" fill="#cbd5e1">{industry}</text>
  <text x="1140" y="588" font-family="DejaVu Sans, Arial, sans-serif" font-weight="800" font-size="15" fill="{accent}" text-anchor="end">{website} ✦</text>
</svg>"""

        overlay_png = cairosvg.svg2png(bytestring=overlay_svg.encode("utf-8"))
        overlay_img = Image.open(io.BytesIO(overlay_png)).convert("RGBA")
        composed = Image.alpha_composite(bg.convert("RGBA"), overlay_img).convert("RGB")
        out = io.BytesIO()
        composed.save(out, format="JPEG", quality=88)
        return base64.b64encode(out.getvalue()).decode("utf-8"), "image/jpeg"
    except Exception as e:
        print(f"Aviso ao compor criativo: {e} — usando foto original")
        return base64.b64encode(raw_img_bytes).decode("utf-8"), "image/jpeg"


def render_carousel_pdf(
    slides: List[dict],
    brand_dna: dict,
    overlay_style: str = "cyberpunk_neon",
    slide_images: Optional[Dict[int, Tuple[str, str]]] = None,
) -> Tuple[str, List[str]]:
    """Renders slide definitions into a merged LinkedIn PDF (base64) plus per-slide PNG previews (base64)."""
    import cairosvg
    from pypdf import PdfReader, PdfWriter

    bg1, bg2, accent = CAROUSEL_THEMES.get(overlay_style, CAROUSEL_THEMES["cyberpunk_neon"])
    brand_upper = html.escape(brand_dna.get("company_name", "VisionAI").upper())
    website = html.escape(
        brand_dna.get("website_url", "visionai.com.br")
        .replace("https://", "")
        .replace("http://", "")
        .rstrip("/")
    )
    logo_b64 = load_official_logo_b64()
    total = max(len(slides), 1)
    slide_images = slide_images or {}

    writer = PdfWriter()
    previews_b64: List[str] = []

    for idx, slide in enumerate(slides, start=1):
        title = str(slide.get("title", "")).strip()
        subtitle = str(slide.get("subtitle", "")).strip()
        bullets = slide.get("bullets") or []
        kpi = str(slide.get("kpi_highlight", "")).strip()

        img_tag = ""
        if idx in slide_images:
            img_b64, img_mime = slide_images[idx]
            if img_b64 and img_mime != "image/svg+xml":
                img_tag = (
                    f'<image href="data:{img_mime};base64,{img_b64}" '
                    f'x="0" y="0" width="1080" height="1080" preserveAspectRatio="xMidYMid slice" opacity="0.22"/>'
                )

        logo_tag = (
            f'<image href="data:image/png;base64,{logo_b64}" x="70" y="55" width="44" height="44"/>'
            if logo_b64
            else ""
        )

        title_tspans = wrap_svg_tspans(title, max_chars=28, x=70, dy=60, max_lines=3)
        sub_tspans = wrap_svg_tspans(subtitle, max_chars=48, x=70, dy=36, max_lines=3)

        bullet_blocks = []
        by = 535
        for b in bullets[:4]:
            b_tspans = wrap_svg_tspans(f"▸ {b}", max_chars=46, x=95, dy=32, max_lines=2)
            bullet_blocks.append(
                f'<rect x="70" y="{by - 28}" width="940" height="78" rx="14" '
                f'fill="rgba(255,255,255,0.05)" stroke="rgba(158,255,0,0.22)" stroke-width="1.2"/>'
                f'<text x="95" y="{by + 4}" font-family="DejaVu Sans, Arial, sans-serif" '
                f'font-size="22" fill="#e2e8f0">{b_tspans}</text>'
            )
            by += 96

        kpi_tag = ""
        if kpi:
            kpi_tag = (
                f'<rect x="70" y="920" width="940" height="58" rx="12" '
                f'fill="rgba(158,255,0,0.12)" stroke="{accent}" stroke-width="1.5"/>'
                f'<text x="540" y="957" font-family="DejaVu Sans, Arial, sans-serif" '
                f'font-weight="800" font-size="22" fill="{accent}" text-anchor="middle">'
                f'{html.escape(kpi[:70])}</text>'
            )

        svg_slide = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1080 1080" width="1080" height="1080">
  <defs>
    <linearGradient id="sbg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="{bg1}"/>
      <stop offset="100%" stop-color="{bg2}"/>
    </linearGradient>
  </defs>
  <rect width="1080" height="1080" fill="url(#sbg)"/>
  {img_tag}
  <rect width="1080" height="1080" fill="rgba(5,8,17,0.55)"/>
  {logo_tag}
  <text x="{126 if logo_b64 else 70}" y="86" font-family="DejaVu Sans, Arial, sans-serif" font-weight="900" font-size="24" fill="#ffffff">{brand_upper}</text>
  <rect x="910" y="58" width="100" height="38" rx="19" fill="rgba(158,255,0,0.15)" stroke="{accent}" stroke-width="1.5"/>
  <text x="960" y="83" font-family="DejaVu Sans, Arial, sans-serif" font-weight="800" font-size="16" fill="{accent}" text-anchor="middle">{idx}/{total}</text>
  <text x="70" y="210" font-family="DejaVu Sans, Arial, sans-serif" font-weight="800" font-size="48" fill="#ffffff">{title_tspans}</text>
  <text x="70" y="405" font-family="DejaVu Sans, Arial, sans-serif" font-size="26" fill="#cbd5e1">{sub_tspans}</text>
  {''.join(bullet_blocks)}
  {kpi_tag}
  <text x="70" y="1038" font-family="DejaVu Sans, Arial, sans-serif" font-size="16" fill="#94a3b8">{website}</text>
  <text x="1010" y="1038" font-family="DejaVu Sans, Arial, sans-serif" font-weight="700" font-size="16" fill="{accent}" text-anchor="end">{'Deslize →' if idx < total else 'Salve &amp; Compartilhe ✦'}</text>
</svg>"""

        svg_bytes = svg_slide.encode("utf-8")
        pdf_bytes = cairosvg.svg2pdf(bytestring=svg_bytes)
        reader = PdfReader(io.BytesIO(pdf_bytes))
        for page in reader.pages:
            writer.add_page(page)

        png_bytes = cairosvg.svg2png(bytestring=svg_bytes, output_width=540, output_height=540)
        previews_b64.append(base64.b64encode(png_bytes).decode("utf-8"))

    out_pdf = io.BytesIO()
    writer.write(out_pdf)
    return base64.b64encode(out_pdf.getvalue()).decode("utf-8"), previews_b64
