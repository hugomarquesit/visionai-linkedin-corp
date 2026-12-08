"""
Visual, SVG, and PDF Carousel rendering aligned with https://visionai.com.br.
Design system:
- Light-First Swiss-Industrial (`swiss_light`): #FFFFFF / #F4F6F9, ink #0F172A, forest green #15803D.
- Dark Technical Console (`edge_console`): #0D1117 / #161B22, white ink, surgical electric lime #9EFF00.
"""

import base64
import html
import io
import os
from typing import Dict, List, Optional, Tuple

from PIL import Image

BRAND_PALETTE = {
    "light_bg": "#FFFFFF",
    "light_surface": "#F4F6F9",
    "light_ink": "#0F172A",
    "light_muted": "#475569",
    "light_border": "#E2E8F0",
    "forest_green": "#15803D",
    "dark_bg": "#0D1117",
    "dark_surface": "#161B22",
    "dark_border": "#30363D",
    "dark_ink": "#FFFFFF",
    "dark_muted": "#94A3B8",
    "vision_lime": "#9EFF00",
}

CAROUSEL_THEMES: Dict[str, Dict[str, str]] = {
    "swiss_light": {
        "bg": "#FFFFFF",
        "surface": "#F4F6F9",
        "border": "#E2E8F0",
        "ink": "#0F172A",
        "muted": "#475569",
        "accent": "#15803D",
        "accent_soft": "#DCFCE7",
        "pill_bg": "#0F172A",
        "pill_ink": "#FFFFFF",
        "is_dark": "0",
    },
    "edge_console": {
        "bg": "#0D1117",
        "surface": "#161B22",
        "border": "#30363D",
        "ink": "#FFFFFF",
        "muted": "#94A3B8",
        "accent": "#9EFF00",
        "accent_soft": "rgba(158,255,0,0.12)",
        "pill_bg": "#9EFF00",
        "pill_ink": "#090A0D",
        "is_dark": "1",
    },
}

# Backward-compat aliases for legacy callers
CAROUSEL_THEMES["photo_pure"] = CAROUSEL_THEMES["swiss_light"]
CAROUSEL_THEMES["editorial_card"] = CAROUSEL_THEMES["swiss_light"]
CAROUSEL_THEMES["editorial_magazine"] = CAROUSEL_THEMES["swiss_light"]
CAROUSEL_THEMES["edge_cctv_badge"] = CAROUSEL_THEMES["edge_console"]
CAROUSEL_THEMES["cyberpunk_neon"] = CAROUSEL_THEMES["edge_console"]
CAROUSEL_THEMES["ad_banner"] = CAROUSEL_THEMES["swiss_light"]


def load_official_logo_b64() -> str:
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


def generate_svg_banner(
    title: str,
    brand_dna: dict,
    category: str = "Engenharia de IA",
    voice_mode: str = "corporate",
) -> str:
    """Clean Swiss-Industrial 1200x630 fallback card, strictly isolated between VisionAI and Hugo Marques."""
    is_founder = voice_mode == "founder"

    first_line = (
        title or ("Arquitetura Enterprise & IA." if is_founder else "Visão computacional na operação real.")
    ).strip().split("\n")[0]
    clean_title = first_line.replace("#", "").replace("**", "").strip()
    if len(clean_title) > 85:
        clean_title = clean_title[:82] + "..."

    if is_founder:
        logo_tag = (
            '<rect x="0" y="0" width="40" height="40" rx="8" fill="#0F172A"/>'
            '<text x="20" y="27" font-family="DejaVu Sans, Arial, sans-serif" font-weight="700" '
            'font-size="16" fill="#FFFFFF" text-anchor="middle">HM</text>'
        )
        header_name = "Hugo Marques"
        badge_text = html.escape((category or "Arquitetura & IA")[:32])
        footer_left = "Arquitetura Enterprise · IA Aplicada · Liderança Técnica"
        footer_right = "linkedin.com/in/hugomarques"
    else:
        logo_b64 = load_official_logo_b64()
        logo_tag = (
            f'<image href="data:image/png;base64,{logo_b64}" x="0" y="0" width="40" height="40"/>'
            if logo_b64
            else '<rect x="0" y="0" width="40" height="40" rx="8" fill="#0F172A"/>'
        )
        header_name = html.escape(brand_dna.get("company_name", "VisionAI"))
        badge_text = html.escape((category or "Engenharia de IA")[:32])
        footer_left = "Engenharia de IA desenvolvida no Brasil · Edge local &lt;50ms · 24/7"
        footer_right = html.escape(
            brand_dna.get("website_url", "visionai.com.br")
            .replace("https://", "")
            .replace("http://", "")
            .rstrip("/")
        )

    title_tspans = wrap_svg_tspans(clean_title, max_chars=32, x=90, dy=58, max_lines=3)

    svg_code = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 630" width="1200" height="630">
  <rect width="1200" height="630" fill="{BRAND_PALETTE['light_bg']}"/>
  <rect x="44" y="44" width="1112" height="542" rx="16" fill="{BRAND_PALETTE['light_surface']}" stroke="{BRAND_PALETTE['light_border']}" stroke-width="1.5"/>
  <g transform="translate(90, 92)">
    {logo_tag}
    <text x="54" y="29" font-family="DejaVu Sans, Arial, sans-serif" font-weight="700" font-size="24" fill="{BRAND_PALETTE['light_ink']}">{header_name}</text>
  </g>
  <text x="1110" y="121" font-family="DejaVu Sans, Arial, sans-serif" font-weight="700" font-size="14" fill="{BRAND_PALETTE['forest_green']}" text-anchor="end">{badge_text}</text>
  <line x1="90" y1="158" x2="1110" y2="158" stroke="{BRAND_PALETTE['light_border']}" stroke-width="1"/>
  <text x="90" y="248" font-family="DejaVu Sans, Arial, sans-serif" font-weight="700" font-size="46" fill="{BRAND_PALETTE['light_ink']}">{title_tspans}</text>
  <rect x="90" y="468" width="72" height="4" rx="2" fill="{BRAND_PALETTE['forest_green']}"/>
  <text x="90" y="520" font-family="DejaVu Sans, Arial, sans-serif" font-weight="500" font-size="16" fill="{BRAND_PALETTE['light_muted']}">{footer_left}</text>
  <text x="1110" y="520" font-family="DejaVu Sans, Arial, sans-serif" font-weight="700" font-size="16" fill="{BRAND_PALETTE['light_ink']}" text-anchor="end">{footer_right}</text>
</svg>"""
    return base64.b64encode(svg_code.encode("utf-8")).decode("utf-8")


ASPECT_DIMENSIONS = {
    "4:5": (1080, 1350),
    "1:1": (1080, 1080),
    "16:9": (1200, 675),
}


def _fit_aspect_ratio(img: Image.Image, aspect_ratio: str = "4:5") -> Image.Image:
    """Center-crops and resizes an image cleanly to the target LinkedIn aspect ratio without distortion."""
    target_w, target_h = ASPECT_DIMENSIONS.get(aspect_ratio or "4:5", (1080, 1350))
    src_w, src_h = img.size
    if src_w <= 0 or src_h <= 0:
        return img.resize((target_w, target_h), Image.Resampling.LANCZOS)
    src_ratio = src_w / src_h
    tgt_ratio = target_w / target_h
    if src_ratio > tgt_ratio:
        new_w = int(src_h * tgt_ratio)
        left = max(0, (src_w - new_w) // 2)
        img = img.crop((left, 0, left + new_w, src_h))
    else:
        new_h = int(src_w / tgt_ratio)
        top = max(0, (src_h - new_h) // 2)
        img = img.crop((0, top, src_w, top + new_h))
    return img.resize((target_w, target_h), Image.Resampling.LANCZOS)


def composite_creative(
    raw_img_bytes: bytes,
    pt_headline: str,
    brand_dna: dict,
    category: str = "Edge local / RTSP",
    overlay_style: str = "photo_pure",
    aspect_ratio: str = "4:5",
    brand_footer: Optional[str] = None,
) -> Tuple[str, str]:
    """
    Applies VisionAI framing discipline + LinkedIn optimal aspect ratio (4:5, 1:1, 16:9):
    - photo_pure (default): clean edge-to-edge documentary photography (zero text overlays).
    - edge_cctv_badge: clean raw photo + single sober dark top-left status pill (#0D1117 + #9EFF00 dot).
    - editorial_card: crisp Swiss-industrial bottom footer bar, adapting signature for VisionAI vs Hugo Marques.
    """
    if overlay_style == "photo_pure":
        try:
            img = Image.open(io.BytesIO(raw_img_bytes)).convert("RGB")
            img = _fit_aspect_ratio(img, aspect_ratio=aspect_ratio)
            out = io.BytesIO()
            img.save(out, format="JPEG", quality=90)
            return base64.b64encode(out.getvalue()).decode("utf-8"), "image/jpeg"
        except Exception:
            return base64.b64encode(raw_img_bytes).decode("utf-8"), "image/jpeg"

    try:
        import cairosvg

        bg = _fit_aspect_ratio(Image.open(io.BytesIO(raw_img_bytes)).convert("RGB"), aspect_ratio=aspect_ratio)
        w, h = bg.size
        website = html.escape(
            brand_dna.get("website_url", "visionai.com.br")
            .replace("https://", "")
            .replace("http://", "")
            .rstrip("/")
        )
        company = html.escape(brand_dna.get("company_name", "VisionAI"))
        footer_left = html.escape(brand_footer or f"{company} · Engenharia de IA Aplicada")
        badge_label = html.escape((category or "Edge local · RTSP")[:28])

        if overlay_style == "edge_cctv_badge":
            overlay_svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}">
  <rect x="32" y="28" width="290" height="38" rx="8" fill="rgba(13,17,23,0.88)" stroke="rgba(48,54,61,0.9)" stroke-width="1"/>
  <circle cx="54" cy="47" r="5" fill="{BRAND_PALETTE['vision_lime']}"/>
  <text x="70" y="52" font-family="DejaVu Sans, Arial, sans-serif" font-weight="600" font-size="14" fill="#FFFFFF">{badge_label}</text>
  <rect x="{w - 170}" y="{h - 56}" width="138" height="30" rx="6" fill="rgba(13,17,23,0.82)"/>
  <text x="{w - 101}" y="{h - 36}" font-family="DejaVu Sans, Arial, sans-serif" font-weight="700" font-size="13" fill="#FFFFFF" text-anchor="middle">{company}</text>
</svg>"""
        else:
            bar_h = 165 if h >= 1000 else 150
            bar_y = h - bar_h
            headline_clean = (pt_headline or "").strip().split("\n")[0].replace("#", "").replace("**", "").strip()
            if len(headline_clean) > 76:
                headline_clean = headline_clean[:73] + "..."
            max_c = 40 if w <= 1080 else 46
            tspans = wrap_svg_tspans(headline_clean, max_chars=max_c, x=72, dy=34, max_lines=2)
            overlay_svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}">
  <rect x="0" y="{bar_y}" width="{w}" height="{bar_h}" fill="rgba(255,255,255,0.96)"/>
  <line x1="0" y1="{bar_y}" x2="{w}" y2="{bar_y}" stroke="{BRAND_PALETTE['light_border']}" stroke-width="1.5"/>
  <rect x="44" y="{bar_y + 22}" width="6" height="{bar_h - 44}" rx="3" fill="{BRAND_PALETTE['forest_green']}"/>
  <text x="72" y="{bar_y + 56}" font-family="DejaVu Sans, Arial, sans-serif" font-weight="700" font-size="25" fill="{BRAND_PALETTE['light_ink']}">{tspans}</text>
  <text x="72" y="{h - 24}" font-family="DejaVu Sans, Arial, sans-serif" font-weight="600" font-size="14" fill="{BRAND_PALETTE['light_muted']}">{footer_left}</text>
  <text x="{w - 44}" y="{h - 24}" font-family="DejaVu Sans, Arial, sans-serif" font-weight="700" font-size="14" fill="{BRAND_PALETTE['forest_green']}" text-anchor="end">{website}</text>
</svg>"""

        overlay_png = cairosvg.svg2png(bytestring=overlay_svg.encode("utf-8"))
        overlay_img = Image.open(io.BytesIO(overlay_png)).convert("RGBA")
        composed = Image.alpha_composite(bg.convert("RGBA"), overlay_img).convert("RGB")
        out = io.BytesIO()
        composed.save(out, format="JPEG", quality=90)
        return base64.b64encode(out.getvalue()).decode("utf-8"), "image/jpeg"
    except Exception as e:
        print(f"Aviso ao compor criativo: {e} — usando foto original")
        return base64.b64encode(raw_img_bytes).decode("utf-8"), "image/jpeg"


def render_carousel_pdf(
    slides: List[dict],
    brand_dna: dict,
    overlay_style: str = "swiss_light",
    slide_images: Optional[Dict[int, Tuple[str, str]]] = None,
) -> Tuple[str, List[str]]:
    """
    Renders a LinkedIn PDF carousel using VisionAI's real design system:
    - Distinct slide layouts: Cover (Slide 1), Structured Steps (Middle), Sobriety CTA (Final).
    - Themes: `swiss_light` (default — white/#F4F6F9 + #15803D) or `edge_console` (#0D1117 + #9EFF00).
    """
    import cairosvg
    from pypdf import PdfReader, PdfWriter

    t = CAROUSEL_THEMES.get(overlay_style, CAROUSEL_THEMES["swiss_light"])
    brand_name = html.escape(brand_dna.get("company_name", "VisionAI"))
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
        eyebrow = str(slide.get("eyebrow") or ("Engenharia de IA Aplicada" if idx == 1 else f"Etapa {idx - 1:02d}")).strip()
        bullets = slide.get("bullets") or []
        kpi = str(slide.get("kpi_highlight", "")).strip()

        logo_tag = (
            f'<image href="data:image/png;base64,{logo_b64}" x="72" y="56" width="38" height="38"/>'
            if logo_b64
            else ""
        )
        header_svg = f"""
  {logo_tag}
  <text x="{122 if logo_b64 else 72}" y="83" font-family="DejaVu Sans, Arial, sans-serif" font-weight="700" font-size="22" fill="{t['ink']}">{brand_name}</text>
  <rect x="920" y="58" width="88" height="34" rx="6" fill="{t['surface']}" stroke="{t['border']}" stroke-width="1"/>
  <text x="964" y="81" font-family="DejaVu Sans, Arial, sans-serif" font-weight="700" font-size="14" fill="{t['muted']}" text-anchor="middle">{idx:02d} / {total:02d}</text>
  <line x1="72" y1="116" x2="1008" y2="116" stroke="{t['border']}" stroke-width="1"/>
"""
        footer_svg = f"""
  <line x1="72" y1="988" x2="1008" y2="988" stroke="{t['border']}" stroke-width="1"/>
  <text x="72" y="1032" font-family="DejaVu Sans, Arial, sans-serif" font-weight="600" font-size="16" fill="{t['muted']}">{website}</text>
  <text x="1008" y="1032" font-family="DejaVu Sans, Arial, sans-serif" font-weight="700" font-size="16" fill="{t['accent']}" text-anchor="end">{'Deslize →' if idx < total else 'Falar com engenharia →'}</text>
"""

        if idx == 1:
            # Cover slide: crisp eyebrow + tight display headline + clean framed documentary photo
            title_tspans = wrap_svg_tspans(title, max_chars=24, x=72, dy=64, max_lines=3)
            sub_tspans = wrap_svg_tspans(subtitle, max_chars=48, x=72, dy=34, max_lines=2)
            photo_block = ""
            if 1 in slide_images and slide_images[1][0] and slide_images[1][1] != "image/svg+xml":
                img_b64, img_mime = slide_images[1]
                photo_block = (
                    f'<clipPath id="coverClip"><rect x="72" y="510" width="936" height="440" rx="14"/></clipPath>'
                    f'<image href="data:{img_mime};base64,{img_b64}" x="72" y="510" width="936" height="440" '
                    f'preserveAspectRatio="xMidYMid slice" clip-path="url(#coverClip)"/>'
                    f'<rect x="72" y="510" width="936" height="440" rx="14" fill="none" stroke="{t["border"]}" stroke-width="1.5"/>'
                )
            else:
                photo_block = (
                    f'<rect x="72" y="540" width="936" height="360" rx="14" fill="{t["surface"]}" stroke="{t["border"]}" stroke-width="1.5"/>'
                    f'<text x="112" y="640" font-family="DejaVu Sans, Arial, sans-serif" font-weight="700" font-size="24" fill="{t["accent"]}">99,8% precisão · &lt;50ms Edge · 24/7</text>'
                    f'<text x="112" y="700" font-family="DejaVu Sans, Arial, sans-serif" font-size="22" fill="{t["muted"]}">Software rodando na sua infraestrutura, sem troca de hardware.</text>'
                )
            body_svg = f"""
  <text x="72" y="172" font-family="DejaVu Sans, Arial, sans-serif" font-weight="700" font-size="16" fill="{t['accent']}">{html.escape(eyebrow.upper()[:42])}</text>
  <text x="72" y="242" font-family="DejaVu Sans, Arial, sans-serif" font-weight="700" font-size="54" fill="{t['ink']}">{title_tspans}</text>
  <text x="72" y="438" font-family="DejaVu Sans, Arial, sans-serif" font-size="24" fill="{t['muted']}">{sub_tspans}</text>
  {photo_block}
"""
        elif idx == total:
            # Final slide: VisionAI real 6-week deployment cadence + sober engineering CTA
            title_tspans = wrap_svg_tspans(title or "Do diagnóstico à produção em 6 semanas.", max_chars=26, x=72, dy=58, max_lines=3)
            sub_tspans = wrap_svg_tspans(subtitle or "Entregamos software rodando na sua infraestrutura, integrado às câmeras e sistemas que você já opera.", max_chars=46, x=72, dy=34, max_lines=3)
            body_svg = f"""
  <text x="72" y="176" font-family="DejaVu Sans, Arial, sans-serif" font-weight="700" font-size="16" fill="{t['accent']}">CADÊNCIA DE ENTREGA REAL</text>
  <text x="72" y="244" font-family="DejaVu Sans, Arial, sans-serif" font-weight="700" font-size="48" fill="{t['ink']}">{title_tspans}</text>
  <text x="72" y="415" font-family="DejaVu Sans, Arial, sans-serif" font-size="23" fill="{t['muted']}">{sub_tspans}</text>
  <rect x="72" y="545" width="292" height="175" rx="12" fill="{t['surface']}" stroke="{t['border']}" stroke-width="1.2"/>
  <text x="96" y="592" font-family="DejaVu Sans, Arial, sans-serif" font-weight="700" font-size="16" fill="{t['accent']}">SEMANA 1</text>
  <text x="96" y="636" font-family="DejaVu Sans, Arial, sans-serif" font-weight="700" font-size="22" fill="{t['ink']}">Diagnóstico</text>
  <text x="96" y="672" font-family="DejaVu Sans, Arial, sans-serif" font-size="17" fill="{t['muted']}">Nos seus dados reais</text>
  <rect x="394" y="545" width="292" height="175" rx="12" fill="{t['surface']}" stroke="{t['border']}" stroke-width="1.2"/>
  <text x="418" y="592" font-family="DejaVu Sans, Arial, sans-serif" font-weight="700" font-size="16" fill="{t['accent']}">SEMANA 3</text>
  <text x="418" y="636" font-family="DejaVu Sans, Arial, sans-serif" font-weight="700" font-size="22" fill="{t['ink']}">Piloto Assistido</text>
  <text x="418" y="672" font-family="DejaVu Sans, Arial, sans-serif" font-size="17" fill="{t['muted']}">Validado em operação</text>
  <rect x="716" y="545" width="292" height="175" rx="12" fill="{t['surface']}" stroke="{t['border']}" stroke-width="1.2"/>
  <text x="740" y="592" font-family="DejaVu Sans, Arial, sans-serif" font-weight="700" font-size="16" fill="{t['accent']}">SEMANA 6</text>
  <text x="740" y="636" font-family="DejaVu Sans, Arial, sans-serif" font-weight="700" font-size="22" fill="{t['ink']}">Produção 24/7</text>
  <text x="740" y="672" font-family="DejaVu Sans, Arial, sans-serif" font-size="17" fill="{t['muted']}">Integrado ao ERP/Alertas</text>
  <rect x="72" y="775" width="460" height="68" rx="8" fill="{t['pill_bg']}"/>
  <text x="302" y="817" font-family="DejaVu Sans, Arial, sans-serif" font-weight="700" font-size="21" fill="{t['pill_ink']}" text-anchor="middle">Solicitar diagnóstico · {website}</text>
  <text x="72" y="892" font-family="DejaVu Sans, Arial, sans-serif" font-size="18" fill="{t['muted']}">Retorno técnico da engenharia em até 24h úteis.</text>
"""
        else:
            # Middle slides: numbered operational blocks (max 3 concise points) + optional KPI callout
            title_tspans = wrap_svg_tspans(title, max_chars=28, x=72, dy=54, max_lines=2)
            sub_tspans = wrap_svg_tspans(subtitle, max_chars=50, x=72, dy=34, max_lines=2)
            blocks = []
            by = 415
            for b_idx, b in enumerate(bullets[:3], start=1):
                b_tspans = wrap_svg_tspans(str(b), max_chars=44, x=156, dy=32, max_lines=3)
                blocks.append(
                    f'<rect x="72" y="{by}" width="936" height="126" rx="12" fill="{t["surface"]}" stroke="{t["border"]}" stroke-width="1.2"/>'
                    f'<text x="104" y="{by + 54}" font-family="DejaVu Sans, Arial, sans-serif" font-weight="700" font-size="26" fill="{t["accent"]}">{b_idx:02d}</text>'
                    f'<text x="156" y="{by + 48}" font-family="DejaVu Sans, Arial, sans-serif" font-size="22" fill="{t["ink"]}">{b_tspans}</text>'
                )
                by += 146

            kpi_svg = ""
            if kpi:
                kpi_svg = (
                    f'<rect x="72" y="876" width="936" height="72" rx="10" fill="{t["accent_soft"]}" stroke="{t["accent"]}" stroke-width="1.2"/>'
                    f'<text x="104" y="920" font-family="DejaVu Sans, Arial, sans-serif" font-weight="700" font-size="21" fill="{t["accent"]}">{html.escape(kpi[:76])}</text>'
                )

            body_svg = f"""
  <text x="72" y="172" font-family="DejaVu Sans, Arial, sans-serif" font-weight="700" font-size="16" fill="{t['accent']}">{html.escape(eyebrow.upper()[:42])}</text>
  <text x="72" y="236" font-family="DejaVu Sans, Arial, sans-serif" font-weight="700" font-size="44" fill="{t['ink']}">{title_tspans}</text>
  <text x="72" y="346" font-family="DejaVu Sans, Arial, sans-serif" font-size="22" fill="{t['muted']}">{sub_tspans}</text>
  {''.join(blocks)}
  {kpi_svg}
"""

        svg_slide = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1080 1080" width="1080" height="1080">
  <rect width="1080" height="1080" fill="{t['bg']}"/>
  {header_svg}
  {body_svg}
  {footer_svg}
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


def render_editorial_motion_video(
    image_b64: str, image_mime: str = "image/jpeg", duration_s: int = 8
) -> Tuple[str, str]:
    """
    Transforma uma fotografia FLUX em um vídeo editorial H.264 MP4 (1280x720, 25fps,
    efeito Ken Burns suave) compatível com LinkedIn /rest/videos e Telegram sendVideo.
    Fallback automático para a imagem original caso ffmpeg não esteja disponível.
    """
    import shutil
    import subprocess
    import tempfile

    if not image_b64 or not shutil.which("ffmpeg"):
        return image_b64, image_mime

    try:
        raw_bytes = base64.b64decode(image_b64)
        ext = ".jpg"
        if "svg" in (image_mime or "").lower() or raw_bytes.lstrip().startswith(b"<svg"):
            import cairosvg
            raw_bytes = cairosvg.svg2png(bytestring=raw_bytes, output_width=1280, output_height=720)
            ext = ".png"
        elif "png" in (image_mime or "").lower():
            ext = ".png"

        frames = max(75, int(duration_s) * 25)
        with tempfile.TemporaryDirectory() as tmpdir:
            in_path = f"{tmpdir}/frame{ext}"
            out_path = f"{tmpdir}/editorial.mp4"
            with open(in_path, "wb") as f:
                f.write(raw_bytes)

            vf = (
                "scale=1600:900:force_original_aspect_ratio=increase,"
                "crop=1600:900,"
                f"zoompan=z='min(zoom+0.0007,1.12)':d={frames}:"
                "x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1280x720:fps=25"
            )
            cmd = [
                "ffmpeg", "-y",
                "-loop", "1",
                "-i", in_path,
                "-vf", vf,
                "-t", str(duration_s),
                "-c:v", "libx264",
                "-pix_fmt", "yuv420p",
                "-movflags", "+faststart",
                "-preset", "veryfast",
                "-crf", "23",
                out_path,
            ]
            proc = subprocess.run(cmd, capture_output=True, timeout=40)
            if proc.returncode == 0:
                with open(out_path, "rb") as vf_out:
                    mp4_bytes = vf_out.read()
                if mp4_bytes:
                    return base64.b64encode(mp4_bytes).decode("utf-8"), "video/mp4"
    except Exception as e:
        print(f"Aviso ao renderizar vídeo editorial MP4 (usando imagem): {e}")

    return image_b64, image_mime
