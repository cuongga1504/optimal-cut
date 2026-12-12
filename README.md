# Optimal Cut

[English](README.md) · [Tiếng Việt](README.vi.md)

**Turn a cutting list into verified sheet layouts with an AI agent.**

Optimal Cut is a portable Agent Skill and a standalone Python engine for
rectangular cutting optimization. It accounts for material, grain direction,
stock quantities, saw kerf, and edge trims, then produces JSON, SVG layouts,
and an offline HTML report. Derived from the [Cut2dx SDK](https://github.com/cuongga1504/Cut2dx).

![588-part cutting report: 49 sheets and one repeated pattern](docs/images/report-desktop.png)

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

Use `python3` on macOS/Linux. Open `output/demo/report.html` in a browser.
The small example places **8 parts on 1 sheet**. CSV input is also supported.

## Real examples

The screenshots below come from the bundled engine, not mockups. The MDF
dataset places **588 / 588 parts on 49 sheets**, with **1 repeated pattern**
and **91.7% gross material utilization**. Counts apply to this dataset, not
every cutting job.

| A layout from the 588-part dataset | Report at a mobile viewport |
| --- | --- |
| ![Repeated MDF cutting pattern](docs/images/layout-mdf.png) | ![Actual cutting report viewed on mobile](docs/images/report-mobile.png) |

- [588-part input](assets/examples/mdf-588.json)
- [Downloadable example report](docs/examples/mdf-588/report.html) — open locally after cloning/downloading.
- [Vector cutting layout](docs/examples/mdf-588/layout-001.svg)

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
the documentation is available in both English and Vietnamese.
