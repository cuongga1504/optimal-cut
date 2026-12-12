"""JSON output and independent inventory, geometry, kerf, and cut-tree audit."""

import hashlib
import json
import math
from collections import Counter
from decimal import Decimal

from . import __version__
from .model import Rect, material_key, mm, orientations


def job_digest(job):
    canonical = json.dumps(job.data, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def trim_waste(stock):
    u = stock.usable
    return [r for r in (Rect(0, 0, stock.length, stock.top),
                        Rect(0, stock.width - stock.bottom, stock.length, stock.bottom),
                        Rect(0, stock.top, stock.left, u.h),
                        Rect(stock.length - stock.right, stock.top, stock.right, u.h)) if r.area > 0]


def classify_waste(rects, stock, minimum):
    return ["trim" if not stock.usable.contains(r) else
            "reusable" if min(r.w, r.h) >= minimum * 10 else "scrap" for r in rects]


def cut_from_node(node, node_id):
    x, y, w, h = node["rect"]
    at = node["at"]
    line = [at, y, at, y + h] if node["axis"] == "x" else [x, at, x + w, at]
    return {"node": node_id, "line": [round(v, 1) for v in line],
            "kerf": node["kerf"], "stage": node["stage"]}


def summary_for(job, sheets):
    useful = sum(p["rect"][2] * p["rect"][3] for s in sheets for p in s["placements"])
    gross = sum(job.stock[s["stock_index"]].length * job.stock[s["stock_index"]].width / 100 for s in sheets)
    waste = sum(r[2] * r[3] for s in sheets for r in s["waste"])
    return {
        "parts_requested": len(job.parts),
        "parts_placed": sum(len(s["placements"]) for s in sheets),
        "sheets_available": len(job.stock), "sheets_used": len(sheets),
        "useful_area_mm2": round(useful, 2), "waste_area_mm2": round(waste, 2),
        "kerf_area_mm2": round(gross - useful - waste, 2),
        "gross_area_mm2": round(gross, 2),
        "utilization_percent": round(100 * useful / gross, 2) if gross else 0,
        "cut_length_mm": round(sum(abs(c["line"][2] - c["line"][0]) + abs(c["line"][3] - c["line"][1])
                                   for s in sheets for c in s["cuts"]), 1),
    }


def unplaced_for(job, sheets):
    placed = {p["part_index"] for s in sheets for p in s["placements"]}
    rows = []
    for row, spec in enumerate(job.data["parts"]):
        missing = [p for p in job.parts if p.row == row and p.index not in placed]
        if not missing:
            continue
        part = missing[0]
        matching = [s for s in job.stock if material_key(s.material) == material_key(part.material)]
        if not matching:
            reason = "missing_material"
        elif not any(w <= s.usable.w and h <= s.usable.h for s in matching
                     for w, h, _ in orientations(part, s)):
            reason = "no_fitting_stock"
        else:
            reason = "not_placed"  # Search failure does not prove inventory is insufficient.
        rows.append({"part_id": spec["id"], "quantity": len(missing), "reason": reason})
    return rows


def group_patterns(sheets):
    patterns, keys = [], {}
    for index, sheet in enumerate(sheets):
        # Include part IDs/labels: an operator must not repeat the wrong labeled kit.
        key = json.dumps([sheet["stock_id"],
                          sorted([p["part_id"], p["rect"], p["rotated"]] for p in sheet["placements"]),
                          sheet["cuts"]], sort_keys=True)
        if key not in keys:
            keys[key] = len(patterns)
            patterns.append({"id": len(patterns) + 1, "representative": index, "sheet_indices": [], "count": 0})
        pattern = patterns[keys[key]]
        pattern["sheet_indices"].append(index)
        pattern["count"] += 1
    return patterns


def build_result(job, layouts, elapsed_ms):
    sheets = []
    for layout in layouts:
        s = layout.stock
        nodes = []
        for node in layout.nodes:
            converted = {k: v for k, v in node.items() if k != "rect"}
            converted["rect"] = node["rect"].json()
            if node["kind"] == "cut":
                converted["at"] = mm(node["at"])
                converted["kerf"] = mm(node["kerf"])
            nodes.append(converted)
        sheet = {"stock_index": s.index, "stock_id": s.id, "stock_instance": s.instance,
                 "label": s.label, "material": s.material, "grain": s.grain,
                 "length": mm(s.length), "width": mm(s.width), "usable": s.usable.json(),
                 "placements": [{"part_index": p.part.index, "part_id": p.part.id,
                                 "part_instance": p.part.instance, "label": p.part.label,
                                 "rect": p.rect.json(), "rotated": p.rotated, "node": p.node}
                                for p in layout.placements],
                 "tree": nodes,
                 "cuts": [cut_from_node(node, i) for i, node in enumerate(nodes) if node["kind"] == "cut"],
                 "waste": [r.json() for r in layout.wastes + trim_waste(s)]}
        sheet["waste_classification"] = classify_waste(layout.wastes + trim_waste(s), s, job.settings["minimal_useful_size"])
        sheets.append(sheet)
    summary = summary_for(job, sheets)
    patterns = group_patterns(sheets)
    summary["unique_patterns"] = len(patterns)
    return {"schema_version": 1, "engine": f"optimal-cut/{__version__}", "units": "mm",
            "input_sha256": job_digest(job), "settings": job.settings,
            "status": "complete" if summary["parts_placed"] == len(job.parts) else "partial",
            "optimality_proven": False, "elapsed_ms": round(elapsed_ms, 3),
            "summary": summary, "sheets": sheets, "patterns": patterns,
            "unplaced": unplaced_for(job, sheets)}


def grid(value):
    if isinstance(value, bool):
        raise ValueError("a boolean is not a coordinate")
    number = Decimal(str(value)) * 10
    if not number.is_finite() or number != number.to_integral_value():
        raise ValueError("coordinates must be finite multiples of 0.1 mm")
    return int(number)


def rectangle(values):
    if not isinstance(values, list) or len(values) != 4:
        raise ValueError("rectangle must have [x, y, length, width]")
    result = Rect(*(grid(v) for v in values))
    if result.w <= 0 or result.h <= 0:
        raise ValueError("rectangle must have positive dimensions")
    return result


def separated(a, b, kerf):
    return (a.right + kerf <= b.x or b.right + kerf <= a.x
            or a.bottom + kerf <= b.y or b.bottom + kerf <= a.y)


def validate_result(job, result):
    """Do not invoke a packer here; independently reconstruct every constraint."""
    errors = []

    def check(condition, path, message):
        if not condition:
            errors.append({"path": path, "message": message})

    try:
        check(result["schema_version"] == 1 and result["units"] == "mm", "$", "Unknown result schema/units.")
        check(result["input_sha256"] == job_digest(job), "$.input_sha256", "Result belongs to a different job.")
        check(result["settings"] == job.settings, "$.settings", "Effective settings differ from input.")
        check(result["optimality_proven"] is False, "$.optimality_proven", "Heuristic output cannot claim proven optimality.")
        seen_parts, seen_stock = set(), set()
        for si, sheet in enumerate(result["sheets"]):
            path = f"$.sheets[{si}]"
            stock_index = sheet["stock_index"]
            if type(stock_index) is not int or not 0 <= stock_index < len(job.stock):
                raise ValueError(f"{path}: invalid stock index")
            s = job.stock[stock_index]
            check(stock_index not in seen_stock, path, "Stock instance used more than once.")
            seen_stock.add(stock_index)
            check((sheet["stock_id"], sheet["stock_instance"], sheet["label"], sheet["material"], sheet["grain"])
                  == (s.id, s.instance, s.label, s.material, s.grain), path, "Stock metadata changed.")
            check(grid(sheet["length"]) == s.length and grid(sheet["width"]) == s.width, path, "Sheet dimensions changed.")
            check(rectangle(sheet["usable"]) == s.usable, path, "Trim bounds changed.")
            placed_rects, placement_nodes = [], {}
            check(bool(sheet["placements"]), path, "Empty sheets must not consume stock.")
            for pi, p in enumerate(sheet["placements"]):
                pp = f"{path}.placements[{pi}]"
                index = p["part_index"]
                if type(index) is not int or not 0 <= index < len(job.parts):
                    raise ValueError(f"{pp}: invalid part index")
                part = job.parts[index]
                check(index not in seen_parts, pp, "Part instance placed more than once.")
                seen_parts.add(index)
                check((p["part_id"], p["part_instance"], p["label"]) == (part.id, part.instance, part.label), pp, "Part identity changed.")
                r = rectangle(p["rect"])
                check(type(p["rotated"]) is bool, pp, "Rotation must be boolean.")
                check((r.w, r.h, p["rotated"]) in orientations(part, s), pp, "Invalid dimensions, grain, rotation, or material.")
                check(s.usable.contains(r), pp, "Part exceeds usable trim bounds.")
                check(all(separated(r, other, job.kerf) for other in placed_rects), pp, "Parts overlap or lack kerf clearance.")
                placed_rects.append(r)
                if p["node"] is not None:
                    check(p["node"] not in placement_nodes, pp, "Two parts share a tree leaf.")
                    placement_nodes[p["node"]] = (index, r)
            waste_rects = [rectangle(r) for r in sheet["waste"]]
            check(sheet["waste_classification"] == classify_waste(waste_rects, s, job.settings["minimal_useful_size"]),
                  path, "Waste classification differs from the requested threshold.")
            raw = Rect(0, 0, s.length, s.width)
            accepted = []
            for r in waste_rects:
                check(raw.contains(r), path, "Waste exceeds stock bounds.")
                check(not any(r.overlaps(other) for other in accepted + placed_rects), path, "Waste overlaps another waste or a part.")
                accepted.append(r)
            if job.settings["method"] != "nested":
                nodes = sheet["tree"]
                check(bool(nodes) and rectangle(nodes[0]["rect"]) == s.usable, path, "Missing/incorrect cut-tree root.")
                parents, leaves, expected_cuts, expected_waste = Counter(), set(), [], trim_waste(s)
                for ni, node in enumerate(nodes):
                    r = rectangle(node["rect"])
                    check(s.usable.contains(r), path, "Cut-tree node outside usable region.")
                    kind = node["kind"]
                    if kind == "part":
                        check(placement_nodes.get(ni) == (node["part"], r), path, "Part leaf does not match a placement.")
                        leaves.add(ni)
                    elif kind == "waste":
                        expected_waste.append(r)
                    elif kind == "cut":
                        axis, at, kerf = node["axis"], grid(node["at"]), grid(node["kerf"])
                        check(axis in ("x", "y"), path, "Invalid cut axis.")
                        start, end = (r.x, r.right) if axis == "x" else (r.y, r.bottom)
                        check(start < at < end and kerf == min(job.kerf, end - at), path, "Cut position or kerf is invalid.")
                        check(type(node["stage"]) is int and node["stage"] >= 1, path, "Invalid cut stage.")
                        if job.settings["method"] == "multi-stages":
                            horizontal = job.settings["first_direction"] == "horizontal"
                            expected_axis = ("y" if horizontal else "x") if node["stage"] in (1, 3) else ("x" if horizontal else "y")
                            check(node["stage"] in (1, 2, 3) and axis == expected_axis, path, "Cut violates the multi-stage direction.")
                            if node["stage"] == 3 and job.settings["only_same_height"]:
                                check(end - at <= job.settings["height_tolerance"] * 10, path, "Strip exceeds height tolerance.")
                        first = Rect(r.x, r.y, at - r.x, r.h) if axis == "x" else Rect(r.x, r.y, r.w, at - r.y)
                        second = (Rect(at + kerf, r.y, end - at - kerf, r.h) if axis == "x"
                                  else Rect(r.x, at + kerf, r.w, end - at - kerf))
                        expected = [first] + ([second] if second.area > 0 else [])
                        children = node["children"]
                        check(len(children) == len(expected), path, "Partition is missing a child.")
                        for child, region in zip(children, expected):
                            if type(child) is not int or not ni < child < len(nodes):
                                raise ValueError(f"{path}: invalid/cyclic cut-tree child")
                            parents[child] += 1
                            check(rectangle(nodes[child]["rect"]) == region, path, "A cut must span its complete parent region.")
                        expected_cuts.append(cut_from_node(node, ni))
                    else:
                        check(False, path, "Invalid cut-tree node type.")
                check(all(parents[i] == 1 for i in range(1, len(nodes))), path, "Disconnected or shared cut-tree node.")
                check(leaves == set(placement_nodes), path, "Placement not represented by exactly one tree leaf.")
                check(sheet["cuts"] == expected_cuts, path, "Cut list differs from partition tree.")
                check(Counter(waste_rects) == Counter(expected_waste), path, "Waste differs from partition tree.")
            else:
                check(not sheet["tree"] and not sheet["cuts"] and not placement_nodes, path, "Nesting must not claim a guillotine tree.")
                # Independently subtract kerf-expanded parts from the usable sheet.
                from .packing import subtract_disjoint
                expected = [s.usable]
                for r in placed_rects:
                    occupied = Rect(r.x, r.y, min(r.w + job.kerf, s.usable.right - r.x), min(r.h + job.kerf, s.usable.bottom - r.y))
                    expected = [fragment for region in expected for fragment in subtract_disjoint(region, occupied)]
                check(Counter(waste_rects) == Counter(expected + trim_waste(s)), path, "Nesting waste accounting is incorrect.")
        expected_summary = summary_for(job, result["sheets"])
        patterns = group_patterns(result["sheets"])
        expected_summary["unique_patterns"] = len(patterns)
        check(result["patterns"] == patterns, "$.patterns", "Pattern counts/memberships are incorrect.")
        check(result["unplaced"] == unplaced_for(job, result["sheets"]), "$.unplaced", "Unplaced inventory is incorrect.")
        check(result["status"] == ("complete" if len(seen_parts) == len(job.parts) else "partial"), "$.status", "Completion status is incorrect.")
        check(set(result["summary"]) == set(expected_summary), "$.summary", "Unexpected/missing summary fields.")
        for key, expected in expected_summary.items():
            actual = result["summary"].get(key)
            check(type(actual) in (int, float) and math.isfinite(actual)
                  and math.isclose(actual, expected, rel_tol=0, abs_tol=1e-6), f"$.summary.{key}", "Summary does not match geometry/inventory.")
    except (KeyError, TypeError, ValueError, IndexError, ArithmeticError, AttributeError) as exc:
        errors.append({"path": "$", "message": f"Malformed result: {exc}"})
    return {"valid": not errors, "errors": errors}
