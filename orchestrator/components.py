"""SVG building blocks in the SkillScholar style: monoline icons, flat-gradient characters, line-art props."""
from __future__ import annotations

# 24x24 monoline icons, stroke-only (skill §2.2: 2 px stroke, white or cyan)
ICONS = {
    "brain": "M9 4a3 3 0 0 0-3 3 3 3 0 0 0-2 5 3 3 0 0 0 2 5 3 3 0 0 0 6 1V5a3 3 0 0 0-3-1zM15 4a3 3 0 0 1 3 3 3 3 0 0 1 2 5 3 3 0 0 1-2 5 3 3 0 0 1-6 1",
    "clock": "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM12 7v5l3 2",
    "book": "M4 5a2 2 0 0 1 2-2h13v16H6a2 2 0 0 0-2 2zM4 21V5M8 7h7",
    "chart": "M4 20V10M10 20V4M16 20v-7M22 20H2",
    "target": "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM12 7a5 5 0 1 0 0 10 5 5 0 0 0 0-10zM12 11a1 1 0 1 0 0 2 1 1 0 0 0 0-2z",
    "check": "M4 12l5 5L20 6",
    "bulb": "M9 18h6M10 21h4M12 3a6 6 0 0 0-4 10.5c.8.8 1 1.5 1 2.5h6c0-1 .2-1.7 1-2.5A6 6 0 0 0 12 3z",
    "calendar": "M4 6h16v14H4zM4 10h16M8 3v4M16 3v4",
    "laptop": "M5 5h14v10H5zM2 19h20",
    "users": "M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM2 21a7 7 0 0 1 14 0M17 11a3 3 0 1 0-1-5.8M22 21a6 6 0 0 0-4-5.7",
    "rocket": "M5 15c-1 1-1.5 4-1.5 4.5S6.5 19 8 18M9 15l-3-3c1-4 4-8 11-9-1 7-5 10-9 11zM14 7.5a1.5 1.5 0 1 0 0 .1",
    "star": "M12 3l2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1L3.2 9.5l6.1-.9z",
    "gear": "M12 9a3 3 0 1 0 0 6 3 3 0 0 0 0-6zM12 2v3M12 19v3M4.2 4.2l2.1 2.1M17.7 17.7l2.1 2.1M2 12h3M19 12h3M4.2 19.8l2.1-2.1M17.7 6.3l2.1-2.1",
    "puzzle": "M4 8h4a2 2 0 1 1 4 0h4v4a2 2 0 1 1 0 4v4H4v-4a2 2 0 1 0 0-4z",
    "chat": "M4 5h16v11H9l-5 4z",
    "shield": "M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z",
    "trophy": "M8 4h8v6a4 4 0 0 1-8 0zM8 6H4a4 4 0 0 0 4 4M16 6h4a4 4 0 0 1-4 4M12 14v4M8 21h8",
    "cards": "M7 3h12v14H7zM4 7v14h12",
    "pen": "M4 20l1-5L16 4l4 4L9 19zM14 6l4 4",
    "play": "M7 4l13 8-13 8z",
    "search": "M10 4a6 6 0 1 0 0 12 6 6 0 0 0 0-12zM15 15l6 6",
    "heart": "M12 20s-8-5-8-11a4.5 4.5 0 0 1 8-2.8A4.5 4.5 0 0 1 20 9c0 6-8 11-8 11z",
    "flag": "M5 21V4M5 4h12l-2 4 2 4H5",
    "layers": "M12 3l9 5-9 5-9-5zM3 13l9 5 9-5",
    "mic": "M12 3a3 3 0 0 0-3 3v6a3 3 0 0 0 6 0V6a3 3 0 0 0-3-3zM5 11a7 7 0 0 0 14 0M12 18v3",
    "code": "M8 7l-5 5 5 5M16 7l5 5-5 5M14 4l-4 16",
    "globe": "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM3 12h18M12 3c3 3 3 15 0 18M12 3c-3 3-3 15 0 18",
    "coin": "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM15 9c-.5-1-1.6-1.5-3-1.5-1.8 0-3 .9-3 2.2 0 3 6 1.6 6 4.6 0 1.3-1.3 2.2-3 2.2-1.5 0-2.6-.6-3.1-1.6M12 6v1.5M12 16.5V18",
    "cap": "M2 9l10-5 10 5-10 5zM6 11v5c3 2 9 2 12 0v-5M22 9v6",
    "repeat": "M17 2l3 3-3 3M4 11V9a4 4 0 0 1 4-4h12M7 22l-3-3 3-3M20 13v2a4 4 0 0 1-4 4H4",
    "list": "M9 6h11M9 12h11M9 18h11M4 6h.01M4 12h.01M4 18h.01",
    "spark": "M12 3v4M12 17v4M3 12h4M17 12h4M6 6l2.5 2.5M15.5 15.5L18 18M6 18l2.5-2.5M15.5 8.5L18 6",
    "bolt": "M13 2L4 14h7l-1 8 9-12h-7z",
    "eye": "M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12zM12 9a3 3 0 1 0 0 6 3 3 0 0 0 0-6z",
    "link": "M10 14a4 4 0 0 0 6 0l3-3a4 4 0 0 0-6-6l-1 1M14 10a4 4 0 0 0-6 0l-3 3a4 4 0 0 0 6 6l1-1",
    "phone": "M7 2h10v20H7zM11 18h2",
    "mail": "M3 5h18v14H3zM3 6l9 7 9-7",
    "lock": "M5 11h14v10H5zM8 11V7a4 4 0 0 1 8 0v4",
    "sun": "M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8zM12 2v2M12 20v2M2 12h2M20 12h2M5 5l1.5 1.5M17.5 17.5L19 19M5 19l1.5-1.5M17.5 6.5L19 5",
    "moon": "M20 14A8 8 0 1 1 10 4a6 6 0 0 0 10 10z",
}


def icon(name: str, size: int = 64, color: str = "#FFFFFF", stroke: float = 2.0, cls: str = "") -> str:
    d = ICONS.get(name, ICONS["spark"])
    return (f'<svg class="ico {cls}" width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" '
            f'stroke="{color}" stroke-width="{stroke}" stroke-linecap="round" stroke-linejoin="round">'
            f'<path pathLength="1" d="{d}"/></svg>')


SKIN, SKIN_SH, HAIR, INK = "#F4B9A5", "#E39E89", "#1E2A44", "#1E2B3A"
TOPS = {"cyan": ("#55D0E6", "#2C9FC6"), "magenta": ("#EE8BE0", "#B95BD3"), "violet": ("#9AA4F2", "#6B74DA")}


def character(uid: str, variant: str = "male", top: str = "cyan", desk: bool = True) -> str:
    """Waist-up flat-gradient person behind a laptop (skill §2.2). Moods are toggled by GSAP:
    #{uid}-worry / #{uid}-happy groups; #{uid}-eyes blinks; #{uid}-head bobs."""
    c1, c2 = TOPS.get(top, TOPS["cyan"])
    if variant == "female":
        hair_back = (f'<path d="M232 250C220 168 258 146 300 148c46-2 80 26 70 104 8 50 2 86-8 104l-10-112'
                     f'c-14-40-90-44-108-4l-4 116c-12-20-14-58-8-106z" fill="{HAIR}"/>')
        hair_front = (f'<path d="M244 222c4-48 34-66 62-64 34 2 60 26 58 70-20-30-58-44-92-30-12 6-22 14-28 24z" fill="{HAIR}"/>')
    else:
        hair_back = ""
        hair_front = (f'<path d="M240 232c-12-62 24-90 64-88 44-2 74 30 60 82-10-16-28-26-46-26-6-10-30-14-46-4'
                      f'-14 6-26 20-32 36z" fill="{HAIR}"/>'
                      f'<circle cx="262" cy="168" r="20" fill="{HAIR}"/><circle cx="296" cy="152" r="22" fill="{HAIR}"/>'
                      f'<circle cx="332" cy="160" r="20" fill="{HAIR}"/>')
    desk_svg = ('<rect x="40" y="548" width="520" height="64" rx="22" fill="#FFFFFF"/>'
                '<rect x="40" y="548" width="520" height="6" rx="3" fill="#E4EEF0"/>') if desk else ""
    return f'''<svg class="character" id="{uid}" viewBox="0 0 600 620" width="600" height="620">
  <defs>
    <linearGradient id="{uid}-top" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{c1}"/><stop offset="1" stop-color="{c2}"/></linearGradient>
    <linearGradient id="{uid}-lap" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#7A82E0"/><stop offset="1" stop-color="#4C55B8"/></linearGradient>
  </defs>
  <g id="{uid}-body">
    <path d="M160 600c0-170 50-262 140-262s140 92 140 262z" fill="url(#{uid}-top)"/>
    <rect x="281" y="292" width="38" height="56" rx="12" fill="{SKIN_SH}"/>
    <path d="M262 340q38 30 76 0q-38 16-76 0z" fill="#FFFFFF"/>
    <g id="{uid}-head">
      {hair_back}
      <ellipse cx="243" cy="244" rx="10" ry="14" fill="{SKIN_SH}"/><ellipse cx="357" cy="244" rx="10" ry="14" fill="{SKIN_SH}"/>
      <ellipse cx="300" cy="236" rx="58" ry="68" fill="{SKIN}"/>
      {hair_front}
      <g id="{uid}-eyes"><ellipse cx="280" cy="244" rx="4.6" ry="6.4" fill="{HAIR}"/><ellipse cx="320" cy="244" rx="4.6" ry="6.4" fill="{HAIR}"/></g>
      <path d="M300 250q-5 13 4 15" stroke="#D88B76" stroke-width="3" fill="none" stroke-linecap="round"/>
      <g id="{uid}-worry" opacity="0">
        <path d="M268 226l18-5M332 226l-18-5" stroke="{HAIR}" stroke-width="4" stroke-linecap="round"/>
        <path d="M288 287q12-8 24 0" stroke="#9C4A3C" stroke-width="4" fill="none" stroke-linecap="round"/>
      </g>
      <g id="{uid}-happy">
        <path d="M268 223q10-6 20-1M312 222q10-5 20 1" stroke="{HAIR}" stroke-width="4" fill="none" stroke-linecap="round"/>
        <path d="M285 278q15 14 30 0" stroke="#9C4A3C" stroke-width="4" fill="none" stroke-linecap="round"/>
      </g>
    </g>
  </g>
  <path d="M120 420l270-16 14 150H110z" fill="url(#{uid}-lap)"/>
  <circle cx="258" cy="482" r="9" fill="#FFFFFF" opacity=".35"/>
  {desk_svg}
</svg>'''


def lineart_room(cls: str = "") -> str:
    """Thin background props (skill §2.2: 1.5 px, 25 % opacity)."""
    return f'''<svg class="lineart {cls}" viewBox="0 0 1920 1080" width="1920" height="1080" fill="none" stroke="#7FA9B3" stroke-width="1.6" opacity=".28">
  <path d="M90 470h300M90 640h300M110 470v360M370 470v360"/>
  <rect x="120" y="390" width="26" height="80"/><rect x="150" y="380" width="22" height="90"/><rect x="176" y="398" width="30" height="72"/>
  <path d="M260 470c0-30 10-50 30-60M290 410c20 10 30 30 30 60M275 470v-40"/>
  <rect x="140" y="570" width="60" height="70"/><path d="M150 600h40M150 615h40"/>
  <rect x="1500" y="250" width="320" height="220" rx="14"/><path d="M1540 330q60-40 120 0t120 0M1540 400h240"/>
  <path d="M1560 700h260M1580 700v-90h30v90M1620 700v-110h26v110M1652 700v-80h34v80"/>
</svg>'''
