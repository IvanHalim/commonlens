"""Optional rich notebook output with a plain-text fallback for offline CI."""

from __future__ import annotations

from html import escape


def show_table(headers: list, rows: list):
    html = (
        "<table><thead><tr>" + "".join(f"<th>{escape(str(h))}</th>" for h in headers) + "</tr></thead><tbody>"
    )
    for row in rows:
        html += "<tr>" + "".join(f"<td>{escape(str(v))}</td>" for v in row) + "</tr>"
    html += "</tbody></table>"
    try:
        from IPython.display import HTML, display
    except ImportError:
        print(" | ".join(map(str, headers)))
        for row in rows:
            print(" | ".join(map(str, row)))
    else:
        display(HTML(html))


def show_bars(values: dict[str, float], title: str, maximum: float = 1.0):
    """Small SVG for exact experiment values, with zero-based axes."""
    width, height = 720, 85 + len(values) * 44
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" role="img" aria-label="{escape(title, quote=True)}">',
        f'<rect width="{width}" height="{height}" rx="12" fill="#f7f6f0"/>',
        f'<text x="20" y="29" font-family="sans-serif" font-size="16" fill="#223b33">{escape(title)}</text>',
    ]
    for index, (label, value) in enumerate(values.items()):
        y = 60 + index * 44
        scaled = min(1.0, max(0.0, value / maximum)) * 390
        parts.extend(
            [
                f'<text x="20" y="{y + 14}" font-family="sans-serif" font-size="12" fill="#223b33">{escape(label)}</text>',
                f'<rect x="220" y="{y}" width="390" height="20" rx="3" fill="#e3e8dc"/>',
                f'<rect x="220" y="{y}" width="{scaled:.2f}" height="20" rx="3" fill="#315d4b"/>',
                f'<text x="630" y="{y + 14}" font-family="sans-serif" font-size="12" fill="#223b33">{value:.3f}</text>',
            ]
        )
    parts.append(
        f'<text x="220" y="{height - 12}" font-family="sans-serif" font-size="10" fill="#66736b">0</text>'
    )
    parts.append(
        f'<text x="600" y="{height - 12}" font-family="sans-serif" font-size="10" fill="#66736b">{maximum:g}</text></svg>'
    )
    try:
        from IPython.display import SVG, display
    except ImportError:
        print(title, values)
    else:
        display(SVG("".join(parts)))
