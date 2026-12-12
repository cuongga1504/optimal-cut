"""Dependency-free SVG and standalone HTML reports; all user text is escaped."""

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


def html_report(result, svgs):
    s = result["summary"]
    sections = []
    for pattern, svg in zip(result["patterns"], svgs):
        sheet = result["sheets"][pattern["representative"]]
        rows = "".join(f'<tr><td>{escape(p["part_id"])}</td><td>{escape(p["label"])}</td>'
                       f'<td>{p["rect"][2]:g} × {p["rect"][3]:g}</td><td>{"90°" if p["rotated"] else "0°"}</td></tr>'
                       for p in sheet["placements"])
        cuts = "".join(f'<tr><td>{i + 1}</td><td>{escape(str(c["line"]))}</td><td>{c["stage"]}</td><td>{c["kerf"]:g}</td></tr>'
                       for i, c in enumerate(sheet["cuts"]))
        sections.append(f'<section><h2>Layout {pattern["id"]} · Cut {pattern["count"]} sheets</h2>'
                        f'<p>{escape(sheet["label"])} — {escape(sheet["material"])}; grain: {escape(sheet["grain"])}</p>{svg}'
                        f'<details><summary>Parts per sheet: {len(sheet["placements"])}</summary><div class="table"><table><thead><tr><th>ID</th><th>Part</th><th>Size (mm)</th><th>Rotation</th></tr></thead><tbody>{rows}</tbody></table></div></details>'
                        f'<details><summary>Cut sequence: {len(sheet["cuts"])}</summary><p>Coordinates in mm. Each line spans the current region; kerf lies on the positive-axis side. Trim margins are already excluded from the usable region.</p><div class="table"><table><thead><tr><th>Order</th><th>(x1, y1, x2, y2)</th><th>Stage</th><th>Kerf (mm)</th></tr></thead><tbody>{cuts}</tbody></table></div></details></section>')
    missing = "".join(f'<li>{escape(p["part_id"])}: {p["quantity"]} ({escape(p["reason"])})</li>' for p in result["unplaced"])
    settings = ", ".join(f"{escape(k)}={escape(str(v))}" for k, v in result["settings"].items())
    return f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Optimal Cut report</title>
<style>body{{font:16px/1.5 system-ui,sans-serif;color:#203747;background:#f3f6f8;margin:0;padding:24px}}main{{max-width:1100px;margin:auto}}h1,h2{{line-height:1.2}}section{{background:white;border:1px solid #d4dee4;border-radius:10px;padding:20px;margin:20px 0;break-inside:avoid}}svg{{display:block;width:100%;max-height:75vh}}.stats{{display:flex;flex-wrap:wrap;gap:16px}}.stats p{{padding-right:20px}}.table{{overflow:auto}}table{{border-collapse:collapse;width:100%}}td,th{{padding:8px;text-align:left;border-bottom:1px solid #e5ebef}}details{{margin-top:16px}}summary{{cursor:pointer;min-height:40px}}small{{overflow-wrap:anywhere}}@media(max-width:600px){{body{{padding:12px}}section{{padding:12px}}}}@media print{{body{{background:white}}details{{display:block}}svg{{max-height:650px}}}}</style></head>
<body><main><h1>Optimal Cut</h1><p>{escape(result["status"])} · {escape(result["settings"]["method"])} · heuristic result, global optimality not proven</p>
<div class="stats"><p>Parts placed<br><strong>{s["parts_placed"]} / {s["parts_requested"]}</strong></p><p>Sheets used<br><strong>{s["sheets_used"]} / {s["sheets_available"]}</strong></p><p>Unique patterns<br><strong>{s["unique_patterns"]}</strong></p><p>Gross utilization<br><strong>{s["utilization_percent"]}%</strong></p></div>
<p>Useful area: {s["useful_area_mm2"] / 1e6:.4f} m²; waste (including trim): {s["waste_area_mm2"] / 1e6:.4f} m²; kerf loss: {s["kerf_area_mm2"] / 1e6:.4f} m².</p>
<p>Geometry and inventory validation: passed.</p><small>{settings}</small>
{('<section><h2>Unplaced parts</h2><ul>' + missing + '</ul><p>Not placed does not prove no feasible solution exists.</p></section>') if missing else ''}
{''.join(sections)}<footer><small>{escape(result["engine"])} · Job SHA-256: {result["input_sha256"]}</small></footer></main></body></html>'''
