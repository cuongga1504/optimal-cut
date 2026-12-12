"""Seeded genetic search and quantity-aware batch pattern minimization."""

import math
import random
from collections import Counter, deque
from dataclasses import replace

from .packing import Gene, Layout, Placement, pack, quality


def orders(parts):
    indices = range(len(parts))
    keys = [lambda p: (-p.area,), lambda p: (-max(p.length, p.width), -p.area),
            lambda p: (-p.width, -p.length), lambda p: (-p.length, -p.width),
            lambda p: (-(p.length + p.width),), lambda p: (p.priority, -p.area)]
    return list(dict.fromkeys(tuple(sorted(indices, key=lambda i: key(parts[i]))) for key in keys))


def make_gene(order, size, heuristic=0, split=0):
    return Gene(tuple(order), (False,) * size, (split,) * size, heuristic)


def fitness(layouts):
    count = sum(len(s.placements) for s in layouts)
    area = sum(s.useful_area for s in layouts) / 100
    waste = sum(r.area for s in layouts for r in s.wastes) / 100
    last = max((r.area for r in layouts[-1].wastes), default=0) / 100 if layouts else 0
    return count * 10_000_000 + area * 10 - len(layouts) * 1_000_000 - waste * .1 + last * .25


def genetic(parts, stocks, kerf, method, settings):
    size = len(parts)
    if not size:
        return []
    rng = random.Random(settings["random_seed"])
    population_size = max(16, min(64, settings["optimization_level"] * 2))
    generations = max(12, settings["optimization_level"] * 2)
    population = [make_gene(order, size) for order in orders(parts)]
    population.insert(1, replace(population[0], heuristic=1, splits=(2,) * size))
    while len(population) < population_size:
        order = list(range(size))
        rng.shuffle(order)
        population.append(Gene(tuple(order), tuple(bool(rng.randrange(2)) for _ in parts),
                               tuple(rng.randrange(3) for _ in parts), rng.randrange(3)))
    cache = {}

    def evaluate(gene):
        key = (gene.order, gene.rotated, gene.splits, gene.heuristic)
        if key not in cache:
            result = pack(parts, stocks, gene, kerf, method, settings)
            cache[key] = (fitness(result), result)
        return cache[key]

    ranked = [(evaluate(g)[0], g, evaluate(g)[1]) for g in population]
    best = max(ranked, key=lambda r: r[0])
    stagnant = 0
    for _ in range(generations):
        next_population = [best[1]]
        while len(next_population) < population_size:
            p1 = max(rng.choices(ranked, k=3), key=lambda r: r[0])[1]
            p2 = max(rng.choices(ranked, k=3), key=lambda r: r[0])[1]
            start, end = sorted((rng.randrange(size), rng.randrange(size)))
            middle = p1.order[start:end + 1]
            included = set(middle)
            rest = iter(i for i in p2.order if i not in included)
            order = [middle[i - start] if start <= i <= end else next(rest) for i in range(size)]
            rotated = [p1.rotated[i] if i in included else p2.rotated[i] for i in range(size)]
            splits = [p1.splits[i] if i in included else p2.splits[i] for i in range(size)]
            heuristic = rng.choice((p1.heuristic, p2.heuristic))
            if size > 1 and rng.random() < .25:
                a, b = rng.sample(range(size), 2)
                order[a], order[b] = order[b], order[a]
            if size >= 4 and rng.random() < .15:
                a = rng.randrange(size)
                b = min(size, a + rng.randrange(2, 8))
                order[a:b] = reversed(order[a:b])
            if rng.random() < .2:
                i = rng.randrange(size)
                rotated[i] = not rotated[i]
            if rng.random() < .15:
                splits[rng.randrange(size)] = rng.randrange(3)
            if rng.random() < .08:
                heuristic = rng.randrange(3)
            next_population.append(Gene(tuple(order), tuple(rotated), tuple(splits), heuristic))
        # Keep only this generation cached, bounding memory independently of run length.
        cache = {}
        ranked = [(evaluate(g)[0], g, evaluate(g)[1]) for g in next_population]
        candidate = max(ranked, key=lambda r: r[0])
        if candidate[0] > best[0]:
            best, stagnant = candidate, 0
        else:
            stagnant += 1
        if stagnant >= 25:
            break
    return best[2]


def spec_key(part):
    return (part.row, part.length, part.width, part.grain)


def candidate_orders(pool, groups):
    candidates = orders(pool)
    candidates.append(tuple(sorted(range(len(pool)), key=lambda i: (-len(groups[spec_key(pool[i])]), -pool[i].area))))
    by_spec = {}
    for i, p in enumerate(pool):
        by_spec.setdefault(spec_key(p), []).append(i)
    smallest = min(len(groups[k]) for k in by_spec)
    specs_area = sorted(by_spec, key=lambda k: -pool[by_spec[k][0]].area)
    specs_width = sorted(by_spec, key=lambda k: (-pool[by_spec[k][0]].width, -pool[by_spec[k][0]].length))
    for spec_order in (specs_area, specs_width):
        for multiplier in range(1, 5):
            queues = {k: deque(by_spec[k]) for k in spec_order}
            order = []
            while any(queues.values()):
                for k in spec_order:
                    ratio = max(1, int(len(groups[k]) / smallest + .5)) * multiplier
                    order.extend(queues[k].popleft() for _ in range(min(ratio, len(queues[k]))))
            candidates.append(tuple(order))
    # Lead/complement orders preserve the SDK's quantity-aware candidate family.
    for lead in by_spec:
        candidates.append(tuple(dict.fromkeys(by_spec[lead] + list(range(len(pool))))))
        for companion in by_spec:
            if lead != companion:
                candidates.append(tuple(dict.fromkeys(by_spec[lead] + by_spec[companion] + list(range(len(pool))))))
    return list(dict.fromkeys(candidates))


def batch_core(parts, stocks, kerf, settings, policy):
    groups = {}
    for part in parts:
        groups.setdefault(spec_key(part), deque()).append(part)
    layouts = []
    stock_pos = 0
    while any(groups.values()) and stock_pos < len(stocks):
        stock = stocks[stock_pos]
        identical_stock = 1
        # Stock row includes material, dimensions, grain, label, and trims.
        for following in stocks[stock_pos + 1:]:
            if following.row != stock.row:
                break
            identical_stock += 1
        pool = []
        for queue in groups.values():
            if queue:
                sample = queue[0]
                capacity = stock.usable.area // sample.area + 2
                pool.extend(list(queue)[:capacity])
        # Local positional indices differ from global, preserved by each Part.index.
        best, score = None, -math.inf
        for order in candidate_orders(pool, groups):
            for strip in range(3):
                for heuristic in range(4):
                    for split in range(2):
                        gene = make_gene(order, len(pool), heuristic, split)
                        found = pack(pool, [stock], gene, kerf, "guillotine", settings, policy, strip)
                        if not found:
                            continue
                        layout = found[0]
                        usage = Counter(spec_key(p.part) for p in layout.placements)
                        repeats = min(identical_stock, *(len(groups[k]) // amount for k, amount in usage.items()))
                        coverage = 100 * layout.useful_area / (stock.length * stock.width)
                        candidate_score = coverage * (1 + .35 * math.log2(1 + max(1, repeats))) - .002 * layout.cut_count
                        if candidate_score > score:
                            best, score = layout, candidate_score
        if best is None:
            # Unlike the original early break, a non-fitting small stock row must
            # not hide a later row that can fit the remaining pieces.
            stock_pos += 1
            continue
        usage = Counter(spec_key(p.part) for p in best.placements)
        repeats = min(identical_stock, *(len(groups[k]) // amount for k, amount in usage.items()))
        remaining_count = sum(len(q) for q in groups.values())
        if repeats < 2 and best.useful_area / (stock.length * stock.width) < .86 and remaining_count <= 60:
            break
        for _ in range(repeats):
            current = stocks[stock_pos]
            stock_pos += 1
            clone = Layout(current)
            clone.nodes = [dict(n) for n in best.nodes]
            for placement in best.placements:
                actual = groups[spec_key(placement.part)].popleft()
                clone.placements.append(Placement(actual, placement.rect, placement.rotated, placement.node))
                clone.nodes[placement.node] = dict(clone.nodes[placement.node], part=actual.index)
            layouts.append(clone)
    residual = [p for q in groups.values() for p in q]
    if residual and stock_pos < len(stocks):
        best_residual = []
        best_score = None
        for order in orders(residual):
            for strip in range(3):
                for heuristic in range(4):
                    for split in range(3):
                        result = pack(residual, stocks[stock_pos:], make_gene(order, len(residual), heuristic, split),
                                      kerf, "guillotine", settings, policy, strip)
                        score = (sum(len(s.placements) for s in result), -len(result),
                                 sum(s.useful_area for s in result),
                                 max((r.area for r in result[-1].wastes), default=0) if result else 0)
                        if best_score is None or score > best_score:
                            best_score, best_residual = score, result
        layouts.extend(best_residual)
    return layouts


def optimize(job):
    """Material groups retain source row order; every group has its own search."""
    from .model import material_key
    result = []
    materials = dict.fromkeys(material_key(p.material) for p in job.parts)
    for material in materials:
        parts = [p for p in job.parts if material_key(p.material) == material]
        stocks = [s for s in job.stock if material_key(s.material) == material]
        if not stocks:
            continue
        method, settings = job.settings["method"], job.settings
        if method == "guillotine" and settings["minimize_patterns"]:
            candidates = [batch_core(parts, stocks, job.kerf, settings, policy)
                          for policy in ("free", "locked", "normalized")]
            layouts = max(candidates, key=quality)
        else:
            layouts = genetic(parts, stocks, job.kerf, method, settings)
        result.extend(layouts)
    return result
