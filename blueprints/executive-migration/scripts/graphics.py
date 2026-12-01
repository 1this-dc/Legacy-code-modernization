"""Secondary vector graphics for the executive blueprint."""

from __future__ import annotations

from typing import Any

from architecture import (
    BLUE,
    BLUE_LIGHT,
    FOREST,
    FOREST_RULE,
    GOLD,
    INK,
    MUTED,
    MUTED_DARK,
    ORANGE,
    ORANGE_DARK,
    PAPER,
    PAPER_LIGHT,
    RULE,
    TEAL,
    TEAL_LIGHT,
    _line,
    _path,
    _rect,
    _t,
)


def render_gantt(sequence: dict[str, Any]) -> str:
    waves = sequence["waves"]
    w, h = 1200, 250
    x0, x1 = 176, 1168
    left, right = 36, 232
    month_px = (x1 - x0) / 18

    def mx(month: float) -> float:
        return x0 + month * month_px

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" role="img" '
        f'aria-label="Eighteen-month migration sequence: a three-month assessment, then four production waves.">'
    ]

    # Phase wash
    parts += [
        _rect(x0, 24, 3 * month_px, 198, FOREST, "none", opacity=0.035),
        _rect(mx(3), 24, 15 * month_px, 198, TEAL, "none", opacity=0.035),
        _t(mx(1.5), 38, "PILOT", 9, ORANGE_DARK, "mono", 600, "middle", 1.4),
        _t(mx(10.5), 38, "FOUR PRODUCTION WAVES", 9, TEAL, "mono", 600, "middle", 1.4),
    ]

    # Month grid and labels
    for month in (0, 3, 6, 9, 12, 15, 18):
        x = mx(month)
        parts.append(_line(x, 48, x, 222, RULE, 0.7, dash="2 3" if month not in (0, 18) else None))
        parts.append(_t(x, 60, f"M{month}", 9, MUTED, "mono", 400, "middle", 0.5))
    parts += [
        _line(x0, 222, x1, 222, INK, 1.2),
        _line(x0, 48, x0, 222, INK, 1.2),
    ]

    colors = [ORANGE, TEAL, "#3C8C80", "#5DA095", "#8BBDB2"]
    for index, wave in enumerate(waves):
        y = 78 + index * 32
        start = mx(wave["start"])
        end = mx(wave["end"])
        fill = colors[index % len(colors)]
        parts += [
            _t(36, y + 4, wave["id"], 10, ORANGE_DARK if wave["id"] == "00" else TEAL, "mono", 600),
            _t(64, y + 5, wave["label"], 13, INK, "sans", 600),
            _t(64, y + 18, wave["months"], 8.5, MUTED, "mono", 400),
            _rect(start, y - 8, end - start, 22, fill, "none", rx=2),
        ]
        # Gate diamond at the exit
        gate_x = end
        parts.append(
            f'<path d="M {gate_x} {y-5} L {gate_x+6} {y+3} L {gate_x} {y+11} L {gate_x-6} {y+3} Z" '
            f'fill="{PAPER}" stroke="{ORANGE_DARK}" stroke-width="1.1"/>'
        )
        # Bar caption inside, or to the right if narrow
        if end - start > 72:
            parts.append(_t(start + 8, y + 6, wave["months"], 8, PAPER, "mono", 500))
        else:
            parts.append(_t(end + 10, y + 6, wave["months"], 8, MUTED, "mono", 400))

    parts += [
        _line(x0, 238, x1, 238, RULE, 0.8),
        _t(x0, 248, "MONTH", 7.5, MUTED, "mono", 500, spacing=1.1),
        _t(x1, 248, "FOUR DOMAINS LIVE AT M18", 7.5, ORANGE_DARK, "mono", 500, "end", 1.1),
    ]
    parts.append("</svg>")
    return "".join(parts)


def render_dataflow(data: dict[str, Any]) -> str:
    d = data["data"]
    w, h = 900, 300
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" role="img" '
        f'aria-label="DB2 data continuity loop: services write through to DB2, CDC publishes ordered changes to Kafka, and a reconciler proves parity.">'
    ]
    parts.append(
        f"""<defs>
        <marker id="df-orange" markerWidth="8" markerHeight="8" refX="7" refY="3" orient="auto">
          <path d="M0,0 L7,3 L0,6" fill="none" stroke="{ORANGE}" stroke-width="1.3"/>
        </marker>
        <marker id="df-teal" markerWidth="8" markerHeight="8" refX="7" refY="3" orient="auto">
          <path d="M0,0 L7,3 L0,6" fill="none" stroke="{TEAL}" stroke-width="1.3"/>
        </marker>
        </defs>"""
    )

    # Boxes
    parts += [
        _rect(8, 70, 154, 122, BLUE, "none"),
        _t(24, 102, "DB2", 30, PAPER, "serif", 600),
        _t(24, 119, "z/OS", 9, BLUE_LIGHT, "mono", 500, spacing=1.0),
        _t(24, 145, "38 TB", 16, PAPER, "mono", 500),
        _t(24, 161, "system of record", 8, BLUE_LIGHT, "sans", 400),
        _t(24, 180, "v13 · data sharing", 7.5, BLUE_LIGHT, "mono", 400),
    ]
    parts += [
        _rect(190, 70, 148, 122, PAPER_LIGHT, RULE, 0.9),
        _rect(190, 70, 148, 3, ORANGE, "none"),
        _t(204, 94, "DB2 CHANGE STREAM", 8, MUTED, "mono", 600, spacing=0.8),
        _t(204, 118, "InfoSphere CDC", 11, INK, "sans", 600),
        _t(204, 133, "Q Replication", 11, INK, "sans", 600),
        _t(204, 154, "→ Kafka", 10, ORANGE_DARK, "sans", 600),
        _t(204, 174, "ordered · <1s", 7.5, MUTED, "mono", 400),
    ]
    parts += [
        _rect(366, 70, 182, 122, FOREST, FOREST_RULE, 0.8),
        _t(380, 94, "KAFKA EVENT BACKBONE", 8, PAPER, "mono", 600, spacing=0.8),
        _t(380, 118, "commit-ordered", 10, TEAL_LIGHT, "mono", 400),
        _t(380, 133, "replayable", 10, TEAL_LIGHT, "mono", 400),
        _t(380, 148, "idempotent", 10, TEAL_LIGHT, "mono", 400),
        _t(380, 174, "consumer offsets", 7.5, MUTED_DARK, "mono", 400),
    ]
    parts += [
        _rect(564, 70, 168, 122, PAPER_LIGHT, RULE, 0.9),
        _t(578, 94, "SPRING BOOT SERVICES", 8, MUTED, "mono", 600, spacing=0.8),
        _t(578, 118, "new reads", 11, INK, "sans", 600),
        _t(578, 133, "new writes", 11, INK, "sans", 600),
        _t(578, 154, "DB2 Connect / JDBC", 8, MUTED, "mono", 400),
        _t(578, 174, "same schema", 8, MUTED, "sans", 400),
    ]
    parts += [
        _rect(748, 70, 144, 122, PAPER_LIGHT, RULE, 0.9),
        _rect(748, 70, 3, 122, TEAL, "none"),
        _t(762, 94, "RECONCILER", 8, MUTED, "mono", 600, spacing=0.8),
        _t(762, 118, "100% monetary", 11, INK, "sans", 600),
        _t(762, 134, "counts · sums", 8, MUTED, "sans", 400),
        _t(762, 149, "proofs", 8, MUTED, "sans", 400),
        _t(762, 174, "0.01% non-money", 7.5, TEAL, "mono", 400),
    ]

    # Top flow
    parts += [
        _line(162, 118, 190, 118, ORANGE, 2, "5 4", "df-orange"),
        _line(338, 118, 366, 118, ORANGE, 2, "5 4", "df-orange"),
        _line(548, 118, 564, 118, ORANGE, 2, "5 4", "df-orange"),
        _line(732, 118, 748, 118, TEAL, 2, marker="df-teal"),
    ]
    parts += [
        _t(266, 62, "COMMIT LOG →", 7.5, ORANGE_DARK, "mono", 500, "middle", 0.8),
        _t(556, 62, "EVENTS →", 7.5, ORANGE_DARK, "mono", 500, "middle", 0.8),
        _t(740, 62, "PROOF →", 7.5, TEAL, "mono", 500, "middle", 0.8),
    ]

    # Return rail
    parts += [
        _path("M 820 192 V 248 H 85 V 192", TEAL, 1.8, marker="df-teal"),
        _t(440, 262, "WRITE-THROUGH  /  RECONCILIATION  /  PROOF", 8, TEAL, "mono", 500, "middle", 0.8),
        _t(440, 280, d["callout"], 9.5, INK, "sans", 600, "middle"),
    ]
    parts.append("</svg>")
    return "".join(parts)
