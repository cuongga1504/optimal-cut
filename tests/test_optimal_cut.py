"""Behavioral, geometry, tamper, CLI and standalone distribution tests."""

import copy
import csv
import json
import random
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
import zipfile
import zlib
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL / "scripts"))

from optimal_cut_engine.model import InputError, load_job, ticks
from optimal_cut_engine.report import svg_for
from optimal_cut_engine.pdf_report import offcut_rows, pdf_report
from optimal_cut_engine.result import build_result, validate_result
from optimal_cut_engine.search import optimize


def sample(method="guillotine", batch=True):
    return {"units": "mm",
            "parts": [{"id": "P1", "label": "Cánh, tủ <test>", "length": 50, "width": 50,
                       "quantity": 4, "grain": "none", "material": "MDF"}],
            "stock": [{"id": "S1", "length": 100, "width": 100, "quantity": 4,
                       "grain": "none", "material": "MDF", "trim_top": 0,
                       "trim_left": 0, "trim_bottom": 0, "trim_right": 0}],
            "settings": {"method": method, "blade_width": 0, "minimize_patterns": batch,
                         "optimization_level": 1, "random_seed": 17}}


def solve(data):
    job = load_job(data)
    result = build_result(job, optimize(job), 0)
    checked = validate_result(job, result)
    if not checked["valid"]:
        raise AssertionError(checked)
    return job, result


def cli(*arguments, cwd=None):
    process = subprocess.run([sys.executable, str(SKILL / "scripts" / "optimal_cut.py"), *map(str, arguments)],
                             cwd=cwd, capture_output=True, text=True, encoding="utf-8", timeout=120)
    return process, json.loads(process.stdout)


def pdf_page_texts(document):
    """Read the PDF's Unicode text mapping and page content without dependencies."""
    objects = {int(number): value for number, value in
               re.findall(rb"(\d+) 0 obj\n(.*?)\nendobj", document, re.S)}

    def stream(value):
        raw = value.split(b"stream\n", 1)[1].rsplit(b"\nendstream", 1)[0]
        return zlib.decompress(raw)

    font = next(value for value in objects.values() if b"/Subtype /Type0" in value)
    cmap = stream(objects[int(re.search(rb"/ToUnicode (\d+) 0 R", font)[1])])
    mapping = {int(a, 16): bytes.fromhex(b.decode("ascii")).decode("utf-16-be")
               for a, b in re.findall(rb"<([0-9A-F]{4})> <([0-9A-F]+)>", cmap)}
    pages = []
    for value in objects.values():
        if not re.search(rb"/Type /Page\s", value):
            continue
        content = stream(objects[int(re.search(rb"/Contents (\d+) 0 R", value)[1])])
        lines = []
        for encoded in re.findall(rb"<([0-9A-F]*)> Tj", content):
            lines.append("".join(mapping[int(encoded[i:i+4], 16)] for i in range(0, len(encoded), 4)))
        pages.append("\n".join(lines))
    return pages


class InputTests(unittest.TestCase):
    def test_each_required_field_is_missing_error(self):
        for group, fields in (("parts", ("length", "width", "quantity", "grain", "material")),
                              ("stock", ("length", "width", "quantity", "grain", "material", "trim_top", "trim_left", "trim_bottom", "trim_right")),
                              ("settings", ("method", "blade_width"))):
            for field in fields:
                with self.subTest(group=group, field=field):
                    data = sample()
                    target = data[group] if group == "settings" else data[group][0]
                    del target[field]
                    with self.assertRaises(InputError) as failure:
                        load_job(data)
                    expected = f"$.{group}.{field}" if group == "settings" else f"$.{group}[0].{field}"
                    self.assertTrue(any(e["path"] == expected and e["code"] == "missing" for e in failure.exception.errors))

    def test_null_blank_and_unknown_values_do_not_default(self):
        for value in (None, "", " ", False, 0, -1, 1.5):
            data = sample()
            data["parts"][0]["quantity"] = value
            with self.subTest(value=value), self.assertRaises(InputError):
                load_job(data)
        for key, value in (("holes", 1), ("canRotate", True)):
            data = sample()
            data["parts"][0][key] = value
            with self.assertRaises(InputError):
                load_job(data)
        for value in (float("nan"), float("inf"), True, -0.01):
            data = sample()
            data["settings"]["blade_width"] = value
            with self.subTest(value=value), self.assertRaises(InputError):
                load_job(data)

    def test_explicit_zero_and_half_up_rounding(self):
        job = load_job(sample())
        self.assertEqual(job.kerf, 0)
        self.assertEqual(job.stock[0].usable.area, 1_000_000)
        self.assertEqual(ticks(3.25), 33)
        data = sample()
        data["settings"]["blade_width"] = 3.25
        self.assertEqual(load_job(data).settings["blade_width"], 3.3)

    def test_invalid_trim_units_and_duplicate_ids(self):
        for change in (lambda d: d.update(units="inch"),
                       lambda d: d["stock"][0].update(trim_left=100),
                       lambda d: d["parts"].append(dict(d["parts"][0]))):
            data = sample()
            change(data)
            with self.assertRaises(InputError):
                load_job(data)


class PackingTests(unittest.TestCase):
    def test_four_squares_exact_fit_all_methods(self):
        for method, batch in (("guillotine", True), ("guillotine", False), ("nested", False), ("multi-stages", False)):
            with self.subTest(method=method, batch=batch):
                _, result = solve(sample(method, batch))
                self.assertEqual(result["status"], "complete")
                self.assertEqual(result["summary"]["sheets_used"], 1)
                self.assertEqual(result["summary"]["utilization_percent"], 100)
                self.assertEqual(result["summary"]["kerf_area_mm2"], 0)

    def test_fractional_kerf_reduces_capacity(self):
        for method in ("guillotine", "nested", "multi-stages"):
            data = sample(method, False)
            data["settings"]["blade_width"] = 3.2
            _, result = solve(data)
            self.assertEqual(result["summary"]["sheets_used"], 4)
            self.assertEqual(result["summary"]["parts_placed"], 4)

    def test_grain_is_checked_per_stock(self):
        for method in ("guillotine", "nested", "multi-stages"):
            data = sample(method, False)
            data["parts"][0].update(length=80, width=30, grain="length", quantity=2)
            data["stock"][0].update(length=30, width=80, grain="width", quantity=1)
            second = dict(data["stock"][0], id="S2", length=80, width=30, grain="length")
            data["stock"].append(second)
            _, result = solve(data)
            self.assertEqual(result["summary"]["parts_placed"], 2)
            self.assertEqual([p["rotated"] for s in result["sheets"] for p in s["placements"]], [True, False])
            data["parts"][0]["grain"] = "fixed"
            _, result = solve(data)
            self.assertEqual(result["summary"]["parts_placed"], 1)

    def test_material_groups_retain_global_instance_identity(self):
        data = sample()
        data["parts"][0]["quantity"] = 2
        data["parts"] += [dict(data["parts"][0], id="P2", material=" steel "),
                           dict(data["parts"][0], id="P3", material="missing")]
        data["stock"].append(dict(data["stock"][0], id="S2", material="STEEL"))
        _, result = solve(data)
        self.assertEqual(result["status"], "partial")
        self.assertEqual(result["summary"]["parts_placed"], 4)
        self.assertEqual(result["unplaced"], [{"part_id": "P3", "quantity": 2, "reason": "missing_material"}])

    def test_small_stock_does_not_hide_later_fitting_stock(self):
        data = sample()
        data["stock"].insert(0, dict(data["stock"][0], id="too-small", length=10, width=10, quantity=1))
        _, result = solve(data)
        self.assertEqual(result["status"], "complete")
        self.assertEqual(result["sheets"][0]["stock_id"], "S1")

    def test_stock_limits_and_oversize_parts(self):
        data = sample()
        data["stock"][0]["quantity"] = 1
        data["parts"][0]["quantity"] = 5
        _, result = solve(data)
        self.assertEqual(result["summary"]["parts_placed"], 4)
        self.assertEqual(result["unplaced"][0]["reason"], "not_placed")
        data["parts"][0].update(length=101, width=101)
        _, result = solve(data)
        self.assertEqual(result["summary"]["sheets_used"], 0)
        self.assertEqual(result["unplaced"][0]["reason"], "no_fitting_stock")

    def test_trim_bounds_and_stage_directions(self):
        for direction in ("horizontal", "vertical"):
            data = sample("multi-stages", False)
            data["parts"][0].update(length=30, width=20, quantity=6)
            data["stock"][0].update(trim_top=3, trim_left=2, trim_bottom=4, trim_right=5)
            data["settings"].update(blade_width=2.5, first_direction=direction, only_same_height=True)
            _, result = solve(data)
            self.assertEqual(result["status"], "complete")
            first_axis = "y" if direction == "horizontal" else "x"
            self.assertTrue(all(n["axis"] == first_axis for s in result["sheets"] for n in s["tree"]
                                if n["kind"] == "cut" and n["stage"] == 1))

    def test_seeded_search_is_reproducible(self):
        data = sample("nested", False)
        data["parts"].append(dict(data["parts"][0], id="P2", length=60, width=20, quantity=3))
        first = solve(data)[1]
        self.assertEqual(first, solve(data)[1])

    def test_mdf_588_matches_sdk_inventory_and_pattern_counts(self):
        data = json.loads((SKILL / "assets/examples/mdf-588.json").read_text(encoding="utf-8"))
        _, result = solve(data)
        self.assertEqual((result["summary"]["parts_placed"], result["summary"]["sheets_used"],
                          result["summary"]["unique_patterns"]), (588, 49, 1))
        self.assertAlmostEqual(result["summary"]["utilization_percent"], 91.70, places=2)

    def test_randomized_jobs_preserve_invariants(self):
        rng = random.Random(27)
        for method in ("guillotine", "nested", "multi-stages"):
            for case in range(8):
                with self.subTest(method=method, case=case):
                    data = sample(method, case % 2 == 0)
                    data["settings"].update(blade_width=rng.choice([0, 0.1, 2.3, 4.5]),
                                            first_direction=rng.choice(["horizontal", "vertical"]))
                    data["parts"] = [dict(data["parts"][0], id=f"P{i}", length=rng.randrange(10, 100),
                                          width=rng.randrange(10, 100), quantity=rng.randrange(1, 5),
                                          grain=rng.choice(["none", "fixed", "length", "width"])) for i in range(3)]
                    data["stock"][0].update(grain=rng.choice(["none", "length", "width"]), trim_left=2, trim_top=3)
                    solve(data)


class ValidationTests(unittest.TestCase):
    def setUp(self):
        self.job, self.result = solve(sample())

    def test_tampering_is_rejected(self):
        changes = [lambda r: r["sheets"][0]["placements"][0]["rect"].__setitem__(0, 60),
                   lambda r: r["sheets"][0]["placements"].append(copy.deepcopy(r["sheets"][0]["placements"][0])),
                   lambda r: r["sheets"].append(copy.deepcopy(r["sheets"][0])),
                   lambda r: r["summary"].update(parts_placed=100),
                   lambda r: r["patterns"][0].update(count=7),
                   lambda r: r["sheets"][0]["cuts"].clear(),
                   lambda r: r["sheets"][0]["tree"][0].update(children=[0]),
                   lambda r: r.update(input_sha256="different"),
                   lambda r: r.update(optimality_proven=True),
                   lambda r: r["sheets"][0].update(material="other")]
        for change in changes:
            with self.subTest(change=change):
                result = copy.deepcopy(self.result)
                change(result)
                self.assertFalse(validate_result(self.job, result)["valid"])

    def test_wrong_grain_and_off_grid_are_rejected(self):
        data = sample()
        data["parts"][0].update(length=80, width=30, quantity=1, grain="fixed")
        job, result = solve(data)
        result["sheets"][0]["placements"][0]["rotated"] = True
        self.assertFalse(validate_result(job, result)["valid"])
        result["sheets"][0]["placements"][0]["rect"][0] = .01
        self.assertFalse(validate_result(job, result)["valid"])

    def test_report_escapes_names_and_svg_is_well_formed(self):
        svg = svg_for(self.result["sheets"][0], 1, 1)
        ET.fromstring(svg)
        report = pdf_report(self.job, self.result)
        self.assertIn("&lt;test&gt;", svg)
        self.assertTrue(report.startswith(b"%PDF-1.7"))
        self.assertNotIn(b"/JavaScript", report)
        pages = pdf_page_texts(report)
        self.assertIn("Cánh, tủ <test>", pages[0])
        self.assertIn("Stock sheets required: 1", pages[0])
        self.assertIn("Parts to cut", pages[0])
        self.assertEqual(len(pages), 3)
        self.assertIn("Cutting layout 1", pages[1])
        self.assertIn("Quantity: 1 sheet using this layout", pages[1])

    def test_pdf_unplaced_is_in_overview_and_offcuts_are_last(self):
        data = sample()
        data["stock"][0]["quantity"] = 1
        data["parts"][0]["quantity"] = 5
        data["parts"].append(dict(data["parts"][0], id="P2", material="Other material"))
        job, result = solve(data)
        pages = pdf_page_texts(pdf_report(job, result))
        self.assertIn("Parts to cut", pages[0])
        self.assertIn("Cutting layout 1", pages[1])
        self.assertIn("Unplaced inventory", pages[0])
        self.assertIn("Other material", pages[0])
        self.assertIn("No matching material", pages[0])
        self.assertIn("Not placed by search", pages[0])
        self.assertIn("Leftover pieces", pages[-1])
        self.assertNotIn("Other material", pages[-1])

    def test_pdf_all_unplaced_does_not_create_an_empty_layout(self):
        data = sample()
        data["parts"][0]["length"] = 200
        job, result = solve(data)
        pages = pdf_page_texts(pdf_report(job, result))
        self.assertEqual(len(pages), 2)
        self.assertIn("Stock sheets required: 0", pages[0])
        self.assertIn("No fitting stock", pages[0])
        self.assertIn("No leftover pieces", pages[-1])
        self.assertFalse(any("Cutting layout" in page for page in pages))

    def test_pdf_long_tables_and_cells_paginate_without_losing_rows(self):
        data = sample()
        data["parts"] = [dict(data["parts"][0], id=f"P{i}", quantity=1,
                              label="Ván " + "rất dài " * (160 if i == 0 else 2)) for i in range(40)]
        job = load_job(data)
        result = build_result(job, [], 0)
        document = pdf_report(job, result)
        pages = pdf_page_texts(document)
        self.assertGreater(len(pages), 5)
        self.assertIn("P0 · Ván", pages[0])
        joined = "\n".join(pages)
        for i in range(40):
            self.assertIn(f"P{i} · Ván", joined)
        self.assertTrue(pages[-1].startswith("OPTIMAL CUT\nLeftover"))

    def test_pdf_nfc_and_unsupported_scripts_remain_visible(self):
        data = sample()
        data["parts"][0]["label"] = "Va\u0301n \u6728"
        job, result = solve(data)
        pages = pdf_page_texts(pdf_report(job, result))
        self.assertIn("Ván [U+6728]", pages[0])

    def test_pdf_a3_print_size_and_repeated_pattern_quantities(self):
        data = sample()
        data["parts"][0]["quantity"] = 8
        job, result = solve(data)
        report = pdf_report(job, result, "a3")
        pages = pdf_page_texts(report)
        self.assertIn(b"/MediaBox [0 0 841.89 1190.55]", report)
        self.assertIn("Stock sheets required: 2", pages[0])
        self.assertIn("Quantity: 2 sheets using this layout", pages[1])

    def test_pdf_and_svg_use_white_parts_and_hatched_waste(self):
        data = sample()
        data["parts"][0]["quantity"] = 1
        data["stock"][0].update(quantity=1, trim_top=2, trim_left=2)
        job, result = solve(data)
        sheet = result["sheets"][0]
        self.assertTrue(sheet["waste"])
        svg = ET.fromstring(svg_for(sheet, 1, 1))
        ns = {"s": "http://www.w3.org/2000/svg"}
        blocks = svg.findall("s:g/s:rect", ns)
        self.assertTrue(all(block.attrib["fill"] == "#fff" for block in blocks))
        waste = [r for r in svg.findall("s:rect", ns) if r.attrib.get("fill", "").startswith("url(")]
        self.assertEqual(len(waste), len(sheet["waste"]))
        self.assertIsNotNone(svg.find("s:defs/s:pattern/s:path", ns))
        document = pdf_report(job, result)
        pages = pdf_page_texts(document)
        self.assertIn("hatched: waste / trim", pages[1])
        contents = []
        for raw in re.findall(rb"stream\n(.*?)\nendstream", document, re.S):
            decoded = zlib.decompress(raw)
            if b"BT /F1" not in decoded:
                continue
            contents.append(decoded)
            for red, green, blue in re.findall(rb"([\d.]+) ([\d.]+) ([\d.]+) (?:rg|RG)", decoded):
                self.assertEqual(float(red), float(green))
                self.assertEqual(float(green), float(blue))
        diagram = contents[1]
        self.assertEqual(diagram.count(b" re W n"), len(sheet["placements"]) + len(sheet["waste"]))
        self.assertIn(b"1 1 1 rg", diagram)

    def test_offcuts_count_repeats_trim_and_scrap_without_unused_stock_or_kerf(self):
        data = sample()
        data["parts"][0].update(length=80, width=50, quantity=2)
        data["stock"][0].update(quantity=3, trim_top=2, trim_left=2)
        data["settings"]["minimal_useful_size"] = 20
        job, result = solve(data)
        rows = offcut_rows(result)
        self.assertEqual(result["summary"]["sheets_used"], 2)
        self.assertEqual({r["classification"] for r in rows}, {"reusable", "scrap", "trim"})
        self.assertTrue(all(r["quantity"] % 2 == 0 for r in rows))
        self.assertEqual(sum(r["quantity"] for r in rows), sum(len(s["waste"]) for s in result["sheets"]))
        self.assertAlmostEqual(sum(r["length"] * r["width"] * r["quantity"] for r in rows),
                               result["summary"]["waste_area_mm2"], places=2)
        pages = pdf_page_texts(pdf_report(job, result))
        self.assertIn("Offcut inventory", pages[-1])
        self.assertIn("Reusable", pages[-1])
        self.assertIn("Edge trim", pages[-1])
        self.assertNotIn("Unplaced inventory", pages[-1])

    def test_offcut_inventory_reads_every_sheet_not_only_representative(self):
        data = sample("nested", False)
        data["parts"][0].update(length=80, width=80, quantity=2)
        job, result = solve(data)
        self.assertEqual(len(result["patterns"]), 1)
        sheet = result["sheets"][1]
        x, y, w, h = sheet["waste"][0]
        kind = sheet["waste_classification"][0]
        sheet["waste"][0:1] = [[x, y, w, h / 2], [x, y + h / 2, w, h / 2]]
        sheet["waste_classification"][0:1] = [kind, kind]
        # Alternate partition fixture tests report aggregation, not packer validation.
        rows = offcut_rows(result)
        self.assertEqual(sum(r["quantity"] for r in rows), sum(len(s["waste"]) for s in result["sheets"]))
        self.assertAlmostEqual(sum(r["length"] * r["width"] * r["quantity"] for r in rows),
                               result["summary"]["waste_area_mm2"], places=2)
        self.assertIn("may require additional cuts", "\n".join(pdf_page_texts(pdf_report(job, result))))

    def test_offcut_appendix_paginates_with_remaining_piece_rows(self):
        data = sample("nested", False)
        data["parts"][0]["quantity"] = 1
        job, result = solve(data)
        sheet = result["sheets"][0]
        x, y, w, h = sheet["waste"][0]
        heights = [i / 10 for i in range(1, 26)]
        heights.append(round(h - sum(heights), 1))
        self.assertGreater(heights[-1], 0)
        pieces = []
        for height in heights:
            pieces.append([x, y, w, height])
            y = round(y + height, 1)
        kind = sheet["waste_classification"][0]
        sheet["waste"][0:1] = pieces
        sheet["waste_classification"][0:1] = [kind] * len(pieces)
        # Many small remainder regions exercise the report's pagination directly.
        pages = pdf_page_texts(pdf_report(job, result))
        self.assertTrue(pages[-1].startswith("OPTIMAL CUT\nLeftover pieces (continued)"))
        self.assertIn("Offcut inventory (continued)", pages[-1])


class CliTests(unittest.TestCase):
    def test_malformed_json_csv_and_invalid_result_have_structured_errors(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            for text in ('{"units":"mm","units":"inch"}', '{"blade_width":NaN}', '{bad json'):
                (folder / "bad.json").write_text(text, encoding="utf-8")
                process, message = cli("optimize", "--input", folder / "bad.json", "--output", folder / "out")
                self.assertEqual(process.returncode, 2)
                self.assertEqual(message["status"], "invalid_input")
                self.assertFalse((folder / "out").exists())
            (folder / "bad.csv").write_text('length,width\n50,50,extra\n', encoding="utf-8")
            examples = SKILL / "assets/examples"
            process, _ = cli("optimize", "--parts-csv", folder / "bad.csv", "--stock-csv", examples / "stock.csv",
                             "--settings", examples / "settings.json", "--output", folder / "out")
            self.assertEqual(process.returncode, 2)
            (folder / "bad-result.json").write_text('{}', encoding="utf-8")
            process, message = cli("validate", "--input", examples / "job.json", "--result", folder / "bad-result.json")
            self.assertEqual(process.returncode, 3)
            self.assertFalse(message["valid"])

    def test_missing_input_gate_leaves_no_output(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            data = sample()
            del data["stock"][0]["trim_right"]
            (folder / "job.json").write_text(json.dumps(data), encoding="utf-8")
            process, message = cli("optimize", "--input", folder / "job.json", "--output", folder / "out")
            self.assertEqual(process.returncode, 2)
            self.assertEqual(message["errors"][0]["path"], "$.stock[0].trim_right")
            self.assertFalse((folder / "out").exists())

    def test_json_csv_and_independent_validation(self):
        examples = SKILL / "assets/examples"
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            p, _ = cli("optimize", "--input", examples / "job.json", "--output", folder / "json", cwd=folder)
            self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
            p, _ = cli("optimize", "--parts-csv", examples / "parts.csv", "--stock-csv", examples / "stock.csv",
                       "--settings", examples / "settings.json", "--output", folder / "csv", cwd=folder)
            self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
            first = json.loads((folder / "json/result.json").read_text(encoding="utf-8"))
            second = json.loads((folder / "csv/result.json").read_text(encoding="utf-8"))
            first.pop("elapsed_ms"); second.pop("elapsed_ms")
            self.assertEqual(first, second)
            p, message = cli("validate", "--input", folder / "csv/job.json", "--result", folder / "csv/result.json")
            self.assertEqual(p.returncode, 0)
            self.assertTrue(message["valid"])
            p, _ = cli("optimize", "--input", examples / "job.json", "--output", folder / "json")
            self.assertEqual(p.returncode, 2)

    def test_csv_quoting_and_unicode(self):
        data = sample()
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            for group in ("parts", "stock"):
                with (folder / f"{group}.csv").open("w", encoding="utf-8-sig", newline="") as stream:
                    writer = csv.DictWriter(stream, fieldnames=list(data[group][0]))
                    writer.writeheader(); writer.writerows(data[group])
            (folder / "settings.json").write_text(json.dumps({"units": "mm", "settings": data["settings"]}), encoding="utf-8")
            p, _ = cli("optimize", "--parts-csv", folder / "parts.csv", "--stock-csv", folder / "stock.csv",
                       "--settings", folder / "settings.json", "--output", folder / "out")
            self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
            result = json.loads((folder / "out/result.json").read_text(encoding="utf-8"))
            self.assertEqual(result["sheets"][0]["placements"][0]["label"], data["parts"][0]["label"])

    def test_zip_is_reproducible_and_runs_without_site_packages_or_checkout(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            for filename in ("first.zip", "second.zip"):
                subprocess.run([sys.executable, str(SKILL / "scripts/package_skill.py"), "--output", str(folder / filename)],
                               cwd=folder, capture_output=True, check=True, timeout=30)
            self.assertEqual((folder / "first.zip").read_bytes(), (folder / "second.zip").read_bytes())
            with zipfile.ZipFile(folder / "first.zip") as archive:
                self.assertFalse(any("__pycache__" in name or name.endswith(".pyc") for name in archive.namelist()))
                archive.extractall(folder / "unpacked")
            destination = folder / "unpacked/optimal-cut"
            process = subprocess.run([sys.executable, "-S", str(destination / "scripts/optimal_cut.py"), "optimize",
                                      "--input", str(destination / "assets/examples/job.json"),
                                      "--output", str(folder / "result")], cwd=folder, capture_output=True,
                                     text=True, encoding="utf-8", timeout=120)
            self.assertEqual(process.returncode, 0, process.stdout + process.stderr)
            self.assertTrue((folder / "result/report.pdf").read_bytes().startswith(b"%PDF-"))
            self.assertFalse((folder / "result/report.html").exists())
            self.assertTrue((destination / "assets/fonts/OFL.txt").is_file())


if __name__ == "__main__":
    unittest.main()
