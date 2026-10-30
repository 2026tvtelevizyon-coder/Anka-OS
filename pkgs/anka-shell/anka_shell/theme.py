"""Anka tasarim dili: renkler (token) ve GTK4 CSS.

Renkler `design/tokens.json` ile ayni kaynaktan gelir; web prototipi ve GTK
kabugu boylece ayni gorunur.
"""

from __future__ import annotations

TOKENS = {
    "bg": "#11131a",
    "bg_alt": "#1a1e28",
    "surface": "#222736",
    "surface_hi": "#2c3346",
    "border": "#333a4f",
    "text": "#f2f4f8",
    "text_dim": "#9aa3b8",
    "accent": "#e2452f",       # Anka kirmizisi
    "accent_soft": "#ff7a5c",
    "accent_2": "#3fb8c9",     # turkuaz vurgu
    "ok": "#3fbf7f",
    "warn": "#e8b64c",
    "danger": "#ef5f5f",
    "radius": "14px",
    "radius_sm": "9px",
    "font": "Inter, Cantarell, Noto Sans, sans-serif",
}

CSS = """
window {{
  background-color: {bg};
  color: {text};
  font-family: {font};
}}
.panel {{
  background-color: alpha({bg_alt}, 0.92);
  border-bottom: 1px solid {border};
  padding: 0 10px;
  min-height: 40px;
}}
.panel button {{
  background: transparent; border: none; box-shadow: none;
  color: {text_dim}; padding: 4px 10px; border-radius: {radius_sm};
}}
.panel button:hover {{ background-color: {surface}; color: {text}; }}
.panel .clock {{ color: {text}; font-weight: 600; padding: 0 8px; }}
.panel .pill {{
  background-color: {surface}; border-radius: {radius_sm}; padding: 4px 10px;
  color: {text_dim};
}}
.launcher {{
  background-color: alpha({bg}, 0.96);
  padding: 36px 64px;
}}
.launcher entry {{
  background-color: {surface}; color: {text}; border: 1px solid {border};
  border-radius: {radius}; padding: 12px 18px; font-size: 15px;
}}
.launcher entry:focus {{ border-color: {accent}; }}
.app-tile {{
  background-color: transparent; border-radius: {radius}; padding: 10px;
  min-width: 96px;
}}
.app-tile:hover, .app-tile:focus {{ background-color: {surface}; }}
.app-tile image {{ margin-bottom: 8px; }}
.app-tile label {{ color: {text}; font-size: 12px; }}
.dock {{
  background-color: alpha({surface}, 0.94);
  border: 1px solid {border};
  border-radius: {radius};
  padding: 8px 12px;
}}
.dock button {{
  background: transparent; border: none; box-shadow: none; padding: 6px;
  border-radius: {radius_sm};
}}
.dock button:hover {{ background-color: {surface_hi}; }}
.section-title {{ color: {text_dim}; font-size: 12px; font-weight: 700; }}
.button-primary {{
  background-color: {accent}; color: #fff; border: none;
  border-radius: {radius_sm}; padding: 8px 16px; font-weight: 600;
}}
.button-primary:hover {{ background-color: {accent_soft}; }}
.button-primary:disabled {{ background-color: {surface_hi}; color: {text_dim}; }}
.button-flat {{
  background-color: {surface}; color: {text}; border: 1px solid {border};
  border-radius: {radius_sm}; padding: 8px 16px;
}}
.card {{
  background-color: {bg_alt}; border: 1px solid {border};
  border-radius: {radius}; padding: 18px;
}}
.badge-info {{ color: {text_dim}; }}
.badge-warn {{ color: {warn}; }}
.badge-danger {{ color: {danger}; }}
.title-1 {{ font-size: 22px; font-weight: 700; }}
.subtitle {{ color: {text_dim}; font-size: 13px; }}
.progress-label {{ color: {text_dim}; font-size: 12px; }}
"""


def css() -> str:
    """Token'lari CSS sablonuna uygular."""
    return CSS.format(**TOKENS)
