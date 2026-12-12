"""Print-ready cutting reports: order first, large layouts, unplaced last."""

from collections import Counter

from .pdf import Document


INK = (.12, .20, .25)
TEAL = (.08, .38, .45)
PALETTE = ((.85, .91, .99), (.83, .92, .84), (1, .90, .80),
           (1, .95, .80), (.97, .81, .81), (.88, .84, .91))


class Report:
    def __init__(self, paper_size="a4"):
        self.document = Document(paper_size)
        self.page = None
        self.y = 0

    def start(self, title, landscape=False):
        self.page = self.document.page(landscape)
        self.page.text(36, 26, "OPTIMAL CUT", 10, TEAL)
        self.page.text(36, 47, title, 21)
        self.page.line(36, 79, self.page.width - 36, 79, (.76, .83, .85))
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
            self.page.text(36, self.y, title + (" (continued)" if continued else ""), 13, TEAL)
            self.y += 24
            self.page.rect(36, self.y, sum(widths), 26, (.90, .95, .96))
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
                    self.start("Unplaced parts (continued)" if title == "Unplaced inventory" else "Cutting order (continued)")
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
                self.page.line(36, self.y + height, self.page.width - 36, self.y + height, (.84, .88, .90))
                self.y += height
                if any(columns):
                    self.start("Unplaced parts (continued)" if title == "Unplaced inventory" else "Cutting order (continued)")
                    heading(True)
        self.y += 22

    def layout(self, pattern, sheet, settings):
        portrait_width, portrait_height = self.document.paper
        portrait_scale = min((portrait_width - 80) / sheet["length"], (portrait_height - 170) / sheet["width"])
        landscape_scale = min((portrait_height - 80) / sheet["length"], (portrait_width - 170) / sheet["width"])
        self.page = self.document.page(landscape_scale >= portrait_scale)
        self.page.text(24, 18, f"Cutting layout {pattern['id']}", 18)
        self.page.text(self.page.width - 24, 22, "OPTIMAL CUT", 9, TEAL, "right")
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
        page.rect(left, top, width, height, (.94, .95, .96), INK, .9)
        for placement in sheet["placements"]:
            x, y, w, h = placement["rect"]
            px, py, pw, ph = left + x * scale, top + y * scale, w * scale, h * scale
            page.rect(px, py, pw, ph, PALETTE[placement["part_index"] % len(PALETTE)], (.15, .18, .22), .7)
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
                      left + x2 * scale, top + y2 * scale, (.60, .12, .12), .7, True)
        caption = top + height + 10
        unit = "sheet" if pattern["count"] == 1 else "sheets"
        page.text(page.width / 2, caption, f"Quantity: {pattern['count']} {unit} using this layout", 16, TEAL, "center")
        page.text(page.width / 2, caption + 24,
                  f"{len(sheet['placements'])} parts / sheet · {len(sheet['placements']) * pattern['count']} parts total · kerf {settings['blade_width']:g} mm · grey: waste · dashed: cuts",
                  10, align="center")

    def finish(self):
        total = len(self.document.pages)
        for i, page in enumerate(self.document.pages, 1):
            footer = page.height - 24
            page.text(36, footer, "Optimal Cut · verified geometry and inventory", 8, (.4, .46, .5))
            page.text(page.width - 36, footer, f"{i} / {total}", 8, align="right")
        return self.document.finish()


def pdf_report(job, result, paper_size="a4"):
    """Return complete PDF bytes before any output files are created."""
    report = Report(paper_size)
    summary = result["summary"]
    report.start("Cutting order")
    report.paragraph(f"Stock sheets required: {summary['sheets_used']} · "
                     f"Parts: {summary['parts_placed']} / {summary['parts_requested']} · "
                     f"Patterns: {summary['unique_patterns']}", 13, TEAL)
    report.paragraph(f"Method: {result['settings']['method']} · Kerf: {result['settings']['blade_width']:g} mm · "
                     f"Gross utilization: {summary['utilization_percent']:g}% · Status: {result['status']}")
    report.paragraph("Heuristic result; global optimality is not proven. Unplaced parts, if any, are listed at the end.", 9)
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
    for pattern in result["patterns"]:
        report.layout(pattern, result["sheets"][pattern["representative"]], result["settings"])
    if result["unplaced"]:
        report.start("Unplaced parts")
        report.paragraph(f"{sum(p['quantity'] for p in result['unplaced'])} parts remain unplaced.", 13, TEAL)
        report.paragraph("Not placed does not prove that stock is insufficient. Review material, dimensions, grain, trims and search settings.", 9)
        lookup = {p["id"]: p for p in parts}
        reasons = {"missing_material": "No matching material", "no_fitting_stock": "No fitting stock", "not_placed": "Not placed by search"}
        rows = []
        for missing in result["unplaced"]:
            part = lookup[missing["part_id"]]
            rows.append([f"{part['id']} · {part['label']}", part["material"],
                         f"{part['length']} × {part['width']}", str(missing["quantity"]), reasons[missing["reason"]]])
        report.table("Unplaced inventory", ["Part / ID", "Material", "Size (mm)", "Qty", "Reason"],
                     [160, 110, 75, 40, 138.28], rows)
    return report.finish()
