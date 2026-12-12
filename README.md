# Optimal Cut

[English](README.md) · [Tiếng Việt](README.vi.md)

**Turn a cutting list into verified sheet layouts with an AI agent.**

Optimal Cut is a portable Agent Skill and a standalone Python engine for
rectangular cutting optimization. It accounts for material, grain direction,
stock quantities, saw kerf, and edge trims, then produces JSON, SVG layouts,
and an print-ready PDF report. Derived from the [Cut2dx SDK](https://github.com/cuongga1504/Cut2dx).

![588-part cutting report: 49 sheets and one repeated pattern](docs/images/report-layout.png)

## What it does

- **Guillotine:** edge-to-edge cuts for panel saws, with repeated cutting patterns.
- **Nested:** rectangular MaxRects nesting for routing workflows.
- **Multi-Stages:** strip and crosscut layouts with direction controls.
- Checks geometry, grain, materials, stock counts, trims, and kerf before export.
- Asks for missing job information instead of silently inventing values.
- Runs on **Python 3.10+**, using only the standard library. No .NET or API key.

## Install in Codex

Requires Git and Python 3.10+. Choose **one** location; do not install duplicate
copies. If `optimal-cut` already exists, back it up before updating.

### One-command installation

Run the command for your operating system. Git creates the parent directories
and installs the complete skill into `~/.agents/skills/optimal-cut`. It refuses
to overwrite an existing nonempty directory.

**Windows — PowerShell**

```powershell
git clone https://github.com/cuongga1504/optimal-cut.git "$HOME/.agents/skills/optimal-cut"
```

**macOS / Linux**

```sh
git clone https://github.com/cuongga1504/optimal-cut.git "$HOME/.agents/skills/optimal-cut"
```

Installation is complete after this command succeeds. Optionally check the
CLI with `python "$HOME/.agents/skills/optimal-cut/scripts/optimal_cut.py" --help`
on Windows, or `python3` with the same script path on macOS/Linux.

Codex detects local skills automatically; restart it if necessary. For a
repository-only installation, use `<repo>/.agents/skills/optimal-cut` instead.
See the [full installation guide](docs/INSTALL.md) for ZIP installation,
verification, updates, and other agents. Local discovery paths follow the
[Codex documentation](https://learn.chatgpt.com/docs/build-skills).

## Ask your agent

```text
Use $optimal-cut to optimize my cutting list.
Ask me for all missing required information before running.
```

The agent needs these values for **every row**:

| Input | Required information |
| --- | --- |
| Parts | Length, width, quantity, grain, material |
| Stock sheets | Length, width, available quantity, material, grain, top/left/bottom/right trims |
| Cutting settings | Cutting method and blade width / kerf |

Units must be known and normalized to mm. Explicit zero trim or zero kerf is
valid; omission is not a zero value. Read the [input contract](references/input-output.md)
for grain tokens, CSV headers, and advanced settings.

## Run without an agent

From this repository's root, using a new or empty output directory:

```sh
python scripts/optimal_cut.py optimize --input assets/examples/job.json --output output/demo
python scripts/optimal_cut.py validate --input output/demo/job.json --result output/demo/result.json
```

Use `python3` on macOS/Linux. Open `output/demo/report.pdf` in a PDF viewer.
The small example places **8 parts on 1 sheet**. CSV input is also supported.

The PDF begins with stock quantities and the parts list. Long lists continue
onto additional overview pages. Each cutting pattern then gets a full
page with a large vector diagram and its required sheet quantity directly
below. The final pages list **offcuts: the material remaining after cutting**,
with dimensions, material/grain, quantities and source layout/stock. Reusable
pieces, scrap and edge trims are distinguished; kerf and uncut stock are
excluded. Requested parts that could not be placed are reported separately in
the overview, before layouts. No HTML report is generated.

**For printing:** A4 is the default. Diagram pages automatically choose
portrait or landscape to maximize the drawing, with high-contrast boundaries
and larger part IDs/dimensions. Add `--paper-size a3` for a larger physical print:

```sh
python scripts/optimal_cut.py optimize --input assets/examples/mdf-588.json --output output/large-print --paper-size a3
```

Print on the matching paper size at actual size (100%) for the intended font
size. Cutting dimensions come from the labels; the diagram is not a measuring template.
Parts have white backgrounds and black outlines; waste and edge trims are
diagonally hatched. PDF and SVG diagrams use no colored blocks and work with
black-and-white printers. Dashed lines indicate cuts.

## Real examples

The screenshots below come from the bundled engine, not mockups. The MDF
dataset places **588 / 588 parts on 49 sheets**, with **1 repeated pattern**
and **91.7% gross material utilization**. Counts apply to this dataset, not
every cutting job.

| First page: order and stock requirements | Last pages: remaining material after cutting |
| --- | --- |
| ![PDF order summary](docs/images/report-overview.png) | ![PDF offcut inventory](docs/images/report-offcuts.png) |

- [588-part input](assets/examples/mdf-588.json)
- [Downloadable example report](docs/examples/mdf-588/report.pdf) — includes an order page and a full-page cutting diagram.
- [Vector cutting layout](docs/examples/mdf-588/layout-001.svg)
- [Partial-job PDF: unplaced requests in the overview, offcuts at the end](docs/examples/partial/report.pdf)
- [A3 large-print version](docs/examples/mdf-588/report-a3.pdf)

## For other agents and contributors

Any agent with file access and Python execution can read [SKILL.md](SKILL.md),
resolve resources relative to this folder, and run the CLI. Hosts without
Agent Skills discovery need those instructions loaded explicitly.

```sh
python -m unittest discover -s tests -v
python scripts/package_skill.py --output dist/optimal-cut.zip
```

The CI matrix tests Windows, macOS, and Linux on Python 3.10 and 3.14.
See [algorithm provenance](references/algorithms.md) and
[validation rules](references/validation.md).

The engine uses heuristics and does not prove global optimality. A successful
CLI exit may still contain a `partial` result; inspect unplaced parts.
V1 supports integer-mm rectangles and 0.1-mm kerf geometry; it does not read
XLSX or generate machine toolpaths. Report content is currently in English;
the documentation is available in both English and Vietnamese. The PDF embeds
the bundled [Noto Sans font](assets/fonts/README.md); unsupported characters
outside its coverage use visible `[U+XXXX]` notation rather than blank glyphs.
