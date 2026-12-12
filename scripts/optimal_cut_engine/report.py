"""Dependency-free SVG layouts; all user text is escaped."""

from html import escape


def svg_for(sheet, pattern_id, repeats):
    length, width = sheet["length"], sheet["width"]
    margin = max(length, width) * .045 + 10
    font = max(length / 85, width / 45, 5)
    palette = ("#dae8fc", "#d5e8d4", "#ffe6cc", "#fff2cc", "#f8cecc", "#e1d5e7")
    hatch = f"waste-{pattern_id}"
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{-margin} {-margin} {length + 2 * margin} {width + 2 * margin}" role="img" aria-labelledby="title-{pattern_id}">',
           f'<title id="title-{pattern_id}">Layout {pattern_id}: {escape(sheet["label"])}; repeat {repeats} sheets</title>',
           f'<defs><pattern id="{hatch}" width="{font}" height="{font}" patternUnits="userSpaceOnUse"><path d="M0 {font} L{font} 0" stroke="#c4a25c" stroke-width="1"/></pattern></defs>',
           f'<rect width="{length}" height="{width}" fill="#fff" stroke="#203747" stroke-width="{font / 12}"/>']
    for x, y, w, h in sheet["waste"]:
        out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="url(#{hatch})"/>')
    for p in sheet["placements"]:
        x, y, w, h = p["rect"]
        text = escape(f'{p["label"]} ({w:g} × {h:g} mm)')
        fill = palette[p["part_index"] % len(palette)]
        out.append(f'<g><title>{text}; rotated={p["rotated"]}</title><rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{fill}" stroke="#577082" stroke-width="{font / 20}"/>')
        label_size = min(font, w / max(3, len(p["label"]) * .6), h / 3)
        out.append(f'<text x="{x + w / 2}" y="{y + h / 2}" font-family="sans-serif" font-size="{label_size}" text-anchor="middle">{escape(p["label"])}</text></g>')
    for cut in sheet["cuts"]:
        x1, y1, x2, y2 = cut["line"]
        out.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="#b13939" stroke-width="{max(font / 20, .5)}" stroke-dasharray="{font / 3} {font / 4}"/>')
    out.append(f'<text x="{length / 2}" y="{-margin / 3}" text-anchor="middle" font-family="sans-serif" font-size="{font}">{length:g} × {width:g} mm</text></svg>')
    return "\n".join(out)
