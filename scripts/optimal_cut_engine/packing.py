"""BSSF/BAF/BLSF, MaxRects nesting, and strip packing on integer geometry.

Guillotine regions never merge across a cut: every produced placement has an
executable partition-tree witness. This deliberately avoids the SDK's free-region
merges, which can lose the provenance needed to certify a cutting sequence.
"""

from dataclasses import dataclass, field

from .model import Rect, orientations


@dataclass(slots=True)
class Gene:
    order: tuple
    rotated: tuple
    splits: tuple
    heuristic: int = 0


@dataclass(slots=True)
class Placement:
    part: object
    rect: Rect
    rotated: bool
    node: int | None = None


@dataclass(slots=True)
class Layout:
    stock: object
    placements: list = field(default_factory=list)
    nodes: list = field(default_factory=list)
    nested_waste: list = field(default_factory=list)

    def __post_init__(self):
        self.nodes.append({"rect": self.stock.usable, "kind": "waste"})

    def split(self, node_id, axis, at, kerf, stage):
        node = self.nodes[node_id]
        r = node["rect"]
        start, end = (r.x, r.right) if axis == "x" else (r.y, r.bottom)
        if at == end:
            return node_id, None
        assert node["kind"] == "waste" and start < at < end
        loss = min(kerf, end - at)
        first = Rect(r.x, r.y, at - r.x, r.h) if axis == "x" else Rect(r.x, r.y, r.w, at - r.y)
        second = (Rect(at + loss, r.y, end - at - loss, r.h) if axis == "x"
                  else Rect(r.x, at + loss, r.w, end - at - loss))
        children = [len(self.nodes)]
        self.nodes.append({"rect": first, "kind": "waste"})
        remainder = None
        if second.area > 0:
            remainder = len(self.nodes)
            children.append(remainder)
            self.nodes.append({"rect": second, "kind": "waste"})
        node.update(kind="cut", axis=axis, at=at, kerf=loss, stage=stage, children=children)
        return children[0], remainder

    def isolate(self, node_id, part, w, h, rotated, kerf, horizontal, stage=1):
        r = self.nodes[node_id]["rect"]
        if horizontal:
            band, bottom = self.split(node_id, "y", r.y + h, kerf, stage)
            piece, right = self.split(band, "x", r.x + w, kerf, stage + 1)
        else:
            band, right = self.split(node_id, "x", r.x + w, kerf, stage)
            piece, bottom = self.split(band, "y", r.y + h, kerf, stage + 1)
        self.nodes[piece].update(kind="part", part=part.index)
        self.placements.append(Placement(part, Rect(r.x, r.y, w, h), rotated, piece))
        return [n for n in (right, bottom) if n is not None]

    @property
    def useful_area(self):
        return sum(p.rect.area for p in self.placements)

    @property
    def cut_count(self):
        return sum(n["kind"] == "cut" for n in self.nodes)

    @property
    def wastes(self):
        return self.nested_waste if not self.nodes else [n["rect"] for n in self.nodes if n["kind"] == "waste"]


def fit_score(rect, w, h, rotated, preferred, heuristic):
    short, long = sorted((rect.w - w, rect.h - h))
    aligned = -5 if short == 0 else 0  # SDK's -0.5 mm alignment bonus.
    bias = -1 if rotated == preferred else 0
    if heuristic == 1:
        return (rect.area - w * h + aligned * 1000, short * 2 + bias)
    if heuristic == 2:
        return (long + aligned, short * 2 + bias)
    return (short + aligned, long * 2 + bias)


def split_horizontal(rect, w, h, kerf, mode, strip_mode):
    if strip_mode:
        return strip_mode == 1
    if mode == 0:
        return rect.w - w <= rect.h - h
    if mode == 1:
        return rect.w - w > rect.h - h
    rw, rh = max(0, rect.w - w - kerf), max(0, rect.h - h - kerf)
    return max(rw * h, rect.w * rh) >= max(w * rh, rw * rect.h)


def guillotine_sheet(parts, stock, gene, kerf, policy="free", strip_mode=0):
    layout = Layout(stock)
    free = [0]
    failed = set()
    for idx in gene.order:
        part = parts[idx]
        spec = (part.length, part.width, part.grain, part.material, policy)
        if spec in failed:
            continue
        options = orientations(part, stock, policy, gene.rotated[idx])
        best = None
        # Heuristic 3 prefers original orientation, rotating only if necessary.
        for pass_number in range(2 if gene.heuristic == 3 else 1):
            for position, node_id in enumerate(free):
                r = layout.nodes[node_id]["rect"]
                for w, h, rotated in options:
                    if gene.heuristic == 3 and rotated != bool(pass_number) and len(options) > 1:
                        continue
                    if w <= r.w and h <= r.h:
                        score = fit_score(r, w, h, rotated, gene.rotated[idx], gene.heuristic)
                        if best is None or score < best[0]:
                            best = (score, position, node_id, w, h, rotated)
            if best is not None:
                break
        if best is None:
            failed.add(spec)
            continue
        _, position, node_id, w, h, rotated = best
        r = layout.nodes[node_id]["rect"]
        free[position] = free[-1]
        free.pop()
        horizontal = split_horizontal(r, w, h, kerf, gene.splits[idx], strip_mode)
        free.extend(layout.isolate(node_id, part, w, h, rotated, kerf, horizontal))
    return layout


def subtract_maximal(free, used):
    result = []
    for r in free:
        if not r.overlaps(used):
            result.append(r)
            continue
        if r.x < used.x < r.right:
            result.append(Rect(r.x, r.y, used.x - r.x, r.h))
        if r.x < used.right < r.right:
            result.append(Rect(used.right, r.y, r.right - used.right, r.h))
        if r.y < used.y < r.bottom:
            result.append(Rect(r.x, r.y, r.w, used.y - r.y))
        if r.y < used.bottom < r.bottom:
            result.append(Rect(r.x, used.bottom, r.w, r.bottom - used.bottom))
    return prune(result)


def prune(rects):
    unique = list(dict.fromkeys(rects))
    return [r for i, r in enumerate(unique) if not any(i != j and other.contains(r)
            for j, other in enumerate(unique))]


def subtract_disjoint(r, used):
    if not r.overlaps(used):
        return [r]
    left, top = max(r.x, used.x), max(r.y, used.y)
    right, bottom = min(r.right, used.right), min(r.bottom, used.bottom)
    return [v for v in (Rect(r.x, r.y, r.w, top - r.y),
                        Rect(r.x, bottom, r.w, r.bottom - bottom),
                        Rect(r.x, top, left - r.x, bottom - top),
                        Rect(right, top, r.right - right, bottom - top)) if v.area > 0]


def nesting_sheet(parts, stock, gene, kerf, policy="free"):
    layout = Layout(stock)
    layout.nodes = []
    free = [stock.usable]
    for idx in gene.order:
        part = parts[idx]
        best = None
        for r in free:
            for w, h, rotated in orientations(part, stock, policy, gene.rotated[idx]):
                if w <= r.w and h <= r.h:
                    score = fit_score(r, w, h, rotated, gene.rotated[idx], gene.heuristic)
                    if best is None or score < best[0]:
                        best = (score, r, w, h, rotated)
        if best is not None:
            _, r, w, h, rotated = best
            layout.placements.append(Placement(part, Rect(r.x, r.y, w, h), rotated))
            used = Rect(r.x, r.y, min(w + kerf, stock.usable.right - r.x),
                        min(h + kerf, stock.usable.bottom - r.y))
            free = subtract_maximal(free, used)
    # MaxRects regions overlap. Compute an independent disjoint waste partition.
    waste = [stock.usable]
    for p in layout.placements:
        r = p.rect
        used = Rect(r.x, r.y, min(r.w + kerf, stock.usable.right - r.x),
                    min(r.h + kerf, stock.usable.bottom - r.y))
        waste = [fragment for r in waste for fragment in subtract_disjoint(r, used)]
    layout.nested_waste = waste
    return layout


def multistage_sheet(parts, stock, gene, kerf, settings, policy="free"):
    layout = Layout(stock)
    horizontal = settings["first_direction"] == "horizontal"
    strips = []  # Each strip tail is a real unsplit region in the cutting tree.
    remaining = 0
    for idx in gene.order:
        part = parts[idx]
        best = None
        options = orientations(part, stock, policy, gene.rotated[idx])
        for s, tail in enumerate(strips):
            if tail is None:
                continue
            r = layout.nodes[tail]["rect"]
            for w, h, rotated in options:
                diff = r.h - h if horizontal else r.w - w
                if w <= r.w and h <= r.h and (not settings["only_same_height"]
                        or diff <= settings["height_tolerance"] * 10):
                    score = (diff, rotated != gene.rotated[idx])
                    if best is None or score < best[0]:
                        best = (score, s, tail, w, h, rotated)
        if best is None and remaining is not None:
            r = layout.nodes[remaining]["rect"]
            for w, h, rotated in options:
                if w <= r.w and h <= r.h:
                    axis, at = ("y", r.y + h) if horizontal else ("x", r.x + w)
                    band, remaining = layout.split(remaining, axis, at, kerf, 1)
                    strips.append(band)
                    best = ((0, False), len(strips) - 1, band, w, h, rotated)
                    break
        if best is not None:
            _, s, tail, w, h, rotated = best
            r = layout.nodes[tail]["rect"]
            # Crosscut the band, then trim an undersize piece within its column.
            axis, at = ("x", r.x + w) if horizontal else ("y", r.y + h)
            column, strips[s] = layout.split(tail, axis, at, kerf, 2)
            axis, at = ("y", r.y + h) if horizontal else ("x", r.x + w)
            leaf, _ = layout.split(column, axis, at, kerf, 3)
            layout.nodes[leaf].update(kind="part", part=part.index)
            layout.placements.append(Placement(part, Rect(r.x, r.y, w, h), rotated, leaf))
    return layout


def pack(parts, stocks, gene, kerf, method, settings, policy="free", strip_mode=0):
    remaining = set(gene.order)
    local_index = {part.index: i for i, part in enumerate(parts)}
    layouts = []
    for stock in stocks:
        if not remaining:
            break
        order = tuple(i for i in gene.order if i in remaining)
        local = Gene(order, gene.rotated, gene.splits, gene.heuristic)
        if method == "nested":
            layout = nesting_sheet(parts, stock, local, kerf, policy)
        elif method == "multi-stages":
            layout = multistage_sheet(parts, stock, local, kerf, settings, policy)
        else:
            layout = guillotine_sheet(parts, stock, local, kerf, policy, strip_mode)
        if layout.placements:
            remaining.difference_update(local_index[p.part.index] for p in layout.placements)
            layouts.append(layout)
    return layouts


def fingerprint(layout):
    s = layout.stock
    return (s.row, tuple(sorted((p.part.row, p.rect.x, p.rect.y, p.rect.w, p.rect.h, p.rotated)
                               for p in layout.placements)),
            tuple((n["axis"], n["at"], n["rect"]) for n in layout.nodes if n["kind"] == "cut"))


def quality(layouts):
    """Batch global ordering from the SDK: placement count, sheets, patterns, cuts."""
    return (sum(len(s.placements) for s in layouts), -len(layouts),
            -len({fingerprint(s) for s in layouts}), -sum(s.cut_count for s in layouts))
