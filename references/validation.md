# Validation and interpretation

## Input gate

Missing fields have paths such as `$.stock[1].trim_left`. Ask for those values;
absence is never zero, no grain, MDF, one unit, a method, or a kerf. Explicit zero
is different. Reject unclear units, nonfinite values, bad grain tokens, invalid
quantities, duplicate IDs, unknown constraints, and trims removing usable space.

## Independent audit

`validate` reads the job and result without running search. It checks input
digest/settings, unique part/stock instances, preserved identities, materials,
dimensions, grain/rotation, trim bounds, nonoverlap, kerf clearance, disjoint
waste, pattern counts, unplaced inventory and statistics.

For saw methods every placement/waste is a leaf in a rooted partition tree.
Each cut spans its parent; child geometry accounts exactly for the kerf. The
cut list must match the tree. Nested claims no guillotine tree and accounts for
remaining space after kerf-expanded placements.

Rectangles are `[x,y,length,width]` in mm. Rotation is relative to ORIGINAL input
dimensions. Expanded `part_index`/`stock_index` uniquely identify instances;
row IDs and instance numbers preserve user identity.

## Manufacturing/area conventions

The tree starts at the usable region after declared trims. Trims already include
edging allowance and count as trim waste; internal cut-length statistics exclude
edging. Do not add another trim kerf on top of the user's allowance.

At cut coordinate c, the first child ends at c, the next starts at c+kerf on the
positive axis. Kerf is clipped at a region edge. Nodes are flat and parents
precede children: listed internal cuts are parent-before-child. Kerf strips are
not reusable waste. An offcut is reusable only if both edges meet the effective
minimal_useful_size threshold. Gross utilization uses raw area of used sheets;
unused stock is excluded. Global optimality is unproven.

## Partial results

- `missing_material`: no normalized matching stock material.
- `no_fitting_stock`: no allowed orientation fits any matching usable stock.
- `not_placed`: this run did not place it; may be inventory or a search limit,
  not an infeasibility proof.

Partial results exit 0 only when valid. Explain remaining quantities. Do not
change grain/material/method or acquire stock without user direction. A failed
audit must be fixed or reported; do not deliver it as a ready-to-cut layout.

## Maintenance checks

From the skill folder run `python -m unittest discover -s tests -v`. The suite
checks each mandatory field, all methods, kerf/grain/material/trim constraints,
tampered results, Unicode CSV, seeded reproducibility, and the 588-piece case.
It also builds and extracts the ZIP and executes it with Python site packages
disabled from a different working directory. Repository CI runs the same suite
on Windows, Linux and macOS with Python 3.10 and 3.14.

PDF checks cover first-page parts/stock, pattern quantities, last-page offcut
inventory, separate unplaced requests, all-unplaced jobs, long tables and Vietnamese text.
Offcut quantities and areas must match actual `waste` rectangles on every used
sheet, including repeated patterns; do not count unused stock or kerf.
When changing report layout, also render the PDFs with Poppler and visually
inspect complete, partial and long-list examples. The PDF embeds the bundled
Noto Sans font; unsupported glyphs use visible code-point notation. JSON and
SVG retain the original labels.

Build a distribution with `python scripts/package_skill.py --output optimal-cut.zip`.
It includes this complete folder (including tests/examples), excludes caches,
and prints its SHA-256. Use `--force` only to replace an existing distribution.
