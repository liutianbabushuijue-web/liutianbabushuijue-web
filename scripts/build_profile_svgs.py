#!/usr/bin/env python3
"""
Automated Hacker Portfolio SVG Generator for Zile Liu (liutianbabushuijue-web).
Generates dark & light dual-theme animated SVGs:
  1. assets/neofetch-{dark,light}.svg      — Anime avatar ASCII art + live Neofetch terminal
  2. assets/architecture-{dark,light}.svg  — Deterministic Enterprise AI architecture pipeline
  3. assets/ocean-tide-{dark,light}.svg    — Animated multi-layer ocean wave over 53-week GitHub contribution grid

Runs both locally (with --stats-json) and daily inside GitHub Actions using GITHUB_TOKEN.
"""

from __future__ import annotations

import argparse
import html
import json
import math
import os
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from PIL import Image, ImageEnhance, ImageOps

USERNAME = "liutianbabushuijue-web"

GRAPHQL_QUERY = """
query($login: String!) {
  user(login: $login) {
    createdAt
    repositories(first: 100, ownerAffiliations: [OWNER, ORGANIZATION_MEMBER]) {
      totalCount
      nodes {
        name
        isPrivate
        stargazerCount
        primaryLanguage { name color }
      }
    }
    contributionsCollection {
      totalCommitContributions
      totalPullRequestContributions
      totalRepositoryContributions
      restrictedContributionsCount
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            date
            contributionCount
            contributionLevel
          }
        }
      }
    }
  }
}
"""

THEMES = {
    "dark": {
        "bg0": "#050912",
        "bg1": "#0A1324",
        "bg2": "#071726",
        "bar": "#0B1426",
        "border": "#1E3A5F",
        "divider": "#1B2A44",
        "grid_line": "#17253D",
        "text_main": "#F1F5F9",
        "text_sub": "#CBD5E1",
        "text_muted": "#64748B",
        "accent": "#00F0FF",
        "accent2": "#38BDF8",
        "accent3": "#10B981",
        "accent4": "#818CF8",
        "card_bg0": "#0E1A30",
        "card_bg1": "#091121",
        "pill_bg": "#062A2A",
        "pill_text": "#6EE7B7",
        "cell_0": "#0D1729",
        "cell_1": "#0E4A6B",
        "cell_2": "#0284C7",
        "cell_3": "#06B6D4",
        "cell_4": "#00F0FF",
        "wave_back": "#0284C7",
        "wave_mid": "#06B6D4",
        "wave_front": "#00F0FF",
        "wave_crest": "#E0F2FE",
        "ascii_bg": "#060C18",
        "ascii_border": "#162A47",
        "ascii_mode": "dark",
    },
    "light": {
        "bg0": "#F8FAFC",
        "bg1": "#F1F5F9",
        "bg2": "#EBF5FB",
        "bar": "#E2E8F0",
        "border": "#CBD5E1",
        "divider": "#CBD5E1",
        "grid_line": "#E2E8F0",
        "text_main": "#0F172A",
        "text_sub": "#334155",
        "text_muted": "#64748B",
        "accent": "#0284C7",
        "accent2": "#0369A1",
        "accent3": "#059669",
        "accent4": "#4F46E5",
        "card_bg0": "#FFFFFF",
        "card_bg1": "#F8FAFC",
        "pill_bg": "#ECFDF5",
        "pill_text": "#047857",
        "cell_0": "#E2E8F0",
        "cell_1": "#BAE6FD",
        "cell_2": "#38BDF8",
        "cell_3": "#0284C7",
        "cell_4": "#0369A1",
        "wave_back": "#7DD3FC",
        "wave_mid": "#0EA5E9",
        "wave_front": "#0284C7",
        "wave_crest": "#0369A1",
        "ascii_bg": "#0B1220",
        "ascii_border": "#CBD5E1",
        "ascii_mode": "dark",  # Keep avatar code-screen as crisp dark CRT inset even in light mode for max legibility!
    },
}


def fetch_github_stats(token: str, login: str = USERNAME) -> dict[str, Any]:
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": GRAPHQL_QUERY, "variables": {"login": login}}).encode("utf-8"),
        headers={
            "Authorization": f"bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "zile-ocean-telemetry-bot",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    if "errors" in data:
        raise RuntimeError(f"GitHub GraphQL errors: {data['errors']}")
    return data["data"]["user"]


def load_stats(stats_path: Path | None) -> dict[str, Any]:
    if stats_path and stats_path.exists():
        raw = stats_path.read_bytes()
        if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
            text = raw.decode("utf-16")
        else:
            text = raw.decode("utf-8-sig")
        data = json.loads(text)
        return data["data"]["user"] if "data" in data else data
    token = os.environ.get("GH_STATS_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if not token:
        raise RuntimeError("No --stats-json provided and no GITHUB_TOKEN/GH_STATS_TOKEN set.")
    return fetch_github_stats(token)


def build_ascii_avatar_svg_lines(avatar_path: Path, cols: int = 54, rows: int = 30) -> list[str]:
    """
    Convert the user's anime avatar into crisp, high-legibility dense RGB ASCII art.
    Crops bottom 14% subtitle strip so the face/cap framing fills the CRT frame cleanly.
    """
    im = Image.open(avatar_path).convert("RGB")
    w, h = im.size
    crop_box = (int(w * 0.03), int(h * 0.02), int(w * 0.97), int(h * 0.85))
    im = im.crop(crop_box)
    im = ImageEnhance.Brightness(im).enhance(1.14)
    im = ImageEnhance.Contrast(im).enhance(1.28)
    im = ImageEnhance.Color(im).enhance(1.30)
    im = ImageEnhance.Sharpness(im).enhance(1.50)

    resized_rgb = im.resize((cols, rows), Image.Resampling.LANCZOS)
    resized_l = ImageOps.grayscale(resized_rgb)

    # Dense terminal glyph ramp — avoids sparse blanks so facial features stay super recognizable
    ramp = ".:-=+*#%@$&WMB"
    svg_rows: list[str] = []

    for y in range(rows):
        spans: list[str] = []
        run_chars: list[str] = []
        run_color: str | None = None

        for x in range(cols):
            r, g, b = resized_rgb.getpixel((x, y))
            lum = resized_l.getpixel((x, y))
            adj_lum = min(255, int((lum / 255.0) ** 0.78 * 255))
            idx = int(adj_lum / 256 * len(ramp))
            ch = ramp[min(len(ramp) - 1, max(0, idx))]

            # Lift shadow floor so dark cap & hair texture pop cleanly against #060C18
            r2 = max(58, min(255, int(r * 1.05 + 18)))
            g2 = max(64, min(255, int(g * 1.05 + 18)))
            b2 = max(78, min(255, int(b * 1.08 + 24)))
            rq, gq, bq = min(255, (r2 // 16) * 16 + 8), min(255, (g2 // 16) * 16 + 8), min(255, (b2 // 16) * 16 + 8)
            color = f"#{rq:02x}{gq:02x}{bq:02x}"

            if color == run_color:
                run_chars.append(ch)
            else:
                if run_chars and run_color is not None:
                    spans.append(f'<tspan fill="{run_color}">{html.escape("".join(run_chars))}</tspan>')
                run_chars = [ch]
                run_color = color

        if run_chars and run_color is not None:
            spans.append(f'<tspan fill="{run_color}">{html.escape("".join(run_chars))}</tspan>')

        svg_rows.append("".join(spans))

    return svg_rows


def render_neofetch_svg(theme_name: str, stats: dict[str, Any], ascii_rows: list[str]) -> str:
    t = THEMES[theme_name]
    repos = stats["repositories"]["totalCount"]
    stars = sum(n.get("stargazerCount", 0) for n in stats["repositories"]["nodes"])
    cal = stats["contributionsCollection"]["contributionCalendar"]
    total_contribs = cal["totalContributions"]
    synced = datetime.now(timezone.utc).strftime("%Y-%m-%d UTC")

    # Compute top languages
    lang_counts: dict[str, int] = {}
    for node in stats["repositories"]["nodes"]:
        pl = node.get("primaryLanguage")
        if pl and pl.get("name"):
            lang_counts[pl["name"]] = lang_counts.get(pl["name"], 0) + 1
    top_langs = [k for k, _ in sorted(lang_counts.items(), key=lambda kv: (-kv[1], kv[0]))[:4]]
    lang_str = " · ".join(top_langs) if top_langs else "TypeScript · Python · JavaScript"

    # Build ASCII portrait lines inside a dark CRT monitor frame (x=24..352, y=54..312) — immediately visible!
    ascii_svg_elements = []
    start_y = 69
    line_h = 8.15
    for idx, row_markup in enumerate(ascii_rows):
        y_pos = start_y + idx * line_h
        ascii_svg_elements.append(
            f'<text x="38" y="{y_pos:.1f}" class="ascii" xml:space="preserve">{row_markup}</text>'
        )
    ascii_block = "\n      ".join(ascii_svg_elements)

    # Right-side Neofetch specs (clean, spacious, executive hacker minimalism — immediately visible!)
    specs = [
        ("Role", "Founder @ Sea Different Action · AI × Ocean"),
        ("Education", "B.Sc. Marine Science @ OUC ('27)"),
        ("Research", "Enterprise AI · VLM · Deterministic Guardrails"),
        ("Recognition", "UN Ocean Decade Ambassador '26 · COP31 GYCAN"),
        ("Core Stack", f"{lang_str} · FastAPI · Web3D"),
        ("Field Scale", "1.55M+ NOAA Grid · 20 Team · 270+ Surveys"),
        ("Telemetry", f"{repos} Repos · {total_contribs} Contribs · {stars} Stars"),
    ]

    spec_lines = []
    sy = 128
    for i, (k, v) in enumerate(specs):
        y_cur = sy + i * 22
        spec_lines.append(
            f'<g>'
            f'<text x="378" y="{y_cur}" class="mono key" font-size="11.5">{html.escape(k)}</text>'
            f'<text x="470" y="{y_cur}" class="mono muted" font-size="11.5">:</text>'
            f'<text x="484" y="{y_cur}" class="sans val" font-size="12">{html.escape(v)}</text>'
            f"</g>"
        )
    specs_markup = "\n    ".join(spec_lines)

    # Classic Neofetch 8-color ocean palette swatches
    swatches_colors = ["#0EA5E9", "#00F0FF", "#10B981", "#38BDF8", "#6366F1", "#8B5CF6", "#F59E0B", "#E2E8F0"]
    swatches = []
    for i, col in enumerate(swatches_colors):
        swatches.append(f'<rect x="{378 + i * 26}" y="286" width="20" height="10" rx="2.5" fill="{col}" opacity="0.9"/>')
    swatches_markup = "\n      ".join(swatches)

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 338" width="900" height="338" role="img" aria-label="Zile Liu Neofetch Terminal Profile ({theme_name})">
  <defs>
    <linearGradient id="bg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="{t['bg0']}"/>
      <stop offset="60%" stop-color="{t['bg1']}"/>
      <stop offset="100%" stop-color="{t['bg2']}"/>
    </linearGradient>
    <linearGradient id="titleGrad" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{t['text_main']}"/>
      <stop offset="60%" stop-color="{t['accent2']}"/>
      <stop offset="100%" stop-color="{t['accent']}"/>
    </linearGradient>
    <linearGradient id="scanGrad" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{t['accent']}" stop-opacity="0"/>
      <stop offset="50%" stop-color="{t['accent']}" stop-opacity="0.55"/>
      <stop offset="100%" stop-color="{t['accent']}" stop-opacity="0"/>
    </linearGradient>
    <pattern id="dotGrid" width="24" height="24" patternUnits="userSpaceOnUse">
      <circle cx="1.5" cy="1.5" r="0.8" fill="{t['grid_line']}" opacity="0.7"/>
    </pattern>
    <clipPath id="frameClip">
      <rect x="2" y="2" width="896" height="334" rx="14"/>
    </clipPath>
    <clipPath id="crtClip">
      <rect x="24" y="54" width="328" height="258" rx="10"/>
    </clipPath>
  </defs>

  <style>
    .mono {{ font-family: 'JetBrains Mono', 'Fira Code', 'SFMono-Regular', Consolas, Menlo, monospace; }}
    .sans {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Inter, Roboto, Helvetica, Arial, sans-serif; }}
    .ascii {{ font-family: 'JetBrains Mono', 'Fira Code', Consolas, 'Courier New', monospace; font-size: 8.6px; font-weight: 700; letter-spacing: 0.55px; }}
    .key {{ fill: {t['accent2']}; font-weight: 600; }}
    .val {{ fill: {t['text_sub']}; font-weight: 500; }}
    .muted {{ fill: {t['text_muted']}; }}
    @keyframes rowIn {{ from {{ opacity: 0; }} to {{ opacity: 1; }} }}
    @keyframes blink {{ 0%, 49% {{ opacity: 1; }} 50%, 100% {{ opacity: 0; }} }}
    @keyframes crtScan {{ 0% {{ transform: translateY(50px); opacity: 0; }} 15% {{ opacity: 0.7; }} 85% {{ opacity: 0.7; }} 100% {{ transform: translateY(314px); opacity: 0; }} }}
    @keyframes pulse {{ 0%, 100% {{ opacity: 1; }} 50% {{ opacity: 0.35; }} }}
    .cursor {{ animation: blink 1.1s infinite; }}
    .crt-beam {{ animation: crtScan 5.5s linear infinite; }}
    .live-dot {{ animation: pulse 2.2s ease-in-out infinite; }}
  </style>

  <g clip-path="url(#frameClip)">
    <rect x="0" y="0" width="900" height="338" fill="url(#bg)"/>
    <rect x="0" y="0" width="900" height="338" fill="url(#dotGrid)"/>

    <!-- Window Chrome -->
    <rect x="0" y="0" width="900" height="34" fill="{t['bar']}" opacity="0.96"/>
    <line x1="0" y1="34" x2="900" y2="34" stroke="{t['divider']}" stroke-width="1"/>
    <circle cx="22" cy="17" r="5" fill="#EF4444" opacity="0.85"/>
    <circle cx="40" cy="17" r="5" fill="#F59E0B" opacity="0.85"/>
    <circle cx="58" cy="17" r="5" fill="#10B981" opacity="0.85"/>
    <text x="82" y="21" class="mono muted" font-size="11">zile@ocean-ai:~ — neofetch --avatar=ascii --telemetry=live</text>

    <rect x="706" y="7" width="174" height="20" rx="10" fill="{t['pill_bg']}" stroke="{t['accent3']}" stroke-width="0.8" stroke-opacity="0.5"/>
    <circle class="live-dot" cx="720" cy="17" r="3.6" fill="{t['accent3']}"/>
    <text x="731" y="20.5" class="mono" font-size="9.8" fill="{t['pill_text']}" letter-spacing="0.6">SYNC · {synced}</text>

    <!-- Left Panel: Crisp Dark Code-Art Frame of User's Anime Avatar -->
    <rect x="24" y="54" width="328" height="258" rx="10" fill="{t['ascii_bg']}" stroke="{t['ascii_border']}" stroke-width="1.2"/>
    <g clip-path="url(#crtClip)">
      {ascii_block}
      <rect class="crt-beam" x="24" y="0" width="328" height="2.2" fill="url(#scanGrad)"/>
    </g>
    <text x="188" y="324" text-anchor="middle" class="mono muted" font-size="9.2">AVATAR_RENDER :: 54×30 RGB_ASCII_MATRIX</text>

    <!-- Right Panel: Executive Minimalist ZILE LIU Identity -->
    <text x="378" y="78" class="sans" font-size="30" font-weight="800" fill="url(#titleGrad)" letter-spacing="-0.4">ZILE LIU</text>
    <text x="518" y="76" class="mono" font-size="12.5" font-weight="600" fill="{t['accent']}">// 刘子乐</text>
    <text x="378" y="99" class="mono muted" font-size="11">zile@enterprise-ai.ocean — shipping deterministic AI × Ocean systems</text>
    <line x1="378" y1="110" x2="872" y2="110" stroke="{t['divider']}" stroke-width="1"/>

    <!-- Live Neofetch Key-Value Specs -->
    {specs_markup}

    <!-- Palette Swatches & Command Prompt -->
    <g>
      {swatches_markup}
    </g>
    <text x="378" y="318" class="mono muted" font-size="11">$ ./ship --domain=enterprise-ai --ocean=true<tspan class="cursor" fill="{t['accent']}"> ▌</tspan></text>
  </g>

  <rect x="2" y="2" width="896" height="334" rx="14" fill="none" stroke="{t['border']}" stroke-width="1.3"/>
</svg>
"""


def render_architecture_svg(theme_name: str) -> str:
    t = THEMES[theme_name]
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 190" width="900" height="190" role="img" aria-label="Deterministic Enterprise AI Pipeline ({theme_name})">
  <defs>
    <linearGradient id="pbg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="{t['bg0']}"/>
      <stop offset="100%" stop-color="{t['bg2']}"/>
    </linearGradient>
    <linearGradient id="cbg" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="{t['card_bg0']}"/>
      <stop offset="100%" stop-color="{t['card_bg1']}"/>
    </linearGradient>
  </defs>
  <style>
    .mono {{ font-family: 'JetBrains Mono', 'Fira Code', Consolas, monospace; }}
    .sans {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Inter, sans-serif; }}
    @keyframes flow {{ to {{ stroke-dashoffset: -24; }} }}
    .wire {{ stroke-dasharray: 5 5; animation: flow 1.6s linear infinite; }}
  </style>

  <rect x="2" y="2" width="896" height="186" rx="12" fill="url(#pbg)" stroke="{t['border']}" stroke-width="1.2"/>
  <text x="24" y="28" class="mono" font-size="10.8" font-weight="700" fill="{t['accent2']}" letter-spacing="1.1">// SYSTEM ARCHITECTURE · DETERMINISTIC ENTERPRISE AI</text>
  <text x="876" y="28" text-anchor="end" class="mono" font-size="10" fill="{t['text_muted']}">PERCEPTION ≠ EXECUTION</text>
  <line x1="24" y1="39" x2="876" y2="39" stroke="{t['divider']}" stroke-width="1"/>

  <line class="wire" x1="214" y1="98" x2="246" y2="98" stroke="{t['accent']}" stroke-width="1.8"/>
  <polygon points="246,94 253,98 246,102" fill="{t['accent']}"/>

  <line class="wire" x1="438" y1="98" x2="470" y2="98" stroke="{t['accent2']}" stroke-width="1.8"/>
  <polygon points="470,94 477,98 470,102" fill="{t['accent2']}"/>

  <line class="wire" x1="662" y1="98" x2="694" y2="98" stroke="{t['accent3']}" stroke-width="1.8"/>
  <polygon points="694,94 701,98 694,102" fill="{t['accent3']}"/>

  <g transform="translate(24, 54)">
    <rect width="190" height="88" rx="9" fill="url(#cbg)" stroke="{t['accent2']}" stroke-width="1" stroke-opacity="0.5"/>
    <text x="14" y="21" class="mono" font-size="9.8" fill="{t['accent2']}">01 // PERCEPTION</text>
    <text x="14" y="40" class="sans" font-size="13" font-weight="700" fill="{t['text_main']}">Multimodal Ingest</text>
    <text x="14" y="58" class="mono" font-size="9.8" fill="{t['text_muted']}">• VLM Vision &amp; OCR</text>
    <text x="14" y="74" class="mono" font-size="9.8" fill="{t['text_muted']}">• NOAA 1.55M / RSS</text>
  </g>

  <g transform="translate(254, 54)">
    <rect width="184" height="88" rx="9" fill="url(#cbg)" stroke="{t['accent']}" stroke-width="1.2" stroke-opacity="0.75"/>
    <text x="14" y="21" class="mono" font-size="9.8" fill="{t['accent']}">02 // GUARDRAILS</text>
    <text x="14" y="40" class="sans" font-size="13" font-weight="700" fill="{t['text_main']}">Deterministic Core</text>
    <text x="14" y="58" class="mono" font-size="9.8" fill="{t['text_sub']}">• Unit &amp; IQR Math</text>
    <text x="14" y="74" class="mono" font-size="9.8" fill="{t['text_sub']}">• 0.1ms Circuit Breaker</text>
  </g>

  <g transform="translate(478, 54)">
    <rect width="184" height="88" rx="9" fill="url(#cbg)" stroke="{t['accent4']}" stroke-width="1" stroke-opacity="0.55"/>
    <text x="14" y="21" class="mono" font-size="9.8" fill="{t['accent4']}">03 // DECISION</text>
    <text x="14" y="40" class="sans" font-size="13" font-weight="700" fill="{t['text_main']}">Agent Reasoning</text>
    <text x="14" y="58" class="mono" font-size="9.8" fill="{t['text_muted']}">• 4D Exec Synthesis</text>
    <text x="14" y="74" class="mono" font-size="9.8" fill="{t['text_muted']}">• k-Anon Benchmarks</text>
  </g>

  <g transform="translate(702, 54)">
    <rect width="174" height="88" rx="9" fill="url(#cbg)" stroke="{t['accent3']}" stroke-width="1" stroke-opacity="0.55"/>
    <text x="14" y="21" class="mono" font-size="9.8" fill="{t['accent3']}">04 // DELIVERY</text>
    <text x="14" y="40" class="sans" font-size="13" font-weight="700" fill="{t['text_main']}">Edge Production</text>
    <text x="14" y="58" class="mono" font-size="9.8" fill="{t['text_muted']}">• Cloudflare / Web3D</text>
    <text x="14" y="74" class="mono" font-size="9.8" fill="{t['text_muted']}">• Mini-Program / CI</text>
  </g>

  <text x="450" y="170" text-anchor="middle" class="mono" font-size="10.8" fill="{t['text_muted']}">
    "LLMs handle multimodal perception &amp; synthesis. Deterministic code owns pricing, math, and safety boundaries."
  </text>
</svg>
"""


def build_wave_path(period: float, amp: float, base_y: float, phase: float, total_w: float, bottom_y: float) -> str:
    """Create a seamless periodic sine-wave SVG path spanning total_w (2 * period) for smooth horizontal looping."""
    pts = []
    step = 18
    x = 0
    while x <= total_w + step:
        rad = (x / period) * 2.0 * math.pi + phase
        y = base_y + math.sin(rad) * amp + math.sin(rad * 2.0 + 0.7) * (amp * 0.22)
        pts.append((x, y))
        x += step
    d = [f"M {pts[0][0]:.1f} {pts[0][1]:.1f}"]
    for i in range(1, len(pts)):
        px, py = pts[i - 1]
        cx, cy = pts[i]
        mx, my = (px + cx) / 2.0, (py + cy) / 2.0
        d.append(f"Q {px:.1f} {py:.1f} {mx:.1f} {my:.1f}")
    d.append(f"L {total_w:.1f} {bottom_y:.1f} L 0 {bottom_y:.1f} Z")
    return " ".join(d)


def build_wave_crest_stroke(period: float, amp: float, base_y: float, phase: float, total_w: float) -> str:
    pts = []
    step = 18
    x = 0
    while x <= total_w + step:
        rad = (x / period) * 2.0 * math.pi + phase
        y = base_y + math.sin(rad) * amp + math.sin(rad * 2.0 + 0.7) * (amp * 0.22)
        pts.append((x, y))
        x += step
    d = [f"M {pts[0][0]:.1f} {pts[0][1]:.1f}"]
    for i in range(1, len(pts)):
        px, py = pts[i - 1]
        cx, cy = pts[i]
        mx, my = (px + cx) / 2.0, (py + cy) / 2.0
        d.append(f"Q {px:.1f} {py:.1f} {mx:.1f} {my:.1f}")
    return " ".join(d)


def render_ocean_tide_svg(theme_name: str, stats: dict[str, Any]) -> str:
    """
    Signature Ocean Tide Contribution Graph — replaces the cliché pixel snake with
    multi-layer bioluminescent ocean waves surging across the real 53-week GitHub contribution grid,
    plus a real weekly commit energy telemetry curve & pulsing sonar buoys on peak weeks.
    """
    t = THEMES[theme_name]
    cal = stats["contributionsCollection"]["contributionCalendar"]
    weeks = cal["weeks"]
    total_contribs = cal["totalContributions"]

    level_map = {
        "NONE": t["cell_0"],
        "FIRST_QUARTILE": t["cell_1"],
        "SECOND_QUARTILE": t["cell_2"],
        "THIRD_QUARTILE": t["cell_3"],
        "FOURTH_QUARTILE": t["cell_4"],
    }

    # Layout of 53x7 grid inside 900x212 card
    grid_x = 30
    grid_y = 54
    cell = 12.2
    gap = 3.6
    step = cell + gap  # 15.8 -> 53 * 15.8 = 837.4 -> fits cleanly in 30..870!

    cells_svg = []
    weekly_totals = []
    for wi, week in enumerate(weeks[:53]):
        w_sum = 0
        for di, day in enumerate(week["contributionDays"]):
            cnt = day["contributionCount"]
            w_sum += cnt
            lvl = day["contributionLevel"]
            fill = level_map.get(lvl, t["cell_0"])
            cx = grid_x + wi * step
            cy = grid_y + di * step
            opacity = "0.95" if cnt > 0 else ("0.55" if theme_name == "dark" else "0.75")
            glow = ' filter="url(#cellGlow)"' if lvl in ("THIRD_QUARTILE", "FOURTH_QUARTILE") else ""
            cells_svg.append(
                f'<rect x="{cx:.1f}" y="{cy:.1f}" width="{cell:.1f}" height="{cell:.1f}" '
                f'rx="2.6" fill="{fill}" opacity="{opacity}"{glow}/>'
            )
        weekly_totals.append(w_sum)

    # Real weekly commit energy curve floating gracefully across the grid
    max_w = max(weekly_totals) if weekly_totals and max(weekly_totals) > 0 else 1
    curve_pts = []
    buoys_svg = []
    base_curve_y = 156.0
    for wi, wt in enumerate(weekly_totals):
        px = grid_x + wi * step + cell / 2.0
        # Subtle living ocean baseline + true commit energy lift
        baseline_ripple = math.sin(wi * 0.45) * 3.5
        lift = (wt / max_w) * 76.0 if wt > 0 else 0.0
        py = base_curve_y - lift + baseline_ripple
        curve_pts.append((px, py))
        if wt > 0:
            r = 3.2 if wt >= max_w * 0.45 else 2.2
            buoys_svg.append(
                f'<circle cx="{px:.1f}" cy="{py:.1f}" r="{r + 3.2:.1f}" fill="{t["accent"]}" opacity="0.22" class="buoy"/>'
                f'<circle cx="{px:.1f}" cy="{py:.1f}" r="{r:.1f}" fill="{t["accent"]}"/>'
            )

    curve_d = [f"M {curve_pts[0][0]:.1f} {curve_pts[0][1]:.1f}"]
    for i in range(1, len(curve_pts)):
        x0, y0 = curve_pts[i - 1]
        x1, y1 = curve_pts[i]
        xm = (x0 + x1) / 2.0
        curve_d.append(f"C {xm:.1f} {y0:.1f}, {xm:.1f} {y1:.1f}, {x1:.1f} {y1:.1f}")
    energy_path = " ".join(curve_d)

    # 3 seamless periodic wave layers spanning 1800px (period=900px) so translateX(-900px) loops invisibly forever!
    wave_back = build_wave_path(period=900, amp=13, base_y=146, phase=0.2, total_w=1800, bottom_y=212)
    wave_mid = build_wave_path(period=900, amp=16, base_y=157, phase=1.9, total_w=1800, bottom_y=212)
    wave_front = build_wave_path(period=900, amp=11, base_y=168, phase=3.5, total_w=1800, bottom_y=212)
    crest_mid = build_wave_crest_stroke(period=900, amp=16, base_y=157, phase=1.9, total_w=1800)
    crest_front = build_wave_crest_stroke(period=900, amp=11, base_y=168, phase=3.5, total_w=1800)

    # Floating bioluminescent foam particles riding along the tide
    particles = []
    for i in range(14):
        px = 50 + i * 62
        py = 148 + (i % 4) * 7
        pr = 1.4 + (i % 3) * 0.5
        dur = 2.4 + (i % 4) * 0.7
        particles.append(
            f'<circle cx="{px}" cy="{py}" r="{pr:.1f}" fill="{t["wave_crest"]}" opacity="0.65">'
            f'<animate attributeName="opacity" values="0.15;0.85;0.15" dur="{dur:.1f}s" repeatCount="indefinite"/>'
            f"</circle>"
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 212" width="900" height="212" role="img" aria-label="Ocean Tide Contribution Graph ({theme_name})">
  <defs>
    <linearGradient id="tbg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="{t['bg0']}"/>
      <stop offset="100%" stop-color="{t['bg2']}"/>
    </linearGradient>
    <linearGradient id="wBackGrad" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="{t['wave_back']}" stop-opacity="0.28"/>
      <stop offset="100%" stop-color="{t['wave_back']}" stop-opacity="0.04"/>
    </linearGradient>
    <linearGradient id="wMidGrad" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="{t['wave_mid']}" stop-opacity="0.34"/>
      <stop offset="100%" stop-color="{t['wave_mid']}" stop-opacity="0.08"/>
    </linearGradient>
    <linearGradient id="wFrontGrad" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="{t['wave_front']}" stop-opacity="0.32"/>
      <stop offset="100%" stop-color="{t['wave_front']}" stop-opacity="0.12"/>
    </linearGradient>
    <filter id="cellGlow" x="-40%" y="-40%" width="180%" height="180%">
      <feGaussianBlur stdDeviation="2.0" result="blur"/>
      <feMerge>
        <feMergeNode in="blur"/>
        <feMergeNode in="SourceGraphic"/>
      </feMerge>
    </filter>
    <clipPath id="tideClip">
      <rect x="2" y="2" width="896" height="208" rx="12"/>
    </clipPath>
  </defs>

  <style>
    .mono {{ font-family: 'JetBrains Mono', 'Fira Code', Consolas, monospace; }}
    @keyframes surgeSlow {{ from {{ transform: translateX(0px); }} to {{ transform: translateX(-900px); }} }}
    @keyframes surgeMid  {{ from {{ transform: translateX(-900px); }} to {{ transform: translateX(0px); }} }}
    @keyframes surgeFast {{ from {{ transform: translateX(0px); }} to {{ transform: translateX(-900px); }} }}
    @keyframes buoyPulse {{ 0%, 100% {{ opacity: 0.16; }} 50% {{ opacity: 0.45; }} }}
    .wave-back  {{ animation: surgeSlow 14s linear infinite; }}
    .wave-mid   {{ animation: surgeMid  10s linear infinite; }}
    .wave-front {{ animation: surgeFast 7.5s linear infinite; }}
    .buoy       {{ animation: buoyPulse 2.8s ease-in-out infinite; }}
  </style>

  <g clip-path="url(#tideClip)">
    <rect x="0" y="0" width="900" height="212" fill="url(#tbg)"/>

    <!-- Header -->
    <text x="30" y="28" class="mono" font-size="10.8" font-weight="700" fill="{t['accent2']}" letter-spacing="1.0">// TIDAL CONTRIBUTION TELEMETRY · 53-WEEK OCEAN WAVE</text>
    <text x="870" y="28" text-anchor="end" class="mono" font-size="10" fill="{t['text_muted']}">{total_contribs} CONTRIBUTIONS · AUTO-SYNCED VIA ACTIONS</text>
    <line x1="30" y1="39" x2="870" y2="39" stroke="{t['divider']}" stroke-width="1"/>

    <!-- Real 53x7 Contribution Heatmap Cells -->
    <g>
      {"".join(cells_svg)}
    </g>

    <!-- Live Weekly Commit Sonar Telemetry Line + Peak Buoys -->
    <path d="{energy_path}" fill="none" stroke="{t['accent']}" stroke-width="1.6" stroke-opacity="0.72" stroke-linecap="round"/>
    <g>{"".join(buoys_svg)}</g>

    <!-- 3-Layer Animated Surging Ocean Waves -->
    <g class="wave-back">
      <path d="{wave_back}" fill="url(#wBackGrad)"/>
    </g>
    <g class="wave-mid">
      <path d="{wave_mid}" fill="url(#wMidGrad)"/>
      <path d="{crest_mid}" fill="none" stroke="{t['wave_crest']}" stroke-width="1.2" stroke-opacity="0.48"/>
    </g>
    <g class="wave-front">
      <path d="{wave_front}" fill="url(#wFrontGrad)"/>
      <path d="{crest_front}" fill="none" stroke="{t['wave_crest']}" stroke-width="1.6" stroke-opacity="0.75"/>
    </g>

    <!-- Bioluminescent Foam Particles -->
    <g>{"".join(particles)}</g>

    <!-- Subtle Bottom Legend -->
    <text x="30" y="198" class="mono" font-size="9.5" fill="{t['text_muted']}">SEA_STATE :: SURGING · 36.0671° N, 120.3826° E</text>
    <g transform="translate(724, 189)">
      <text x="0" y="9" class="mono" font-size="9.2" fill="{t['text_muted']}">CALM</text>
      <rect x="34" y="1" width="9" height="9" rx="2" fill="{t['cell_0']}"/>
      <rect x="46" y="1" width="9" height="9" rx="2" fill="{t['cell_1']}"/>
      <rect x="58" y="1" width="9" height="9" rx="2" fill="{t['cell_2']}"/>
      <rect x="70" y="1" width="9" height="9" rx="2" fill="{t['cell_3']}"/>
      <rect x="82" y="1" width="9" height="9" rx="2" fill="{t['cell_4']}"/>
      <text x="98" y="9" class="mono" font-size="9.2" fill="{t['text_muted']}">SWELL</text>
    </g>
  </g>

  <rect x="2" y="2" width="896" height="208" rx="12" fill="none" stroke="{t['border']}" stroke-width="1.2"/>
</svg>
"""


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--stats-json", type=Path, default=None, help="Optional local GraphQL stats JSON file.")
    parser.add_argument("--avatar", type=Path, default=Path("assets/avatar-source.png"))
    parser.add_argument("--out-dir", type=Path, default=Path("assets"))
    args = parser.parse_args()

    stats = load_stats(args.stats_json)
    ascii_rows = build_ascii_avatar_svg_lines(args.avatar, cols=54, rows=30)

    args.out_dir.mkdir(parents=True, exist_ok=True)
    for theme in ("dark", "light"):
        (args.out_dir / f"neofetch-{theme}.svg").write_text(
            render_neofetch_svg(theme, stats, ascii_rows), encoding="utf-8"
        )
        (args.out_dir / f"architecture-{theme}.svg").write_text(
            render_architecture_svg(theme), encoding="utf-8"
        )
        (args.out_dir / f"ocean-tide-{theme}.svg").write_text(
            render_ocean_tide_svg(theme, stats), encoding="utf-8"
        )
    print(f"Generated 6 dual-theme SVGs in {args.out_dir.resolve()}")


if __name__ == "__main__":
    main()
