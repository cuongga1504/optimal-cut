# Algorithms and provenance

Derived from [Cut2dx's `Optimal2DX_CSharp/Optimal2DX`](https://github.com/cuongga1504/Cut2dx/tree/ed247166edcdd6184f6b2b9fb2817aec2dd8188e/Optimal2DX_CSharp/Optimal2DX)
at source commit `ed247166edcdd6184f6b2b9fb2817aec2dd8188e`. This is a Python reimplementation;
neither the original checkout nor .NET is needed at runtime.

## Methods

- **Guillotine:** panel/sliding saws, edge-to-edge cuts. Uses BSSF/BAF/BLSF
  placement and shorter/longer leftover axis or maximum remaining area splits.
- **Nested:** rectangular CNC/router/laser nesting. Uses MaxRects subtraction,
  containment pruning, kerf-expanded placements and disjoint waste accounting.
  It does not produce a guillotine cut tree or machine toolpaths.
- **Multi-Stages:** horizontal/vertical strips, crosscuts, and optional trims
  within columns (up to three structural stages). Optional strip thickness
  tolerance is enforced. No arbitrary stage-count control is offered.

Ask for the user's method; do not substitute a manufacturing process merely to
improve utilization.

## Genetic search

Without Batch, seed orders by area, longest side, width, length, perimeter and
priority. Use tournament selection (size 3), order crossover, rotation/split/
heuristic mutation, elitism, and 25-stagnant-generation early stopping.
Population=max(16,min(64,level*2)); generation ceiling=max(12,level*2).
Evaluation is sequential for portable deterministic behavior. Python's PRNG is
not .NET's, so C# coordinates need not match.

SDK-derived fitness rewards placed count/useful area, penalizes sheet count/
waste, and rewards a large last-sheet offcut. This is not an exact solver.

## Batch

Guillotine with minimize_patterns=true compares free, locked-original and
long-edge-normalized policies for grain-free parts. Actual grain always wins.
Build bounded one-sheet pools; test sorted, quantity-ratio/interleaved and
lead/complement orders across split/fit heuristics. Score coverage, achievable
repeat count and cut count. Repeat only up to available demand/identical stock,
consuming real instances; finish with multi-policy residual packing. Rank whole
solutions by placed count, fewer sheets, fewer labeled patterns, fewer cuts.
Batch has deterministic candidate families; random seed/level affect genetic
search, not Batch.

## Intentional differences

- Exact 0.1 mm integer geometry; no floating-point epsilon decisions.
- No free-region merges across guillotine cuts; preserve a verifiable cut tree.
- Grain evaluated per stock sheet, rather than a single initial stock axis.
- Non-fitting stock does not hide a later, larger fitting row.
- Grouping includes part IDs and stock row identity to preserve labeled kits.
- Gross utilization=useful/raw used stock area, including trim and kerf in the
  denominator. The Web application's useful/(useful+waste) excludes kerf and
  is a different metric.
- Inert SDK compatibility properties are not presented as working constraints.

Compare versions with the same job/seed and record placed count, sheets,
patterns, gross utilization and runtime. Geometry/inventory validity is mandatory.
