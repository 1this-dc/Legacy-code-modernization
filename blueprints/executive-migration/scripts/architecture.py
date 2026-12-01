"""Generate the Executive Migration Blueprint architecture plate as SVG.

The plate is intentionally drawn as a systems cross-section rather than a
generic box-and-arrow slide: the z/OS estate is a dense strata column, the
four cutover gates are growth rings on a single graft line, and DB2 sits in
a cold reservoir that the rest of the system circulates through.
"""

from __future__ import annotations

from html import escape
from typing import Any

W, H = 1600, 1200

PAPER = "#F2EEE3"
PAPER_LIGHT = "#F8F5EC"
INK = "#16201B"
FOREST = "#10251F"
FOREST_LIGHT = "#19332A"
FOREST_RULE = "#2E463C"
MUTED = "#647168"
MUTED_DARK = "#A5B2A9"
RULE = "#C9C1B1"
ORANGE = "#D65A2A"
ORANGE_DARK = "#A8401F"
TEAL = "#14766C"
TEAL_LIGHT = "#7FB5AA"
BLUE = "#123C4A"
BLUE_LIGHT = "#7FA5AE"
GOLD = "#A98B55"


def _t(
    x: float,
    y: float,
    text: str,
    size: float = 16,
    fill: str = INK,
    font: str = "sans",
    weight: int = 400,
    anchor: str = "start",
    spacing: float = 0,
    opacity: float = 1,
) -> str:
    family = {
        "sans": "'Plex Sans', Arial, sans-serif",
        "serif": "'Plex Serif', Georgia, serif",
        "mono": "'Plex Mono', Consolas, monospace",
    }[font]
    attrs = [
        f'x="{x}"',
        f'y="{y}"',
        f'font-family="{family}"',
        f'font-size="{size}"',
        f'font-weight="{weight}"',
        f'fill="{fill}"',
        f'text-anchor="{anchor}"',
    ]
    if spacing:
        attrs.append(f'letter-spacing="{spacing}"')
    if opacity != 1:
        attrs.append(f'opacity="{opacity}"')
    return f"<text {' '.join(attrs)}>{escape(text)}</text>"


def _rect(
    x: float,
    y: float,
    w: float,
    h: float,
    fill: str = "none",
    stroke: str = "none",
    sw: float = 1,
    rx: float = 0,
    opacity: float = 1,
    dash: str | None = None,
) -> str:
    parts = [
        f'x="{x}"',
        f'y="{y}"',
        f'width="{w}"',
        f'height="{h}"',
        f'fill="{fill}"',
        f'stroke="{stroke}"',
        f'stroke-width="{sw}"',
    ]
    if rx:
        parts.append(f'rx="{rx}"')
    if opacity != 1:
        parts.append(f'opacity="{opacity}"')
    if dash:
        parts.append(f'stroke-dasharray="{dash}"')
    return f"<rect {' '.join(parts)}/>"


def _line(
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    stroke: str = RULE,
    sw: float = 1,
    dash: str | None = None,
    marker: str | None = None,
    opacity: float = 1,
) -> str:
    parts = [
        f'x1="{x1}"',
        f'y1="{y1}"',
        f'x2="{x2}"',
        f'y2="{y2}"',
        f'stroke="{stroke}"',
        f'stroke-width="{sw}"',
    ]
    if dash:
        parts.append(f'stroke-dasharray="{dash}"')
    if marker:
        parts.append(f'marker-end="url(#{marker})"')
    if opacity != 1:
        parts.append(f'opacity="{opacity}"')
    return f"<line {' '.join(parts)}/>"


def _path(
    d: str,
    stroke: str = ORANGE,
    sw: float = 1,
    fill: str = "none",
    dash: str | None = None,
    marker: str | None = None,
    opacity: float = 1,
) -> str:
    parts = [
        f'd="{d}"',
        f'fill="{fill}"',
        f'stroke="{stroke}"',
        f'stroke-width="{sw}"',
        'stroke-linecap="round"',
        'stroke-linejoin="round"',
    ]
    if dash:
        parts.append(f'stroke-dasharray="{dash}"')
    if marker:
        parts.append(f'marker-end="url(#{marker})"')
    if opacity != 1:
        parts.append(f'opacity="{opacity}"')
    return f"<path {' '.join(parts)}/>"


def _badge(x: float, y: float, label: str, state: str) -> str:
    """Wave badge: first filled orange, next outlined orange, later muted."""
    if state == "first":
        fill, stroke, color = ORANGE, ORANGE, PAPER
    elif state == "next":
        fill, stroke, color = "none", ORANGE, ORANGE
    else:
        fill, stroke, color = "none", "#506158", MUTED_DARK
    return (
        f'<circle cx="{x}" cy="{y}" r="11" fill="{fill}" stroke="{stroke}" stroke-width="1.2"/>'
        + _t(x, y + 3.5, label, 8.5, color, "mono", 500, "middle")
    )


def _module_row(
    x: float,
    y: float,
    w: float,
    module: dict[str, Any],
    accent: str,
) -> str:
    state = module.get("state", "later")
    if state == "first":
        row_fill, row_stroke = "#1E382F", ORANGE
    elif state == "next":
        row_fill, row_stroke = "#1A3028", "#74513E"
    else:
        row_fill, row_stroke = "#172A23", "#32483D"
    out = [
        _rect(x, y, w, 34, row_fill, row_stroke, 0.8),
        _rect(x, y, 3, 34, accent if state in ("first", "next") else "#3B4D44", "none"),
        _t(x + 14, y + 15, module["name"], 15, PAPER, "sans", 600),
        _t(x + 14, y + 28, module["meta"], 9, MUTED_DARK, "mono", 400),
    ]
    wave = module.get("wave", "—")
    if wave != "—":
        out.append(_badge(x + w - 20, y + 17, wave, state))
    return "".join(out)


def _chip(x: float, y: float, w: float, h: float, service: dict[str, Any]) -> str:
    state = service.get("state", "later")
    if state == "wave":
        rail = ORANGE if service["wave"] in ("Wave 01", "Wave 02") else TEAL
        badge_color = ORANGE if service["wave"] in ("Wave 01", "Wave 02") else TEAL
    elif state == "shared":
        rail, badge_color = GOLD, GOLD
    else:
        rail, badge_color = "#8B958D", MUTED
    out = [
        _rect(x, y, w, h, PAPER_LIGHT, RULE, 0.9),
        _rect(x, y, 3, h, rail, "none"),
        _t(x + 16, y + 23, service["wave"].upper(), 9, MUTED, "mono", 500, spacing=1.5),
        _t(x + 16, y + 54, service["name"], 22, INK, "serif", 600),
        _t(x + 16, y + 74, service["tech"], 11, MUTED, "sans", 400),
        _line(x + 16, y + 86, x + w - 16, y + 86, RULE, 0.7),
        _t(x + 16, y + 103, "SPRING BOOT 3" if "Boot" in service["tech"] else "SPRING BATCH", 8.5, MUTED, "mono", 400, spacing=0.7),
        _t(x + w - 16, y + 103, "JAVA 21", 8.5, badge_color, "mono", 500, "end", 0.7),
    ]
    return "".join(out)


def _ring(x: float, y: float, wave: dict[str, Any], side: str = "right") -> str:
    out = [
        f'<circle cx="{x}" cy="{y}" r="17" fill="{PAPER}" stroke="{ORANGE}" stroke-width="1.4"/>',
        f'<circle cx="{x}" cy="{y}" r="11.5" fill="none" stroke="{ORANGE}" stroke-width="0.9" opacity="0.65"/>',
        f'<circle cx="{x}" cy="{y}" r="5" fill="{ORANGE}"/>',
        f'<line x1="{x-23}" y1="{y}" x2="{x-18}" y2="{y}" stroke="{ORANGE}" stroke-width="0.8"/>',
        f'<line x1="{x+18}" y1="{y}" x2="{x+23}" y2="{y}" stroke="{ORANGE}" stroke-width="0.8"/>',
    ]
    detail = f'{wave["window"]} · {wave["stage"]}'
    if wave["id"] != "04":
        detail += f' · {wave["gate"]}'
    if side == "right":
        lx = x + 28
        out += [
            _line(x + 23, y, lx, y, ORANGE, 0.8),
            _t(lx, y - 5, f'{wave["id"]}  {wave["name"].upper()}', 15, INK, "sans", 600, spacing=0.4),
            _t(lx, y + 10, detail, 9.5, MUTED, "mono", 400),
        ]
    else:
        lx = x - 28
        out += [
            _line(lx, y, x - 17, y, ORANGE, 0.8),
            _t(lx, y - 5, f'{wave["id"]}  {wave["name"].upper()}', 15, INK, "sans", 600, "end", 0.4),
            _t(lx, y + 10, detail, 9.5, MUTED, "mono", 400, "end"),
        ]
    return "".join(out)


def render_svg(data: dict[str, Any]) -> str:
    arch = data["architecture"]
    seq_waves = {w["id"]: w for w in data["sequence"]["waves"]}

    parts: list[str] = []
    parts.append(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" role="img" '
        f'aria-label="Architecture plate: a zero-downtime strangler-fig migration from IBM z/OS to Spring Boot, with DB2 as the system of record.">'
    )
    parts.append(
        f"""<defs>
        <pattern id="grid" width="20" height="20" patternUnits="userSpaceOnUse">
          <path d="M 20 0 L 0 0 0 20" fill="none" stroke="{RULE}" stroke-width="0.55" opacity="0.42"/>
        </pattern>
        <marker id="arrow-orange" markerWidth="8" markerHeight="8" refX="7" refY="3" orient="auto">
          <path d="M0,0 L7,3 L0,6" fill="none" stroke="{ORANGE}" stroke-width="1.3"/>
        </marker>
        <marker id="arrow-teal" markerWidth="8" markerHeight="8" refX="7" refY="3" orient="auto">
          <path d="M0,0 L7,3 L0,6" fill="none" stroke="{TEAL}" stroke-width="1.3"/>
        </marker>
        <marker id="arrow-blue" markerWidth="8" markerHeight="8" refX="7" refY="3" orient="auto">
          <path d="M0,0 L7,3 L0,6" fill="none" stroke="{BLUE}" stroke-width="1.3"/>
        </marker>
        </defs>"""
    )
    parts.append(f'<rect width="{W}" height="{H}" fill="{PAPER}"/>')
    parts.append(f'<rect x="28" y="28" width="{W-56}" height="{H-56}" fill="url(#grid)"/>')
    parts.append(_rect(28, 28, W - 56, H - 56, "none", RULE, 1.2))

    # Registration marks
    for x, y in [(46, 46), (W - 46, 46), (46, H - 46), (W - 46, H - 46)]:
        parts.append(f'<circle cx="{x}" cy="{y}" r="3" fill="none" stroke="{MUTED}" stroke-width="0.8"/>')
        parts.append(f'<line x1="{x-8}" y1="{y}" x2="{x+8}" y2="{y}" stroke="{MUTED}" stroke-width="0.5"/>')
        parts.append(f'<line x1="{x}" y1="{y-8}" x2="{x}" y2="{y+8}" stroke="{MUTED}" stroke-width="0.5"/>')

    # Header
    parts += [
        _t(64, 63, "X-RAY", 13, INK, "mono", 600, spacing=3.5),
        _t(154, 63, "ARCHITECTURE PLATE  /  03", 10, MUTED, "mono", 400, spacing=1.6),
        _t(64, 112, "One module at a time.", 55, INK, "serif", 400),
        _t(64, 166, "No switch-off day.", 55, INK, "serif", 400),
        _t(64, 196, arch["subtitle"], 15, MUTED, "sans", 400),
    ]

    # Header legend
    parts.append(_line(1140, 78, 1536, 78, INK, 1))
    parts.append(        _t(1140, 64, "CONTINUITY LEGEND", 10, MUTED, "mono", 500, spacing=1.4))
    legend_y = 100
    for item in arch["legend"]:
        color = {"teal": TEAL, "orange": ORANGE, "blue": BLUE}[item["color"]]
        if item["style"] == "ring":
            parts.append(f'<circle cx="1150" cy="{legend_y-4}" r="6" fill="none" stroke="{color}" stroke-width="1.4"/>')
            parts.append(f'<circle cx="1150" cy="{legend_y-4}" r="2" fill="{color}"/>')
        elif item["style"] == "dash":
            parts.append(_line(1140, legend_y - 4, 1162, legend_y - 4, color, 2, "4 3"))
        else:
            parts.append(_line(1140, legend_y - 4, 1162, legend_y - 4, color, 2.2))
        parts.append(_t(1174, legend_y, item["label"], 12, MUTED, "sans", 400))
        legend_y += 22

    parts.append(_line(64, 218, 1536, 218, INK, 1.6))
    parts.append(_t(1536, 210, "PLATE 03 / 08", 9, MUTED, "mono", 400, "end", 1.3))

    # Section labels
    parts += [
        _t(64, 247, "01  /  LEGACY ESTATE", 10.5, MUTED, "mono", 600, spacing=1.5),
        _t(500, 247, "02  /  STRANGLER FIG", 10.5, MUTED, "mono", 600, spacing=1.5),
        _t(960, 247, "03  /  TARGET ESTATE", 10.5, MUTED, "mono", 600, spacing=1.5),
        _line(64, 256, 460, 256, RULE, 0.8),
        _line(500, 256, 900, 256, RULE, 0.8),
        _line(960, 256, 1536, 256, RULE, 0.8),
    ]

    # z/OS CICS panel
    cics = arch["cics"]
    parts += [
        _rect(64, 264, 396, 212, FOREST, FOREST_RULE, 0.8),
        _rect(64, 264, 396, 3, ORANGE, "none"),
        _t(84, 292, cics["label"], 16, PAPER, "sans", 600, spacing=0.8),
        _t(440, 292, cics["meta"], 9, MUTED_DARK, "mono", 400, "end", 0.8),
    ]
    for index, module in enumerate(cics["modules"]):
        parts.append(_module_row(80, 312 + index * 40, 364, module, ORANGE))

    # z/OS batch panel
    batch = arch["batch"]
    parts += [
        _rect(64, 496, 396, 212, FOREST, FOREST_RULE, 0.8),
        _rect(64, 496, 396, 3, GOLD, "none"),
        _t(84, 524, batch["label"], 16, PAPER, "sans", 600, spacing=0.8),
        _t(440, 524, batch["meta"], 9, MUTED_DARK, "mono", 400, "end", 0.7),
    ]
    for index, module in enumerate(batch["modules"]):
        parts.append(_module_row(80, 544 + index * 40, 364, module, GOLD))

    # Router
    router = arch["router"]
    parts += [
        _rect(500, 264, 400, 80, FOREST, FOREST_RULE, 0.8),
        _t(518, 291, router["title"], 14, PAPER, "sans", 600, spacing=0.8),
        _t(518, 311, router["body"], 11.5, MUTED_DARK, "sans", 400),
        _t(518, 330, router["detail"], 9, TEAL_LIGHT, "mono", 400),
        _t(882, 291, "PER MODULE", 8.5, ORANGE, "mono", 500, "end", 1.1),
    ]

    # The graft line: a single organic path through four growth rings.
    vine_d = (
        "M 500 700 "
        "C 520 692 520 672 540 650 "
        "C 564 624 580 594 610 560 "
        "C 634 532 650 502 680 470 "
        "C 704 452 722 442 750 430 "
        "C 786 380 844 330 930 320"
    )
    parts.append(_path(vine_d, ORANGE, 11, opacity=0.10))
    parts.append(_path(vine_d, ORANGE, 3.2))
    parts.append(_path(vine_d, TEAL, 1, dash="2 6", opacity=0.9))

    # Growth rings with wave labels, placed on the graft.
    rings = [(540, 650), (610, 560), (680, 470), (750, 430)]
    ring_sides = ["right", "right", "right", "right"]
    for (rx, ry), wave, side in zip(rings, arch["waves"], ring_sides):
        parts.append(_ring(rx, ry, wave, side))

    # The graft terminates at the target estate header, not at a single service.
    parts.append(_path("M 930 320 C 938 312 944 300 946 288", ORANGE, 3.2, marker="arrow-orange"))

    # Cloud chips
    services = arch["cloud"]["services"]
    for index, service in enumerate(services):
        col = index % 2
        row = index // 2
        parts.append(_chip(960 + col * 300, 264 + row * 136, 276, 116, service))
    parts += [
        _t(960, 684, arch["cloud"]["meta"], 9, MUTED, "mono", 400, spacing=1.1),
        _line(960, 696, 1536, 696, RULE, 0.8),
    ]

    # Graft note
    parts += [
        _t(500, 724, "ONE RING = ONE PRODUCTION CUTOVER · THE OLD PATH STAYS WARM", 9, ORANGE_DARK, "mono", 500, spacing=0.7),
    ]

    # Data continuity panel
    parts += [
        _t(64, 752, "04  /  DATA CONTINUITY", 10, MUTED, "mono", 600, spacing=1.5),
        _line(64, 762, 1536, 762, RULE, 0.8),
    ]

    # DB2 reservoir
    db2 = arch["db2"]
    parts += [
        _rect(64, 776, 216, 116, BLUE, "none"),
        _t(82, 808, "DB2", 40, PAPER, "serif", 600),
        _t(82, 828, "z/OS", 11, BLUE_LIGHT, "mono", 500, spacing=1.2),
        _t(262, 808, "38 TB", 20, PAPER, "mono", 500, "end"),
        _t(262, 826, "1.2B rows/day", 9, BLUE_LIGHT, "mono", 400, "end"),
        _line(82, 844, 262, 844, "#3B6470", 0.8),
        _t(82, 864, db2["detail"], 9.2, BLUE_LIGHT, "sans", 400),
        _t(82, 881, "SYSTEM OF RECORD", 9, PAPER, "mono", 500, spacing=1.0),
        f'<circle cx="252" cy="875" r="3" fill="{ORANGE}"/>',
    ]

    # CDC
    cdc = arch["cdc"]
    parts += [
        _rect(310, 776, 180, 116, PAPER_LIGHT, RULE, 0.9),
        _rect(310, 776, 180, 3, ORANGE, "none"),
        _t(324, 800, cdc["title"], 10.5, MUTED, "mono", 600, spacing=1.0),
        _t(324, 824, "InfoSphere CDC /", 11, INK, "sans", 500),
        _t(324, 838, "Q Replication", 11, INK, "sans", 500),
        _t(324, 855, "→ Kafka", 11, ORANGE_DARK, "sans", 600),
        _t(324, 878, cdc["detail"], 8.5, MUTED, "mono", 400),
    ]

    # Kafka backbone
    parts += [
        _rect(520, 776, 280, 116, FOREST, FOREST_RULE, 0.8),
        _t(536, 800, "KAFKA EVENT BACKBONE", 10.5, PAPER, "mono", 600, spacing=0.9),
        _t(536, 824, "commit-ordered", 11, TEAL_LIGHT, "mono", 400),
        _t(536, 840, "replayable", 11, TEAL_LIGHT, "mono", 400),
        _t(536, 856, "idempotent consumers", 11, TEAL_LIGHT, "mono", 400),
    ]
    # Topic ticks
    for i in range(7):
        x = 660 + i * 17
        parts.append(_line(x, 872, x, 860 - (i % 3) * 2, ORANGE, 1.2, opacity=0.8))

    # Services reference
    parts += [
        _rect(830, 776, 230, 116, PAPER_LIGHT, RULE, 0.9),
        _t(846, 800, "SPRING BOOT SERVICES", 10.5, MUTED, "mono", 600, spacing=0.8),
        _t(846, 826, "new reads, new writes", 11, INK, "sans", 500),
        _t(846, 842, "DB2 Connect / JDBC", 10.5, MUTED, "mono", 400),
        _t(846, 858, "same schema, same rules", 9.5, MUTED, "sans", 400),
        _t(1044, 878, "READ MODELS", 8.5, ORANGE_DARK, "mono", 500, "end", 0.8),
    ]

    # Reconciler
    parts += [
        _rect(1090, 776, 210, 116, PAPER_LIGHT, RULE, 0.9),
        _rect(1090, 776, 3, 116, TEAL, "none"),
        _t(1106, 800, arch["reconciler"]["title"], 10.5, MUTED, "mono", 600, spacing=0.9),
        _t(1106, 826, "100% monetary", 14, INK, "sans", 600),
        _t(1106, 844, "counts · sums · proofs", 9.5, MUTED, "sans", 400),
        _t(1106, 860, "exception queue", 9.5, TEAL, "mono", 400),
        _t(1106, 878, "0.01% sample / non-money", 8.5, MUTED, "mono", 400),
    ]

    # One-writer stamp / callout
    parts += [
        _rect(1330, 776, 206, 116, "none", ORANGE, 1.3),
        _t(1350, 806, "NO DUAL-WRITE", 10, ORANGE_DARK, "mono", 600, spacing=1.0),
        _t(1350, 832, "ONE WRITER", 18, INK, "sans", 600, spacing=0.2),
        _t(1350, 850, "PER RECORD", 18, INK, "sans", 600, spacing=0.2),
        _t(1350, 874, "DB2 remains authoritative.", 10, MUTED, "sans", 400),
    ]

    # Data flows: top stream and bottom return.
    parts += [
        _line(280, 812, 310, 812, ORANGE, 2, "5 4", "arrow-orange"),
        _line(490, 812, 520, 812, ORANGE, 2, "5 4", "arrow-orange"),
        _line(800, 812, 830, 812, ORANGE, 2, "5 4", "arrow-orange"),
        _line(1060, 812, 1090, 812, TEAL, 2, marker="arrow-teal"),
        _t(672, 748, "COMMIT-ORDERED CHANGE →", 8.5, ORANGE_DARK, "mono", 500, spacing=0.6),
        _t(1116, 748, "PROOF →", 8.5, TEAL, "mono", 500, spacing=0.6),
    ]
    # Return rail from reconciler to DB2.
    parts += [
        _path("M 1195 892 V 916 H 172 V 892", TEAL, 1.8, marker="arrow-teal"),
        _t(690, 932, "WRITE-THROUGH  /  RECONCILIATION", 9, TEAL, "mono", 500, spacing=0.8),
        _t(690, 946, "DB2 stays the system of record; no second ledger", 10, MUTED, "sans", 400),
    ]

    # Zero-downtime control loop
    parts += [
        _t(64, 990, "05  /  ZERO-DOWNTIME CONTROL LOOP", 10.5, MUTED, "mono", 600, spacing=1.5),
        _line(64, 1000, 1536, 1000, RULE, 0.8),
        _line(150, 1054, 1270, 1054, INK, 1.1),
    ]
    rail_x = [150, 430, 710, 990, 1270]
    for index, (x, label) in enumerate(zip(rail_x, arch["rail"])):
        parts += [
            f'<circle cx="{x}" cy="1054" r="16" fill="{PAPER}" stroke="{ORANGE}" stroke-width="1.4"/>',
            f'<circle cx="{x}" cy="1054" r="4" fill="{ORANGE}"/>',
            _t(x, 1030, f"0{index+1}", 8.5, ORANGE_DARK, "mono", 500, "middle", 1.0),
            _t(x, 1090, label, 16, INK, "sans", 600, "middle"),
        ]
    details = [
        "live traffic copied",
        "counts + sums agree",
        "1% → 10% → 100%",
        "flag, then retire old",
        "30 days clean, signed",
    ]
    for x, detail in zip(rail_x, details):
        parts.append(_t(x, 1106, detail, 9, MUTED, "mono", 400, "middle"))

    # No-freeze stamp
    parts += [
        f'<rect x="1344" y="1016" width="180" height="62" fill="none" stroke="{ORANGE}" stroke-width="1.8" transform="rotate(-2 1434 1047)"/>',
        _t(1434, 1041, "NO GLOBAL", 13, ORANGE_DARK, "mono", 600, "middle", 1.6),
        _t(1434, 1062, "FREEZE", 13, ORANGE_DARK, "mono", 600, "middle", 1.6),
    ]

    # Footer
    parts += [
        _line(64, 1144, 1536, 1144, RULE, 0.9),
        _t(64, 1166, "X-RAY / MODERNIZATION ECONOMICS", 9, MUTED, "mono", 400, spacing=1.1),
        _t(800, 1166, "EXECUTIVE MIGRATION BLUEPRINT / SAMPLE PROFILE", 9, MUTED, "mono", 400, "middle", 0.8),
        _t(1536, 1166, "CONFIDENTIAL", 9, ORANGE_DARK, "mono", 500, "end", 1.2),
    ]
    parts.append("</svg>")
    return "".join(parts)
