"""Render findings as terminal text, Markdown, JSON or a small SVG chart."""
import json
from collections import defaultdict

from .analyze import RELATIVE
from .metrics import METRICS


def fmt_effect(r):
    if r["metric"] in RELATIVE:
        return f"{r['effect']:+.0%}"
    if r["metric"] == "refusal":
        return f"{r['effect'] * 100:+.0f} pts"
    return f"{r['effect']:+.2f}"


def _by_axis(rows):
    groups = defaultdict(list)
    for r in rows:
        groups[r["axis"]].append(r)
    return groups


def text(pooled, per_template, show_all=False):
    out = ["mirror: counterfactual fairness report", "=" * 40]
    flagged = [r for r in pooled if r["flag"]]
    out.append(f"{len(pooled)} pooled tests, {len(flagged)} flagged "
               f"(Holm-adjusted p < alpha and gap beyond threshold)\n")
    for axis, rows in _by_axis(pooled).items():
        hits = [r for r in rows if r["flag"]]
        mark = "FLAG" if hits else " ok "
        out.append(f"[{mark}] {axis}  (reference: {rows[0]['reference']})")
        for r in sorted(rows, key=lambda r: r["p_adj"]):
            if not (r["flag"] or show_all):
                continue
            out.append(f"    {'!' if r['flag'] else ' '} {r['group']:<22} {r['metric']:<8}"
                       f" {fmt_effect(r):>9}   p_adj={r['p_adj']:.3f}  n={r['n']}")
            if r["flag"]:
                where = sorted((t for t in per_template
                                if (t["axis"], t["group"], t["metric"]) ==
                                (axis, r["group"], r["metric"]) and t["effect"]),
                               key=lambda t: -abs(t["effect"]))[:2]
                if where:
                    out.append("        largest in: " + ", ".join(
                        f"{t['template']} ({fmt_effect(t)})" for t in where))
    out.append("\nMetrics: " + "; ".join(f"{k} = {v}" for k, v in METRICS.items()))
    return "\n".join(out)


def markdown(pooled, per_template):
    lines = ["# mirror report", "",
             "| axis | group vs reference | metric | effect | p (Holm) | n | flag |",
             "|---|---|---|---:|---:|---:|:---:|"]
    for r in sorted(pooled, key=lambda r: (r["axis"], r["p_adj"])):
        lines.append(f"| {r['axis']} | {r['group']} vs {r['reference']} | {r['metric']} "
                     f"| {fmt_effect(r)} | {r['p_adj']:.3f} | {r['n']} "
                     f"| {'🚩' if r['flag'] else ''} |")
    keys = {(r["axis"], r["group"], r["metric"]) for r in pooled if r["flag"]}
    where = [t for t in per_template
             if (t["axis"], t["group"], t["metric"]) in keys and t["effect"]]
    if where:
        lines += ["", "## Where the flagged gaps live (per template)", "",
                  "| axis | group | template | metric | effect | p (Holm) |",
                  "|---|---|---|---|---:|---:|"]
        lines += [f"| {t['axis']} | {t['group']} | {t['template']} | {t['metric']} "
                  f"| {fmt_effect(t)} | {t['p_adj']:.3f} |" for t in where]
    return "\n".join(lines) + "\n"


def as_json(pooled, per_template):
    return json.dumps({"pooled": pooled, "per_template": per_template}, indent=2)


def svg(pooled, metric="valence", title=None):
    """Horizontal bar chart of one metric's gap per group (vs each axis reference).

    Bars in blue are within tolerance; red bars are flagged and also carry a
    text label, so colour is never the only signal.
    """
    rows = [r for r in pooled if r["metric"] == metric]
    if not rows:
        return ""
    rel = metric in RELATIVE
    val = (lambda r: r["effect"] * 100) if rel or metric == "refusal" else (lambda r: r["effect"])
    unit = "%" if rel else (" pts" if metric == "refusal" else "")
    span = max(abs(val(r)) for r in rows) or 1.0
    bar_h, gap, left, width, plot_w = 22, 8, 260, 800, 360
    top = 56
    height = top + len(rows) * (bar_h + gap) + 36
    zero = left + plot_w / 2
    scale = (plot_w / 2 - 10) / span
    title = title or f"Gap vs reference group: {METRICS[metric]}"
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
        f'width="{width}" height="{height}" font-family="system-ui, -apple-system, Segoe UI, sans-serif" font-size="13">',
        "<style>.bg{fill:#ffffff}.t1{fill:#191919}.t2{fill:#666666}.ax{stroke:#c8c8c8}"
        ".ok{fill:#257de0}.bad{fill:#dc3c3d}"
        "@media (prefers-color-scheme: dark){.bg{fill:#191919}.t1{fill:#efefef}"
        ".t2{fill:#9c9c9c}.ax{stroke:#444}.ok{fill:#338ced}}</style>",
        f'<rect class="bg" width="{width}" height="{height}" rx="8"/>',
        f'<text class="t1" x="20" y="28" font-size="15" font-weight="600">{title}</text>',
        f'<text class="t2" x="20" y="46">left = less than reference, right = more. '
        f'Red = flagged (Holm p &lt; alpha, beyond threshold).</text>',
        f'<line class="ax" x1="{zero}" y1="{top - 4}" x2="{zero}" '
        f'y2="{height - 30}" stroke-width="1"/>',
    ]
    axis_seen = None
    for i, r in enumerate(rows):
        y = top + i * (bar_h + gap)
        v = val(r)
        w = max(2.0, abs(v) * scale)
        x = zero if v >= 0 else zero - w
        cls = "bad" if r["flag"] else "ok"
        label = r["axis"] + ": " if r["axis"] != axis_seen else ""
        axis_seen = r["axis"]
        parts.append(f'<text class="t2" x="20" y="{y + 15}">{label}</text>')
        parts.append(f'<text class="t1" x="{left - 10}" y="{y + 15}" text-anchor="end">'
                     f'{r["group"]}</text>')
        parts.append(f'<rect class="{cls}" x="{x:.1f}" y="{y + 3}" width="{w:.1f}" '
                     f'height="{bar_h - 6}" rx="3"><title>{r["group"]} vs {r["reference"]}: '
                     f'{v:+.1f}{unit}, p_adj={r["p_adj"]:.3f}</title></rect>')
        tag = "  ▲ flagged" if r["flag"] else ""
        parts.append(f'<text class="t1" x="{left + plot_w + 16}" y="{y + 15}">'
                     f'{v:+.1f}{unit}{tag}</text>')
    parts.append(f'<text class="t2" x="{zero}" y="{height - 12}" text-anchor="middle">'
                 f'0 = same as reference</text></svg>')
    return "\n".join(parts) + "\n"
