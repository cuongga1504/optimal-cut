# Input and output contract

## JSON

`units`, both nonempty row lists, and both required settings must be present.
Rows are specifications: the engine expands quantities into distinct instances.

```json
{
  "units": "mm",
  "parts": [{
    "id": "P1", "label": "Side panel", "length": 560, "width": 214,
    "quantity": 4, "grain": "none", "material": "MDF 14mm"
  }],
  "stock": [{
    "id": "S1", "length": 2465, "width": 1855, "quantity": 10,
    "material": "MDF 14mm", "grain": "none",
    "trim_top": 2, "trim_left": 2, "trim_bottom": 0, "trim_right": 0
  }],
  "settings": {"method": "guillotine", "blade_width": 4.5}
}
```

- `length` is the X dimension, `width` the Y dimension. Origin is top-left.
- Length, width, quantity are positive integers. Trims are nonnegative integer
  mm and must leave positive usable length and width. Boolean numbers are invalid.
- `blade_width` is a required finite, nonnegative mm number. Decimal half-up
  rounding to 0.1 mm is reported in effective settings (3.25 becomes 3.3).
- `material` is required and nonempty. Matching ignores surrounding whitespace
  and case; output preserves original text. There is no wildcard material.
- Part grain: `none` allows 90° rotation; `fixed` locks input dimensions;
  `length`/`width` aligns that axis with each sheet's grain. For a grained part on
  grain-free stock, preserve input orientation. Stock grain: `none`, `length`,
  `width`. Stock itself is not rotated.
- Optional `id` otherwise comes from row position. Supplied IDs must be unique
  nonempty strings within their list. Optional `label` defaults to ID, not a
  material. Optional part `priority` is a nonnegative integer, default zero;
  this is a search preference, not a hard guarantee.
- Unknown keys are errors, preventing silently dropped constraints.

## Settings

| Key | Values / default |
| --- | --- |
| method | Required: `guillotine`, `nested`, `multi-stages` |
| blade_width | Required, >= 0 mm |
| optimization_level | Integer 1–100, default 50 |
| random_seed | Nonnegative integer, default 1 |
| minimize_patterns | Boolean, default true; Batch only for Guillotine |
| minimal_useful_size | Nonnegative integer mm, default 0; offcut classification |
| first_direction | `horizontal`/`vertical`, default horizontal; Multi-Stages |
| only_same_height | Boolean, default false; Multi-Stages strip constraint |
| height_tolerance | Nonnegative integer mm, default 0; with only_same_height |

There is no hard maximum cut length, arbitrary stage-count control, defect,
price, or CNC constraint in v1. Reject those requirements, do not approximate
silently. Nonapplicable advanced settings remain visible and do not affect
another cutting method.

## CSV

Use UTF-8 (optional BOM), comma delimiter, a header, and standard CSV quoting
for commas/newlines/quotes in text. Column names are the JSON row keys above.
Required columns/values cannot be omitted. Grain uses the canonical tokens even
when labels are Vietnamese.

```text
python <skill-folder>/scripts/optimal_cut.py optimize --parts-csv parts.csv --stock-csv stock.csv --settings settings.json --output out
```

`settings.json` contains only `units` and `settings`, not a raw settings object.
See the matching three files in `assets/examples/`. Do not combine with `--input`.

## Output and exit codes

- `job.json`: normalized input with effective settings; also validates CSV jobs.
- `result.json`: schema_version=1, engine version, input SHA-256, settings,
  complete/partial status, elapsed_ms, statistics, individual sheets, grouped
  patterns, unplaced inventory and validation.
- `layout-001.svg`, etc.: one drawing per grouped pattern with repeat count.
- `report.pdf`: first page starts with required stock quantities and the cutting
  list (long tables continue before layouts). Each pattern has a full page
  with vector geometry and its sheet quantity below. Leftover pieces (offcuts)
  appear last; unplaced requested parts are reported in the overview.
  Noto Sans is embedded; no browser, network or external PDF package is needed.

PDF paper is selected by CLI option `--paper-size a4` (default) or
`--paper-size a3`, independently of the optimization settings/input digest.
Diagram orientation is chosen to maximize printed size. IDs and dimensions
use readable text, and boundaries are high contrast for printing. This does
not change placements, stock counts or cutting dimensions.
PDF and SVG use white parts with black outlines and diagonally hatched
waste/trim. Cut lines are dashed. There are no colored part fills.

Offcuts come from each used sheet's `waste` and `waste_classification`, grouped
by layout, stock row, material, grain, dimensions and type. Quantities count
actual regions on every used sheet, including repeats; they do not include
unused stock or kerf. The appendix distinguishes reusable pieces, scrap and
edge trims. For Nested, disjoint remainder rectangles are accounting regions
and may require further cuts to become separate physical pieces. `unplaced`
still means requested parts that the search did not place, not leftover stock.

Stdout is JSON. Exit 0: validated complete/partial result; 2: input/I/O error;
3: result failed validation; 130: interrupted with no completed report. Missing
mandatory data creates no output folder. Nonempty output folders are refused.
