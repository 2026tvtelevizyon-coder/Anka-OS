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

.desktop {{
  background-image: linear-gradient(160deg, #0b0d14 0%, #141a26 45%, #221018 100%);
}}
.desktop-icon {{
  border-radius: {radius_sm};
  padding: 6px;
}}
.desktop-icon:hover {{
  background-color: alpha({surface}, 0.55);
}}
.desktop-icon-label {{
  color: {text}; font-size: 12px; font-weight: 500;
  text-shadow: 0 1px 2px rgba(0,0,0,0.85);
}}
.context-menu {{
  background-color: alpha({bg_alt}, 0.98);
  border: 1px solid {border};
  border-radius: {radius_sm};
  padding: 6px;
}}
.context-item {{
  background: transparent; border: none; box-shadow: none;
  color: {text}; padding: 7px 14px; border-radius: 6px;
}}
.context-item:hover {{ background-color: {surface}; }}
.taskbar {{
  background: linear-gradient(180deg, rgba(35, 40, 51, 0.97) 0%, rgba(20, 23, 29, 0.97) 60%, rgba(13, 15, 19, 0.98) 100%);
  border-top: 1px solid rgba(224, 85, 55, 0.55);
  padding: 0 10px;
  min-height: 46px;
  color: {text};
}}
.taskbar-start {{
  background: linear-gradient(180deg, #e05537 0%, #a8321f 100%);
  color: #ffffff; border: none;
  border-radius: 8px; padding: 5px 14px; font-weight: 700;
}}
.taskbar-start:hover {{ background: linear-gradient(180deg, #f0674a 0%, #c03c27 100%); }}
.taskbar-sep {{ background-color: {border}; margin: 10px 6px; }}
.taskbar-app {{
  background: rgba(255, 255, 255, 0.05); border: none; box-shadow: none;
  color: {text}; padding: 4px 10px; border-radius: 8px;
}}
.taskbar-app:hover {{ background-color: rgba(255, 255, 255, 0.14); }}
.taskbar-window {{
  background-color: {surface}; border: 1px solid {border};
  border-bottom: 2px solid {accent};
  color: {text}; padding: 4px 10px; border-radius: 8px;
}}
.taskbar-window:hover {{ background-color: {surface_hi}; }}
.taskbar-tray {{ padding: 0 4px; }}
.taskbar-tray-btn {{
  background: transparent; border: none; box-shadow: none;
  padding: 4px 5px; border-radius: 6px;
}}
.taskbar-tray-btn:hover {{ background-color: rgba(255, 255, 255, 0.12); }}
.taskbar-status {{ color: {text_dim}; font-size: 12px; padding: 0 6px; }}
.taskbar-clock {{ color: {text}; font-weight: 700; font-size: 13px; padding: 0 10px; }}

.sidebar {{
  background-color: {bg_alt};
  border-right: 1px solid {border};
  padding: 10px 8px;
}}
.sidebar-item {{
  background: transparent; border: none; box-shadow: none;
  color: {text_dim}; padding: 9px 12px; border-radius: {radius_sm};
}}
.sidebar-item:hover {{ background-color: {surface}; color: {text}; }}
.toolbar {{
  background-color: {bg_alt}; border-bottom: 1px solid {border};
  padding: 8px 12px; color: {text};
}}
.toolbar button {{
  background-color: {surface}; border: 1px solid {border};
  color: {text}; border-radius: 6px; padding: 4px 10px;
}}
.file-list {{ background-color: {bg}; }}
.file-list row {{ padding: 8px 10px; border-radius: 6px; }}
.file-list row:hover {{ background-color: {surface}; }}
.file-list row:selected {{ background-color: {surface_hi}; }}
"""


def css() -> str:
    """Token'lari CSS sablonuna uygular."""
    return CSS.format(**TOKENS)
