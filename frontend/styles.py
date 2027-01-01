from __future__ import annotations

import html
from typing import Any

import streamlit as st

_BADGE_TONES: dict[str, tuple[str, str, str]] = {
    "blue": ("#EFF6FF", "#1D4ED8", "#BFDBFE"),
    "green": ("#ECFDF5", "#047857", "#A7F3D0"),
    "amber": ("#FFFBEB", "#B45309", "#FDE68A"),
    "red": ("#FEF2F2", "#B91C1C", "#FECACA"),
    "slate": ("#F1F5F9", "#334155", "#CBD5E1"),
    "indigo": ("#EEF2FF", "#4338CA", "#C7D2FE"),
}

_DARK_BADGE_TONES: dict[str, tuple[str, str, str]] = {
    "blue": ("#1E3A8A", "#BFDBFE", "#3B82F6"),
    "green": ("#064E3B", "#A7F3D0", "#10B981"),
    "amber": ("#78350F", "#FDE68A", "#F59E0B"),
    "red": ("#7F1D1D", "#FECACA", "#EF4444"),
    "slate": ("#1E293B", "#CBD5E1", "#475569"),
    "indigo": ("#312E81", "#C7D2FE", "#6366F1"),
}


def inject_custom_css(theme_mode: str = "light") -> None:
    """Inject clean, modern UI styling for light or dark mode."""
    is_dark = theme_mode == "dark"

    bg_app = "#0B1120" if is_dark else "#F8FAFC"
    bg_surface = "#111827" if is_dark else "#FFFFFF"
    bg_subtle = "#1E293B" if is_dark else "#F8FAFC"
    border_col = "#334155" if is_dark else "#E2E8F0"
    border_dashed = "#475569" if is_dark else "#CBD5E1"
    text_primary = "#F1F5F9" if is_dark else "#0F172A"
    text_secondary = "#94A3B8" if is_dark else "#475569"
    text_muted = "#94A3B8" if is_dark else "#64748B"
    hero_bg = (
        "linear-gradient(135deg, #1E293B 0%, #1E1B4B 100%)"
        if is_dark
        else "linear-gradient(135deg, #EFF6FF 0%, #EEF2FF 100%)"
    )
    hero_border = "#334155" if is_dark else "#DBEAFE"
    banner_bg = (
        "linear-gradient(135deg, #111827 0%, #1E293B 100%)"
        if is_dark
        else "linear-gradient(135deg, #FFFFFF 0%, #F8FAFC 100%)"
    )
    accent_text = "#60A5FA" if is_dark else "#2563EB"
    pill_hover_bg = "#1E293B" if is_dark else "#F8FAFC"

    dark_overrides = ""
    if is_dark:
        dark_overrides = f"""
        [data-testid="stAppViewContainer"],
        [data-testid="stHeader"],
        .stApp {{
            background-color: {bg_app} !important;
            color: {text_primary} !important;
        }}
        [data-testid="stBottom"],
        [data-testid="stBottom"] > div {{
            background-color: {bg_app} !important;
        }}
        p, li, span, label, div[data-testid="stMarkdownContainer"] {{
            color: {text_primary};
        }}
        [data-testid="stCaptionContainer"],
        [data-testid="stCaptionContainer"] p {{
            color: {text_muted} !important;
        }}
        input, textarea, select,
        [data-baseweb="input"] > div,
        [data-baseweb="textarea"] > div,
        [data-baseweb="select"] > div {{
            background-color: {bg_subtle} !important;
            color: {text_primary} !important;
            border-color: {border_col} !important;
        }}
        [data-testid="stChatInput"] textarea {{
            background-color: {bg_subtle} !important;
            color: {text_primary} !important;
        }}
        [data-testid="stChatMessage"] {{
            background-color: {bg_surface} !important;
            border: 1px solid {border_col};
            border-radius: 12px;
        }}
        .stButton > button:not([kind="primary"]),
        .stDownloadButton > button {{
            background-color: {bg_subtle} !important;
            color: {text_primary} !important;
            border-color: {border_col} !important;
        }}
        .stTabs [data-baseweb="tab"] {{
            color: {text_muted} !important;
        }}
        .stTabs [aria-selected="true"] {{
            color: {accent_text} !important;
        }}
        """

    st.markdown(
        f"""
        <style>
        /* Layout & typography */
        .block-container {{
            padding-top: 1.75rem;
            padding-bottom: 3rem;
            max-width: 1180px;
        }}
        [data-testid="stSidebar"] {{
            border-right: 1px solid {border_col};
            background-color: {bg_surface} !important;
        }}
        [data-testid="stSidebar"] .block-container {{
            padding-top: 1.5rem;
        }}
        h1, h2, h3, h4 {{
            letter-spacing: -0.015em;
            color: {text_primary} !important;
        }}
        {dark_overrides}

        /* Metric cards */
        [data-testid="stMetric"] {{
            background: {bg_surface};
            border: 1px solid {border_col};
            border-radius: 12px;
            padding: 0.85rem 1rem;
            box-shadow: 0 1px 2px rgba(15, 23, 42, 0.06);
        }}
        [data-testid="stMetricValue"] {{
            color: {text_primary} !important;
        }}
        [data-testid="stMetricLabel"] {{
            font-size: 0.8rem;
            font-weight: 600;
            color: {text_muted} !important;
            text-transform: uppercase;
            letter-spacing: 0.03em;
        }}

        /* Bordered containers */
        [data-testid="stVerticalBlockBorderWrapper"] {{
            border-radius: 12px !important;
            border-color: {border_col} !important;
            background-color: {bg_surface};
            box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
        }}

        /* Horizontal navigation radio pills */
        div[role="radiogroup"][aria-orientation="horizontal"] {{
            gap: 0.4rem;
            flex-wrap: wrap;
        }}
        div[role="radiogroup"][aria-orientation="horizontal"] > label {{
            background: {bg_surface};
            border: 1px solid {border_col};
            border-radius: 999px;
            padding: 0.35rem 0.9rem;
            margin-right: 0 !important;
            transition: all 0.15s ease;
        }}
        div[role="radiogroup"][aria-orientation="horizontal"] > label:hover {{
            border-color: #60A5FA;
            background: {pill_hover_bg};
        }}

        /* Buttons */
        .stButton > button, .stDownloadButton > button {{
            border-radius: 8px;
            font-weight: 500;
            transition: all 0.15s ease;
        }}

        /* Expanders */
        [data-testid="stExpander"] {{
            border-radius: 12px;
            border-color: {border_col};
            background-color: {bg_surface};
        }}

        /* Custom components */
        .medha-badge {{
            display: inline-flex;
            align-items: center;
            padding: 0.18rem 0.6rem;
            border-radius: 999px;
            font-size: 0.75rem;
            font-weight: 600;
            line-height: 1.3;
            border: 1px solid transparent;
            vertical-align: middle;
        }}
        .medha-brand {{
            display: flex;
            align-items: center;
            gap: 0.65rem;
            margin-bottom: 0.25rem;
        }}
        .medha-brand-logo {{
            width: 36px;
            height: 36px;
            border-radius: 10px;
            background: linear-gradient(135deg, #2563EB 0%, #4F46E5 100%);
            color: #FFFFFF !important;
            display: inline-flex;
            align-items: center;
            justify-content: center;
            font-weight: 800;
            font-size: 1.05rem;
            box-shadow: 0 2px 6px rgba(37, 99, 235, 0.25);
        }}
        .medha-brand-title {{
            font-size: 1.35rem;
            font-weight: 800;
            color: {text_primary};
            line-height: 1.1;
        }}
        .medha-brand-sub {{
            font-size: 0.78rem;
            color: {text_muted};
            margin-bottom: 0.75rem;
        }}
        .medha-user-card {{
            background: {bg_subtle};
            border: 1px solid {border_col};
            border-radius: 12px;
            padding: 0.85rem 0.95rem;
            margin-bottom: 0.6rem;
        }}
        .medha-user-name {{
            color: {text_primary};
            font-size: 0.95rem;
            font-weight: 700;
        }}
        .medha-user-email {{
            color: {text_muted};
            font-size: 0.8rem;
            margin-top: 0.2rem;
            word-break: break-all;
        }}
        .medha-course-banner {{
            background: {banner_bg};
            border: 1px solid {border_col};
            border-left: 4px solid #2563EB;
            border-radius: 12px;
            padding: 1rem 1.25rem;
            margin-bottom: 1rem;
            box-shadow: 0 1px 3px rgba(15, 23, 42, 0.05);
        }}
        .medha-course-title {{
            font-size: 1.05rem;
            font-weight: 700;
            color: {text_primary};
        }}
        .medha-course-desc {{
            font-size: 0.86rem;
            color: {text_secondary};
            margin-top: 0.3rem;
        }}
        .medha-section-header {{
            margin-top: 0.25rem;
            margin-bottom: 0.9rem;
        }}
        .medha-section-header h2 {{
            margin: 0;
            font-size: 1.45rem;
            font-weight: 700;
        }}
        .medha-section-header p {{
            margin: 0.2rem 0 0 0;
            color: {text_muted};
            font-size: 0.92rem;
        }}
        .medha-hero {{
            background: {hero_bg};
            border: 1px solid {hero_border};
            border-radius: 16px;
            padding: 1.5rem 1.75rem;
            margin-bottom: 1.25rem;
        }}
        .medha-hero-eyebrow {{
            font-size: 0.8rem;
            font-weight: 700;
            color: {accent_text};
            text-transform: uppercase;
            letter-spacing: 0.06em;
        }}
        .medha-hero-sub {{
            margin: 0;
            color: {text_secondary};
            font-size: 0.95rem;
        }}
        .medha-empty {{
            background: {bg_surface};
            border: 1px dashed {border_dashed};
            border-radius: 12px;
            padding: 1.5rem;
            text-align: center;
            color: {text_secondary};
            margin: 0.5rem 0;
        }}
        .medha-empty-title {{
            font-weight: 600;
            color: {text_primary};
            margin-bottom: 0.25rem;
        }}
        .medha-empty-desc {{
            font-size: 0.88rem;
            color: {text_muted};
        }}
        .medha-question-stem {{
            font-size: 1.06rem;
            font-weight: 500;
            color: {text_primary};
            margin: 0.4rem 0 0.8rem 0;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def status_badge(label: str, tone: str = "slate") -> str:
    """Return an HTML pill badge with safe escaping."""
    palette = _DARK_BADGE_TONES if st.session_state.get("theme_mode") == "dark" else _BADGE_TONES
    bg, fg, border = palette.get(tone, palette["slate"])
    safe_label = html.escape(label)
    return (
        f'<span class="medha-badge" style="background:{bg};color:{fg};border-color:{border};">'
        f"{safe_label}</span>"
    )


def difficulty_tone(difficulty: str) -> str:
    """Map question difficulty to a badge color tone."""
    return {"easy": "green", "medium": "amber", "hard": "red"}.get(difficulty.lower(), "slate")


def classification_tone(classification: str) -> str:
    """Map subtopic performance classification to a badge color tone."""
    val = classification.lower()
    if "strong" in val or "master" in val:
        return "green"
    if "weak" in val or "needs" in val:
        return "red"
    if "moderate" in val or "developing" in val:
        return "amber"
    return "indigo"


def render_section_header(title: str, subtitle: str | None = None) -> None:
    """Render a clean section title and optional muted subtitle."""
    sub_html = f"<p>{html.escape(subtitle)}</p>" if subtitle else ""
    st.markdown(
        f'<div class="medha-section-header"><h2>{html.escape(title)}</h2>{sub_html}</div>',
        unsafe_allow_html=True,
    )


def render_course_banner(course: dict[str, Any] | None) -> None:
    """Render a compact context banner for the currently selected course."""
    if course is None:
        return
    is_pub = bool(course.get("is_published"))
    badge = status_badge("Published • Locked" if is_pub else "Draft • Editable", "green" if is_pub else "amber")
    title = html.escape(course["title"])
    desc = html.escape(course.get("description") or "No description provided.")
    st.markdown(
        f"""
        <div class="medha-course-banner">
            <div style="display:flex;justify-content:space-between;align-items:center;gap:0.75rem;flex-wrap:wrap;">
                <div class="medha-course-title">{title}</div>
                <div>{badge}</div>
            </div>
            <div class="medha-course-desc">{desc}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_empty_state(title: str, description: str) -> None:
    """Render a clean dashed empty-state card."""
    st.markdown(
        f"""
        <div class="medha-empty">
            <div class="medha-empty-title">{html.escape(title)}</div>
            <div class="medha-empty-desc">{html.escape(description)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
