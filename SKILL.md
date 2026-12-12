---
name: optimal-cut
description: Optimize rectangular part cutting on stock sheets using a standalone Python engine. Use for sheet-cutting jobs with material, grain, kerf, trim, and stock constraints, producing verified layouts and reports.
---

# Optimal Cut

Use the bundled Python 3.10+ engine to calculate actual layouts, not estimates.
No .NET, server, package installation, or network access is needed. Resolve paths
relative to this skill folder, independently of the current working directory.

## Collect the job before running

Read the user's messages and supplied files first. For **every row**, require:

| Input | Required fields |
| --- | --- |
| Parts to cut | length, width, quantity, grain, material |
| Stock sheets | length, width, quantity available, material, grain, trim_top, trim_left, trim_bottom, trim_right |
| Cutting settings | method, blade_width (kerf) |

**If any required information is missing, blank, contradictory, or unclear, ask
the user and stop before optimization.** Ask only for unresolved fields; combine
them into one request identifying the affected row/part/sheet. Do not substitute
sample inputs or defaults for the actual order. Do not infer quantity=1, MDF,
free grain, zero trims, Guillotine, or zero kerf. A validation run may identify
missing fields, but must not be described as an optimization result.

Zero kerf, zero trims, and no grain are valid **explicit answers**. “No trimming
on any edge” supplies all four zero trims. Ask about units if unclear, then
convert explicitly to mm. Do not round unsupported fractional part dimensions
silently. Preserve user IDs, labels, and material names.

Use `none` for explicitly grain-free parts; `fixed` means no rotation; `length`
and `width` identify the grain axis. Stock accepts `none`, `length`, or `width`.
When orientation words are ambiguous, ask whether they refer to part or sheet.

For example, ask in Vietnamese:
“Chi tiết P2 còn thiếu số lượng và thớ gỗ; tấm S1 còn thiếu nguyên liệu và
trim_top/left/bottom/right; bạn muốn phương pháp cắt nào và mạch cưa bao nhiêu mm?”
Respond in the user's language. Do not ask again for already provided values.

## Prepare and run

Read [the input/output contract](references/input-output.md) when preparing a
JSON job or CSV files. Read [algorithm selection](references/algorithms.md) when
the user asks about cutting methods or tuning. Suggest a suitable method for
their equipment, but obtain their choice before running. A panel saw requires
guillotine cuts; a nesting result is not interchangeable with a saw cut plan.

```text
python <skill-folder>/scripts/optimal_cut.py optimize --input job.json --output new-output-folder
```

Alternatively supply `--parts-csv parts.csv --stock-csv stock.csv --settings
settings.json` instead of `--input`. The same command works on Windows, macOS,
and Linux (use `python3` if that is the Python 3 executable). Choose a new/empty
output directory; existing files are not overwritten.

Only advanced settings have defaults: optimization_level=50, random_seed=1,
minimize_patterns=true for Guillotine, minimal_useful_size=0,
first_direction=horizontal, only_same_height=false, height_tolerance=0.
Disclose the effective settings. Do not claim unsupported constraints are
enforced; the CLI rejects unknown fields/settings.

## Validate and deliver

The optimizer audits its result before writing artifacts. For an existing
result or an independent second check:

```text
python <skill-folder>/scripts/optimal_cut.py validate --input <output-folder>/job.json --result <output-folder>/result.json
```

Read [validation and interpretation](references/validation.md) for failures,
partial jobs, area definitions, and cut-tree semantics. Report requested/placed
counts, stock used, unique patterns, gross utilization, unplaced parts, and
validation outcome. Link `report.pdf`, `result.json`, and relevant SVGs.

The PDF starts with stock quantities and the requested parts list; long lists
continue before the diagrams. Each pattern has its own full page with
the required sheet quantity below the vector diagram. **Offcuts are last**:
these are the remaining material pieces/regions after cutting, not requested
parts that failed to fit. The appendix includes size, material/grain, total
quantity across used sheets, source layout/stock, and reusable/scrap/trim type.
Unplaced requested parts are reported in the overview before diagrams. Do not
create an HTML report as a substitute. Keep `assets/fonts/`
with the scripts so the bundled Vietnamese-capable font can be embedded.
PDF defaults to A4 and chooses diagram orientation to maximize usable size.
Use `--paper-size a3` when the user requests a larger A3 print. Print on matching
paper at 100%; the drawing is not a dimensionally exact measuring template.
Diagrams are monochrome: white part blocks, black outlines, diagonal hatching
for waste/trim, and dashed cut lines. Preserve this print-friendly style.

`partial` is an honest usable result; explain what remains. Do not claim a
heuristic failure proves insufficient stock, or that any result is globally
optimal. Never fabricate placements when execution fails. If Python execution
is unavailable, provide the prepared job and explain the execution requirement.

## Examples and boundaries

- “Use $optimal-cut to optimize these parts; ask me for anything missing.”
- “Dùng $optimal-cut lập sơ đồ cắt; hỏi lại thông tin còn thiếu trước khi chạy.”
- `assets/examples/job.json` and matching CSVs are small demonstration jobs.
- `assets/examples/mdf-588.json` is the SDK's 588-piece regression dataset.

V1 handles rectangles with integer mm input dimensions and 0.1 mm kerf geometry.
It does not read XLSX, model holes/defects or arbitrary outlines, generate machine
code, or send a job to equipment. Do not expand into those tasks without a new
implementation. Nothing in this skill authorizes installing itself, publishing,
uploading files, or changing another application's settings.
