"""Small vector PDF writer with an embedded, Unicode-mapped TrueType font.

Only the bundled Noto Sans font is read; no system fonts, browser or packages
are required. Text and drawing coordinates use points from the top-left.
"""

import struct
import unicodedata
import zlib
from pathlib import Path


class Font:
    def __init__(self):
        self.data = (Path(__file__).resolve().parents[2] / "assets/fonts/NotoSans-Regular.ttf").read_bytes()
        self.tables = {}
        for i in range(self.u16(4)):
            tag, _, offset, _ = struct.unpack_from(">4sIII", self.data, 12 + i * 16)
            self.tables[tag.decode("ascii")] = offset
        self.units = self.u16(self.tables["head"] + 18)
        self.metric_count = self.u16(self.tables["hhea"] + 34)
        self.cmap = {}
        base = self.tables["cmap"]
        # The supplied font uses a BMP format-4 cmap. Prefer Microsoft's Unicode map.
        for i in range(self.u16(base + 2)):
            platform, encoding, offset = struct.unpack_from(">HHI", self.data, base + 4 + i * 8)
            start = base + offset
            if platform == 3 and encoding == 1 and self.u16(start) == 4:
                count = self.u16(start + 6) // 2
                ends = start + 14
                starts = ends + count * 2 + 2
                deltas = starts + count * 2
                ranges = deltas + count * 2
                for j in range(count):
                    for code in range(self.u16(starts + j * 2), self.u16(ends + j * 2) + 1):
                        delta = self.u16(deltas + j * 2)
                        offset = self.u16(ranges + j * 2)
                        glyph = self.u16(ranges + j * 2 + offset + (code - self.u16(starts + j * 2)) * 2) if offset else code
                        glyph = (glyph + delta) & 0xffff if glyph else 0
                        if glyph:
                            self.cmap[code] = glyph
                break
        if not self.cmap:
            raise OSError("Bundled PDF font has no supported Unicode cmap.")
        self.characters = {}

    def u16(self, offset):
        return struct.unpack_from(">H", self.data, offset)[0]

    def clean(self, value):
        text = unicodedata.normalize("NFC", str(value))
        # Unsupported scripts remain visible as code-point notation, never blank glyphs.
        return "".join(" " if unicodedata.category(c).startswith("C") else
                       c if ord(c) in self.cmap else f"[U+{ord(c):04X}]" for c in text)

    def advance(self, c):
        glyph = self.cmap[ord(c)]
        return self.u16(self.tables["hmtx"] + min(glyph, self.metric_count - 1) * 4) / self.units

    def width(self, text, size):
        return sum(self.advance(c) for c in self.clean(text)) * size

    def encode(self, text):
        codes = []
        for c in self.clean(text):
            if c not in self.characters:
                self.characters[c] = len(self.characters) + 1
            codes.append(f"{self.characters[c]:04X}")
        return "".join(codes)

    def wrap(self, value, width, size):
        lines, line = [], ""
        for word in self.clean(value).split():
            candidate = (line + " " + word).strip()
            if self.width(candidate, size) <= width:
                line = candidate
                continue
            if line:
                lines.append(line)
            line = ""
            for c in word:
                if line and self.width(line + c, size) > width:
                    lines.append(line)
                    line = ""
                line += c
        return lines + [line] if line or not lines else lines


class Page:
    def __init__(self, font, width, height):
        self.font, self.width, self.height = font, width, height
        self.commands = []

    def text(self, x, y, text, size=10, color=(0, 0, 0), align="left", rotate=False):
        value = self.font.clean(text)
        width = self.font.width(value, size)
        if align == "center":
            if rotate:
                y += width / 2
            else:
                x -= width / 2
        elif align == "right":
            if rotate:
                y += width
            else:
                x -= width
        matrix = f"0 1 -1 0 {x:.3f} {self.height-y:.3f}" if rotate else f"1 0 0 1 {x:.3f} {self.height-y-size:.3f}"
        self.commands.append(f"BT /F1 {size:.3f} Tf {' '.join(map(str, color))} rg {matrix} Tm <{self.font.encode(value)}> Tj ET")

    def rect(self, x, y, width, height, fill=None, stroke=None, line_width=.5):
        commands = ["q", f"{line_width:.3f} w"]
        if fill is not None:
            commands.append(" ".join(map(str, fill)) + " rg")
        if stroke is not None:
            commands.append(" ".join(map(str, stroke)) + " RG")
        commands.append(f"{x:.3f} {self.height-y-height:.3f} {width:.3f} {height:.3f} re " +
                        ("B" if fill is not None and stroke is not None else "f" if fill is not None else "S"))
        self.commands.append("\n".join(commands + ["Q"]))

    def line(self, x1, y1, x2, y2, color=(.3, .3, .3), width=.5, dashed=False):
        dash = "[3 2] 0 d" if dashed else "[] 0 d"
        self.commands.append(f"q {' '.join(map(str, color))} RG {width} w {dash} {x1:.3f} {self.height-y1:.3f} m {x2:.3f} {self.height-y2:.3f} l S Q")

    def clip(self, x, y, width, height):
        self.commands.append(f"q {x:.3f} {self.height-y-height:.3f} {width:.3f} {height:.3f} re W n")

    def restore(self):
        self.commands.append("Q")

    def hatch(self, x, y, width, height, spacing=7):
        """Diagonal waste marks at a fixed printed spacing, clipped to the region."""
        self.clip(x, y, width, height)
        for i in range(int((width + height) / spacing) + 2):
            offset = -height + i * spacing
            self.line(x + offset, y + height, x + offset + height, y,
                      (.55, .55, .55), .45)
        self.restore()


class Document:
    def __init__(self, paper_size="a4"):
        self.font = Font()
        self.pages = []
        self.paper = {"a4": (595.28, 841.89), "a3": (841.89, 1190.55)}[paper_size]

    def page(self, landscape=False):
        page = Page(self.font, *(self.paper[::-1] if landscape else self.paper))
        self.pages.append(page)
        return page

    def finish(self):
        objects = [b"", b""]  # Catalog and page tree, completed after page creation.

        def add(data):
            objects.append(data.encode("ascii") if isinstance(data, str) else data)
            return len(objects)

        def stream(data, extra=""):
            compressed = zlib.compress(data)
            return add(f"<< /Length {len(compressed)} /Filter /FlateDecode {extra} >>\nstream\n".encode("ascii") + compressed + b"\nendstream")

        font = self.font
        program = stream(font.data, f"/Length1 {len(font.data)}")
        head, hhea = font.tables["head"], font.tables["hhea"]
        bbox = [round(v * 1000 / font.units) for v in struct.unpack_from(">hhhh", font.data, head + 36)]
        ascent, descent = struct.unpack_from(">hh", font.data, hhea + 4)
        descriptor = add(f"<< /Type /FontDescriptor /FontName /NotoSans /Flags 32 /FontBBox [{' '.join(map(str, bbox))}] /ItalicAngle 0 /Ascent {ascent*1000/font.units:.1f} /Descent {descent*1000/font.units:.1f} /CapHeight 714 /StemV 80 /FontFile2 {program} 0 R >>")
        mapping = b"\0\0" + b"".join(struct.pack(">H", font.cmap[ord(c)]) for c in font.characters)
        gids = stream(mapping)
        widths = " ".join(str(round(font.advance(c) * 1000)) for c in font.characters)
        descendant = add(f"<< /Type /Font /Subtype /CIDFontType2 /BaseFont /NotoSans /CIDSystemInfo << /Registry (Adobe) /Ordering (Identity) /Supplement 0 >> /FontDescriptor {descriptor} 0 R /CIDToGIDMap {gids} 0 R /W [1 [{widths}]] >>")
        cmap = ["/CIDInit /ProcSet findresource begin", "12 dict begin", "begincmap",
                "/CIDSystemInfo << /Registry (Adobe) /Ordering (UCS) /Supplement 0 >> def",
                "/CMapName /OptimalCutUnicode def", "/CMapType 2 def",
                "1 begincodespacerange", "<0000> <FFFF>", "endcodespacerange"]
        characters = list(font.characters.items())
        for offset in range(0, len(characters), 100):
            chunk = characters[offset:offset+100]
            cmap.append(f"{len(chunk)} beginbfchar")
            cmap.extend(f"<{cid:04X}> <{c.encode('utf-16-be').hex().upper()}>" for c, cid in chunk)
            cmap.append("endbfchar")
        cmap += ["endcmap", "CMapName currentdict /CMap defineresource pop", "end", "end"]
        unicode_map = stream("\n".join(cmap).encode("ascii"))
        font_id = add(f"<< /Type /Font /Subtype /Type0 /BaseFont /NotoSans /Encoding /Identity-H /DescendantFonts [{descendant} 0 R] /ToUnicode {unicode_map} 0 R >>")
        page_ids = []
        for page in self.pages:
            content = stream("\n".join(page.commands).encode("ascii"))
            page_ids.append(add(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {page.width} {page.height}] /Resources << /Font << /F1 {font_id} 0 R >> >> /Contents {content} 0 R >>"))
        objects[0] = b"<< /Type /Catalog /Pages 2 0 R >>"
        objects[1] = f"<< /Type /Pages /Kids [{' '.join(str(p) + ' 0 R' for p in page_ids)}] /Count {len(page_ids)} >>".encode("ascii")
        output = bytearray(b"%PDF-1.7\n%\xe2\xe3\xcf\xd3\n")
        offsets = [0]
        for number, obj in enumerate(objects, 1):
            offsets.append(len(output))
            output.extend(f"{number} 0 obj\n".encode("ascii") + obj + b"\nendobj\n")
        xref = len(output)
        output.extend(f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode("ascii"))
        for offset in offsets[1:]:
            output.extend(f"{offset:010} 00000 n \n".encode("ascii"))
        output.extend(f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode("ascii"))
        return bytes(output)
