"""Input contract and exact 0.1 mm geometry. No mandatory field is defaulted."""

import csv
import json
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path


class InputError(ValueError):
    def __init__(self, errors):
        self.errors = errors
        super().__init__("; ".join(f"{e['path']}: {e['message']}" for e in errors))


def ticks(value):
    """Only decimal half-up rounding happens here; geometry uses integers."""
    number = Decimal(str(value))
    if not number.is_finite():
        raise ValueError("must be finite")
    return int((number * 10).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def mm(value):
    return value / 10


@dataclass(frozen=True, slots=True)
class Rect:
    x: int
    y: int
    w: int
    h: int

    @property
    def right(self):
        return self.x + self.w

    @property
    def bottom(self):
        return self.y + self.h

    @property
    def area(self):
        return self.w * self.h

    def contains(self, other):
        return (self.x <= other.x and self.y <= other.y
                and self.right >= other.right and self.bottom >= other.bottom)

    def overlaps(self, other):
        return (self.x < other.right and self.right > other.x
                and self.y < other.bottom and self.bottom > other.y)

    def json(self):
        return [mm(v) for v in (self.x, self.y, self.w, self.h)]


@dataclass(frozen=True, slots=True)
class Part:
    index: int
    row: int
    instance: int
    id: str
    label: str
    length: int
    width: int
    grain: str
    material: str
    priority: int

    @property
    def area(self):
        return self.length * self.width


@dataclass(frozen=True, slots=True)
class Stock:
    index: int
    row: int
    instance: int
    id: str
    label: str
    length: int
    width: int
    grain: str
    material: str
    top: int
    left: int
    bottom: int
    right: int

    @property
    def usable(self):
        return Rect(self.left, self.top, self.length - self.left - self.right,
                    self.width - self.top - self.bottom)


@dataclass(slots=True)
class Job:
    data: dict
    parts: list
    stock: list

    @property
    def settings(self):
        return self.data["settings"]

    @property
    def kerf(self):
        return ticks(self.settings["blade_width"])


def material_key(value):
    return value.strip().casefold()


def orientations(part, stock, policy="free", preferred=False):
    """Rotation is relative to ORIGINAL input dimensions and evaluated per sheet."""
    if material_key(part.material) != material_key(stock.material):
        return []
    if part.grain == "fixed":
        allowed = [False]
    elif part.grain == "none":
        allowed = [False, True] if part.length != part.width else [False]
        if policy == "locked":
            allowed = [False]
        elif policy == "normalized":
            allowed = [part.length < part.width]
    else:
        # A stock with no grain imposes no alignment; keep the part's own axis.
        allowed = [False] if stock.grain == "none" else [part.grain != stock.grain]
    allowed.sort(key=lambda rotated: rotated != preferred)
    return [(part.width if r else part.length, part.length if r else part.width, r)
            for r in allowed]


def read_json(path):
    def unique_keys(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"Duplicate JSON field: {key}")
            result[key] = value
        return result

    try:
        return json.loads(Path(path).read_text(encoding="utf-8-sig"),
                          object_pairs_hook=unique_keys,
                          parse_constant=lambda v: (_ for _ in ()).throw(ValueError(f"invalid number {v}")))
    except (OSError, UnicodeError, ValueError) as exc:
        raise InputError([{"path": str(path), "code": "read_error", "message": str(exc)}]) from exc


def read_csv(path):
    try:
        with Path(path).open(encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream)
            if reader.fieldnames is None or len(reader.fieldnames) != len(set(reader.fieldnames)):
                raise ValueError("CSV requires unique column names")
            rows = list(reader)
            if any(None in row or any(v is None for v in row.values()) for row in rows):
                raise ValueError("CSV row has a different column count from the header")
            return rows
    except (OSError, UnicodeError, ValueError, csv.Error) as exc:
        raise InputError([{"path": str(path), "code": "read_error", "message": str(exc)}]) from exc


def load_job(data):
    errors = []

    def error(path, message, code="invalid"):
        errors.append({"path": path, "code": code, "message": message})

    def required(row, field, path):
        value = row.get(field)
        if value is None or (isinstance(value, str) and not value.strip()):
            error(f"{path}.{field}", "Required; ask the user for this value.", "missing")
            return None
        return value

    def integer(value, path, minimum=0):
        try:
            if isinstance(value, bool):
                raise ValueError()
            number = Decimal(str(value))
            if not number.is_finite() or number != number.to_integral_value() or number < minimum:
                raise ValueError()
            return int(number)
        except (InvalidOperation, ValueError, TypeError):
            error(path, f"Expected an integer >= {minimum}.")
            return 0

    if not isinstance(data, dict):
        raise InputError([{"path": "$", "code": "invalid", "message": "Expected a JSON object."}])
    if required(data, "units", "$") not in (None, "mm"):
        error("$.units", "Only mm is accepted; ask about units, then convert explicitly.")
    normalized = {"units": "mm"}
    part_required = ("length", "width", "quantity", "grain", "material")
    stock_required = part_required + ("trim_top", "trim_left", "trim_bottom", "trim_right")
    for group, fields in (("parts", part_required), ("stock", stock_required)):
        rows = required(data, group, "$")
        if not isinstance(rows, list) or not rows:
            if rows is not None:
                error(f"$.{group}", "Expected a nonempty list.")
            normalized[group] = []
            continue
        normalized[group] = []
        ids = set()
        for i, row in enumerate(rows):
            path = f"$.{group}[{i}]"
            if not isinstance(row, dict):
                error(path, "Expected an object.")
                continue
            clean = {}
            for field in fields:
                value = required(row, field, path)
                if value is None:
                    continue
                if field in ("length", "width", "quantity") or field.startswith("trim_"):
                    clean[field] = integer(value, f"{path}.{field}", 0 if field.startswith("trim_") else 1)
                elif not isinstance(value, str):
                    error(f"{path}.{field}", "Expected a string.")
                else:
                    clean[field] = value.strip() if field == "grain" else value
            grains = ("none", "length", "width", "fixed") if group == "parts" else ("none", "length", "width")
            if "grain" in clean and clean["grain"] not in grains:
                error(f"{path}.grain", f"Expected one of {', '.join(grains)}.")
            identity = row.get("id", f"{group}-{i + 1}")
            if not isinstance(identity, str) or not identity.strip() or identity in ids:
                error(f"{path}.id", "Expected a unique nonempty string within this list.")
                identity = f"invalid-{i}"
            ids.add(identity)
            clean["id"] = identity
            clean["label"] = row.get("label", identity)
            if not isinstance(clean["label"], str):
                error(f"{path}.label", "Expected a string.")
            if group == "parts":
                clean["priority"] = integer(row.get("priority", 0), f"{path}.priority")
            allowed = set(fields) | {"id", "label"} | ({"priority"} if group == "parts" else set())
            for field in set(row) - allowed:
                error(f"{path}.{field}", "Unknown/unsupported field; do not silently ignore constraints.")
            if group == "stock" and all(f in clean for f in fields):
                if clean["trim_left"] + clean["trim_right"] >= clean["length"]:
                    error(path, "Left + right trim must leave positive usable length.")
                if clean["trim_top"] + clean["trim_bottom"] >= clean["width"]:
                    error(path, "Top + bottom trim must leave positive usable width.")
            normalized[group].append(clean)
    settings = required(data, "settings", "$")
    if not isinstance(settings, dict):
        if settings is not None:
            error("$.settings", "Expected an object.")
        settings = {}
    method = required(settings, "method", "$.settings")
    if method is not None and method not in ("guillotine", "nested", "multi-stages"):
        error("$.settings.method", "Expected guillotine, nested, or multi-stages.")
    blade = required(settings, "blade_width", "$.settings")
    kerf = 0
    if blade is not None:
        try:
            if isinstance(blade, bool) or Decimal(str(blade)) < 0:
                raise ValueError()
            kerf = ticks(blade)
        except (InvalidOperation, ValueError, TypeError):
            error("$.settings.blade_width", "Expected a finite nonnegative number in mm.")
    level = integer(settings.get("optimization_level", 50), "$.settings.optimization_level", 1)
    if level > 100:
        error("$.settings.optimization_level", "Must be between 1 and 100.")
    seed = integer(settings.get("random_seed", 1), "$.settings.random_seed")
    minimal = integer(settings.get("minimal_useful_size", 0), "$.settings.minimal_useful_size")
    tolerance = integer(settings.get("height_tolerance", 0), "$.settings.height_tolerance")
    batch = settings.get("minimize_patterns", True)
    same = settings.get("only_same_height", False)
    for field, value in (("minimize_patterns", batch), ("only_same_height", same)):
        if type(value) is not bool:
            error(f"$.settings.{field}", "Expected a JSON boolean.")
    direction = settings.get("first_direction", "horizontal")
    if direction not in ("horizontal", "vertical"):
        error("$.settings.first_direction", "Expected horizontal or vertical.")
    effective = dict(method=method, blade_width=mm(kerf), optimization_level=level,
                     random_seed=seed, minimize_patterns=batch, minimal_useful_size=minimal,
                     first_direction=direction, only_same_height=same, height_tolerance=tolerance)
    for field in set(settings) - set(effective):
        error(f"$.settings.{field}", "Unknown/unsupported setting.")
    for field in set(data) - {"parts", "stock", "settings", "units"}:
        error(f"$.{field}", "Unknown/unsupported field.")
    if errors:
        raise InputError(errors)
    normalized["settings"] = effective
    parts, stock = [], []
    for row, spec in enumerate(normalized["parts"]):
        for instance in range(1, spec["quantity"] + 1):
            parts.append(Part(len(parts), row, instance, spec["id"], spec["label"],
                              spec["length"] * 10, spec["width"] * 10,
                              spec["grain"], spec["material"], spec["priority"]))
    for row, spec in enumerate(normalized["stock"]):
        for instance in range(1, spec["quantity"] + 1):
            stock.append(Stock(len(stock), row, instance, spec["id"], spec["label"],
                               spec["length"] * 10, spec["width"] * 10, spec["grain"], spec["material"],
                               *(spec[f"trim_{side}"] * 10 for side in ("top", "left", "bottom", "right"))))
    return Job(normalized, parts, stock)
