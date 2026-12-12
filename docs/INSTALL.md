# Install Optimal Cut

[English](INSTALL.md) · [Tiếng Việt](INSTALL.vi.md) · [Overview](../README.md)

## Requirements and installation scope

Install Python **3.10+** and check `python --version` (Windows) or
`python3 --version` (macOS/Linux). If needed, get Python from
[python.org](https://www.python.org/downloads/). On Windows, `py -3` can replace
`python`. The engine needs no third-party packages, .NET, or API keys.

For Codex, choose one parent directory:

| Scope | Parent directory |
| --- | --- |
| Personal | `~/.agents/skills/` |
| Repository | `<repo>/.agents/skills/` |

The installed entrypoint must be `<parent>/optimal-cut/SKILL.md`.
If your host already detects an installation at another location, use that
copy instead of installing a duplicate. See [Codex's discovery rules](https://learn.chatgpt.com/docs/build-skills).

## Option A: clone with Git

Use the commands in the [README](../README.md#install-in-codex). The clone
target is the full skill directory, not its parent. Git refuses to overwrite
an existing nonempty directory. No build or package installation is needed.

## Option B: install the release ZIP without Git

Download **optimal-cut.zip** from [Releases](https://github.com/cuongga1504/optimal-cut/releases/latest).
Use this release asset rather than GitHub's automatic "Source code (zip)",
which has a different outer directory name. The release asset contains
`optimal-cut/` and must be extracted into the **parent** directory.

Assuming the ZIP is in `Downloads`, install on Windows in PowerShell:

```powershell
$archive = Join-Path $HOME "Downloads\optimal-cut.zip"
$skillsDir = Join-Path $HOME ".agents\skills"
$skillRoot = Join-Path $skillsDir "optimal-cut"
if (Test-Path -LiteralPath $skillRoot) { throw "optimal-cut already exists; back it up before updating." }
New-Item -ItemType Directory -Force -Path $skillsDir | Out-Null
Expand-Archive -LiteralPath $archive -DestinationPath $skillsDir
python "$skillRoot/scripts/optimal_cut.py" --help
```

On macOS/Linux:

```sh
(
  archive="$HOME/Downloads/optimal-cut.zip"
  skills_dir="$HOME/.agents/skills"
  skill_root="$skills_dir/optimal-cut"
  if [ -e "$skill_root" ]; then
    echo "optimal-cut already exists; back it up before updating." >&2
    exit 1
  fi
  mkdir -p "$skills_dir" || exit 1
  python3 -m zipfile -e "$archive" "$skills_dir" || exit 1
  python3 "$skill_root/scripts/optimal_cut.py" --help
)
```

Change the parent directory for repository-scoped installation. Verify that
`SKILL.md`, `scripts/`, `references/`, and `assets/` are present. Avoid an extra
`optimal-cut/optimal-cut/` nesting level. Restart Codex if it has not discovered
the skill, then select it via `/skills` or `$optimal-cut` in CLI/IDE.

## Verify by running the example

Open a terminal **inside the installed optimal-cut folder** and run:

```text
python scripts/optimal_cut.py --help
python scripts/optimal_cut.py optimize --input assets/examples/job.json --output output/first-check
python scripts/optimal_cut.py validate --input output/first-check/job.json --result output/first-check/result.json
```

Use `python3` on macOS/Linux. The output directory must be new or empty;
choose a different name when repeating the check. Expect `complete`, **8
parts on 1 sheet**, and `valid: true`. Open `output/first-check/report.pdf`.
The PDF starts with the order and stock requirements, followed by large
diagram pages and leftover material pieces (offcuts) last. Unplaced requests
are listed separately in the overview. Default paper is A4; append
`--paper-size a3` to the optimize command for larger A3 prints. Use the matching
paper size when printing.

For a larger example, substitute `assets/examples/mdf-588.json` and a new
output folder: expect **588 parts, 49 sheets, 1 pattern, 91.7% gross utilization**.

## Other AI agents and automated installation

Extract the complete skill anywhere accessible. If your host supports Agent
Skills, use its documented discovery location. Otherwise explicitly tell the
agent to read `<skill-root>/SKILL.md` and follow its linked references.
The host must support local Python execution to calculate layouts; uploading
only a Markdown file to a chat does not install the engine.

An agent performing installation should:

1. Determine Python availability and the requested installation scope.
2. Use this repository or the provided release ZIP, preserving the full folder.
3. Check for an existing installation before copying; do not silently replace it.
4. Run `--help`, the example, and `validate`; report the installed path and outcome.
5. Resolve resource paths relative to the installed skill, not the caller's cwd.

For a real cutting order, collect every mandatory field in
[SKILL.md](../SKILL.md) before running. Sample inputs are demonstrations, not
defaults for missing user data. If execution is unavailable, report that limit
and provide the prepared job instead of claiming an optimization result.

## Update and troubleshoot

- **Git installation:** back up local edits; run `git pull --ff-only` inside
  the skill directory, then repeat the example check. Resolve any local edits
  explicitly if Git refuses the update.
- **ZIP installation:** move the previous installation to a backup outside
  the host's discovery paths, extract the new asset, then repeat verification.
- **Skill missing:** check the folder structure, discovery scope, and whether
  the skill is disabled in the host; restart the host if needed.
- **Python missing:** check PATH, try `py -3`/`python3`, and confirm version 3.10+.
- **Input error:** follow the reported field paths and the
  [input contract](../references/input-output.md); do not invent values.
- **Output directory not empty:** choose a fresh directory rather than deleting reports.
- **Partial result:** inspect `unplaced` in `result.json`. Exit code 0 covers
  both complete and partial validated results.

For maintainers, from the repository root:

```text
python -m unittest discover -s tests -v
python scripts/package_skill.py --output dist/optimal-cut.zip
```

Add `--force` only when intentionally replacing an existing distribution ZIP.
