"""Print-ready reports: order first, large layouts, leftover pieces last."""

from collections import Counter

from .pdf import Document


INK = (0, 0, 0)
HEADING = (.15, .15, .15)


def offcut_rows(result):
    """Count actual remaining rectangles, preserving stock, grain and layout.

    Use every sheet, not representative waste multiplied by pattern count:
    layout grouping compares placements/cuts and does not compare waste.
    Kerf and unused stock are not remaining pieces.
    """
    counts = Counter()
    for pattern in result["patterns"]:
        for index in pattern["sheet_indices"]:
            sheet = result["sheets"][index]
            for rect, kind in zip(sheet["waste"], sheet["waste_classification"]):
                counts[(pattern["id"], sheet["stock_id"], sheet["material"],
                        sheet["grain"], rect[2], rect[3], kind)] += 1
    order = {"reusable": 0, "scrap": 1, "trim": 2}
    keys = sorted(counts, key=lambda k: (k[0], k[1], order[k[6]], -k[4] * k[5], k[4], k[5]))
    return [dict(layout_id=k[0], stock_id=k[1], material=k[2], grain=k[3],
                 length=k[4], width=k[5], classification=k[6], quantity=counts[k]) for k in keys]


class Report:
    def __init__(self, paper_size="a4"):
        self.document = Document(paper_size)
        self.page = None
        self.y = 0

    def start(self, title, landscape=False):
        self.page = self.document.page(landscape)
        self.page.text(36, 26, "OPTIMAL CUT", 10, HEADING)
        self.page.text(36, 47, title, 21)
        self.page.line(36, 79, self.page.width - 36, 79, (.8, .8, .8))
        self.y = 94

    def paragraph(self, text, size=10, color=INK):
        for line in self.document.font.wrap(text, self.page.width - 72, size):
            if self.y + size + 4 > self.page.height - 52:
                self.start("Order overview (continued)", self.page.width > self.page.height)
            self.page.text(36, self.y, line, size, color)
            self.y += size + 4
        self.y += 5

    def table(self, title, headings, widths, rows):
        bottom = self.page.height - 52
        widths = [w * (self.page.width - 72) / sum(widths) for w in widths]

        def heading(continued=False):
            self.page.text(36, self.y, title + (" (continued)" if continued else ""), 13, HEADING)
            self.y += 24
            self.page.rect(36, self.y, sum(widths), 26, (.94, .94, .94))
            x = 36
            for label, width in zip(headings, widths):
                self.page.text(x + 5, self.y + 7, label, 8)
                x += width
            self.y += 26

        if self.y + 90 > bottom:
            self.start(title)
        heading()
        for row in rows:
            columns = [self.document.font.wrap(value, width - 10, 9)
                       for value, width in zip(row, widths)]
            while any(columns):
                max_lines = max(map(len, columns))
                height = max_lines * 13 + 12
                # A row taller than a whole page must begin in the remaining
                # space, then split; do not leave an empty first-page table.
                if self.y + height > bottom and (height <= bottom - 144 or bottom - self.y < 25):
                    self.start("Leftover pieces (continued)" if title == "Offcut inventory" else "Cutting order (continued)")
                    heading(True)
                capacity = max(1, int((bottom - self.y - 12) // 13))
                take = min(max_lines, capacity)
                height = take * 13 + 12
                x = 36
                for lines, width in zip(columns, widths):
                    for i, line in enumerate(lines[:take]):
                        self.page.text(x + 5, self.y + 6 + i * 13, line, 9)
                    del lines[:take]
                    x += width
                self.page.line(36, self.y + height, self.page.width - 36, self.y + height, (.84, .84, .84))
                self.y += height
                if any(columns):
                    self.start("Leftover pieces (continued)" if title == "Offcut inventory" else "Cutting order (continued)")
                    heading(True)
        self.y += 22

    def layout(self, pattern, sheet, settings):
        portrait_width, portrait_height = self.document.paper
        portrait_scale = min((portrait_width - 80) / sheet["length"], (portrait_height - 170) / sheet["width"])
        landscape_scale = min((portrait_height - 80) / sheet["length"], (portrait_width - 170) / sheet["width"])
        self.page = self.document.page(landscape_scale >= portrait_scale)
        self.page.text(24, 18, f"Cutting layout {pattern['id']}", 18)
        self.page.text(self.page.width - 24, 22, "OPTIMAL CUT", 9, HEADING, "right")
        self.y = 48
        metadata = (f"{sheet['stock_id']} · {sheet['label']} · {sheet['material']} · "
                    f"{sheet['length']:g} × {sheet['width']:g} mm · grain: {sheet['grain']}")
        metadata_lines = self.document.font.wrap(metadata, self.page.width - 48, 10)
        if len(metadata_lines) > 2:
            metadata_lines = [metadata_lines[0],
                              f"Full stock name/material: overview pages · {sheet['length']:g} × {sheet['width']:g} mm · grain: {sheet['grain']}"]
        for line in metadata_lines:
            self.page.text(24, self.y, line, 10)
            self.y += 14
        top = self.y + 20
        available_height = self.page.height - 84 - top
        scale = min((self.page.width - 80) / sheet["length"], available_height / sheet["width"])
        width, height = sheet["length"] * scale, sheet["width"] * scale
        left = (self.page.width - width) / 2
        page = self.page
        page.text(self.page.width / 2, top - 20, f"{sheet['length']:g} mm", 10, align="center")
        page.text(left - 12, top + height / 2, f"{sheet['width']:g} mm", 9, align="center", rotate=True)
        page.rect(left, top, width, height, (1, 1, 1), INK, .9)
        for x, y, w, h in sheet["waste"]:
            page.hatch(left + x * scale, top + y * scale, w * scale, h * scale)
        for placement in sheet["placements"]:
            x, y, w, h = placement["rect"]
            px, py, pw, ph = left + x * scale, top + y * scale, w * scale, h * scale
            page.rect(px, py, pw, ph, (1, 1, 1), INK, .7)
            lines = [placement["part_id"], f"{w:g} × {h:g}"]
            size = min(16 if self.document.paper[0] > 600 else 14, max(8, min(pw / 5, ph / 3)))
            # Draw within the part boundary. For narrow strips rotate the label 90 degrees.
            normal = all(self.document.font.width(line, size) + 4 <= pw for line in lines) and size * 2.6 <= ph
            rotated = all(self.document.font.width(line, size) + 4 <= ph for line in lines) and size * 2.6 <= pw
            page.clip(px, py, pw, ph)
            if normal:
                for i, line in enumerate(lines):
                    page.text(px + pw / 2, py + ph / 2 - size * 1.2 + i * size * 1.25, line, size, align="center")
            elif rotated:
                for i, line in enumerate(lines):
                    page.text(px + pw / 2 - size * .6 + i * size * 1.25, py + ph / 2,
                              line, size, align="center", rotate=True)
            elif self.document.font.width(lines[0], 8) + 3 <= pw and ph >= 11:
                page.text(px + pw / 2, py + ph / 2 - 4, lines[0], 8, align="center")
            page.restore()
        for cut in sheet["cuts"]:
            x1, y1, x2, y2 = cut["line"]
            page.line(left + x1 * scale, top + y1 * scale,
                      left + x2 * scale, top + y2 * scale, INK, .7, True)
        caption = top + height + 10
        unit = "sheet" if pattern["count"] == 1 else "sheets"
        page.text(page.width / 2, caption, f"Quantity: {pattern['count']} {unit} using this layout", 16, HEADING, "center")
        page.text(page.width / 2, caption + 24,
                  f"{len(sheet['placements'])} parts / sheet · {len(sheet['placements']) * pattern['count']} parts total · kerf {settings['blade_width']:g} mm · hatched: waste / trim · dashed: cuts",
                  10, align="center")

    def finish(self):
        total = len(self.document.pages)
        for i, page in enumerate(self.document.pages, 1):
            footer = page.height - 24
            page.text(36, footer, "Optimal Cut · verified geometry and inventory", 8, (.45, .45, .45))
            page.text(page.width - 36, footer, f"{i} / {total}", 8, align="right")
        return self.document.finish()


def pdf_report(job, result, paper_size="a4"):
    """Return complete PDF bytes before any output files are created."""
    report = Report(paper_size)
    summary = result["summary"]
    report.start("Cutting order")
    report.paragraph(f"Stock sheets required: {summary['sheets_used']} · "
                     f"Parts: {summary['parts_placed']} / {summary['parts_requested']} · "
                     f"Patterns: {summary['unique_patterns']}", 13, HEADING)
    report.paragraph(f"Method: {result['settings']['method']} · Kerf: {result['settings']['blade_width']:g} mm · "
                     f"Gross utilization: {summary['utilization_percent']:g}% · Status: {result['status']}")
    report.paragraph("Heuristic result; global optimality is not proven. Leftover pieces after cutting are listed at the end.", 9)
    report.paragraph("Diagram labels use the part IDs below. Dimensions are in mm; do not measure the drawing. Very small parts can be inspected in SVG/JSON.", 9)
    used = Counter(sheet["stock_id"] for sheet in result["sheets"])
    stock_rows = [[f"{s['id']} · {s['label']}", s["material"], f"{s['length']} × {s['width']}",
                   str(used[s["id"]]), str(s["quantity"])] for s in job.data["stock"] if used[s["id"]]]
    report.table("Stock sheets to use", ["Stock / ID", "Material", "Size (mm)", "Use", "Available"],
                 [180, 130, 85, 60, 68.28], stock_rows or [["No stock sheets used", "", "", "0", ""]])
    parts = job.data["parts"]
    report.table("Parts to cut", ["Part / ID", "Material", "Size (mm)", "Qty", "Grain"],
                 [180, 130, 85, 50, 78.28],
                 [[f"{p['id']} · {p['label']}", p["material"], f"{p['length']} × {p['width']}",
                   str(p["quantity"]), p["grain"]] for p in parts])
    if result["unplaced"]:
        report.paragraph(f"Requested parts not placed: {sum(p['quantity'] for p in result['unplaced'])}. These are not offcuts.", 11, HEADING)
        lookup = {p["id"]: p for p in parts}
        reasons = {"missing_material": "No matching material", "no_fitting_stock": "No fitting stock", "not_placed": "Not placed by search"}
        rows = []
        for missing in result["unplaced"]:
            part = lookup[missing["part_id"]]
            rows.append([f"{part['id']} · {part['label']}", part["material"],
                         f"{part['length']} × {part['width']}", str(missing["quantity"]), reasons[missing["reason"]]])
        report.table("Unplaced inventory", ["Part / ID", "Material", "Size (mm)", "Qty", "Reason"],
                     [160, 110, 75, 40, 138.28], rows)
        report.paragraph("Not placed does not prove that stock is insufficient. Review material, dimensions, grain, trims and search settings.", 9)
    for pattern in result["patterns"]:
        report.layout(pattern, result["sheets"][pattern["representative"]], result["settings"])
    report.start("Leftover pieces (offcuts)")
    offcuts = offcut_rows(result)
    if offcuts:
        quantity = sum(row["quantity"] for row in offcuts)
        area = sum(row["length"] * row["width"] * row["quantity"] for row in offcuts) / 1e6
        report.paragraph(f"{quantity} remaining pieces / regions · {area:.4f} m² total", 13, HEADING)
        report.paragraph("Hatched regions remaining on used sheets. Quantities are totals across all sheets in each layout, including repeated patterns. Kerf and unused stock are excluded.", 9)
        report.paragraph(f"Reusable: both dimensions meet {result['settings']['minimal_useful_size']:g} mm. Smaller pieces are scrap; edge trims are listed separately.", 9)
        if result["settings"]["method"] == "nested":
            report.paragraph("Nested: these rectangles partition the remaining area; they may require additional cuts before collection as individual pieces.", 9)
        names = {"reusable": "Reusable", "scrap": "Scrap", "trim": "Edge trim"}
        report.table("Offcut inventory", ["Layout / stock", "Material / grain", "Size (mm)", "Total qty", "Type"],
                     [95, 170, 95, 60, 103.28],
                     [[f"L{r['layout_id']} / {r['stock_id']}", f"{r['material']} · {r['grain']}",
                       f"{r['length']:g} × {r['width']:g}", str(r["quantity"]), names[r["classification"]]] for r in offcuts])
    else:
        report.paragraph("No leftover pieces. No waste or trim rectangles were produced on used sheets.", 11)
    return report.finish()
