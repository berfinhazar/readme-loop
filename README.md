<div align="center">

# Readme Loop

**Code moves. Documentation should keep up.**

A LangGraph workflow that detects README drift and potential secret exposure, proposes focused fixes, and checks its own output again.

[Quick start](#quick-start) · [How it works](#how-it-works) · [Türkçe rehber](docs/USAGE.tr.md) · [MIT License](LICENSE)

</div>

---

![Readme Loop report: iteration history, document changes, and evidence](docs/assets/report-preview.jpg)

Readme Loop turns repository evidence into a reviewable documentation proposal. Every revision goes through the same checks as the original. If a revision does not reduce the finding count, the previous candidate is kept.

## What it catches

| Check | Evidence | Proposed action |
| --- | --- | --- |
| Outdated npm commands | Script names in `package.json` | Suggest a supported alias; leave ambiguity for review |
| Missing environment documentation | Names in `.env.example` | Add documentation without copying values |
| Broken local links | Repository file inventory | Suggest a unique filename match |
| Potential exposed secrets | Token patterns, credential-like assignments, private-key blocks | Mask recognized values in candidate documents |
| Missing `.env` exclusion | Limited `.gitignore` text check | Propose exclusion rules |
| Tracked environment files | Current Git index | Flag for manual remediation |

## Quick start

Requires Python 3.11+. Run from the cloned repository:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.lock -e .
living-readme examples/security-demo --output output/demo
```

Open `output/demo/report.html` in your browser. On Windows, activate the environment with `.venv/Scripts/activate`.

The security fixture contains **synthetic values only**. The rule-based demo currently produces:

```text
Initial analysis   8 findings
Security revision  4 findings
Command revision   3 findings
Environment docs   1 finding
Link revision      0 findings
```

These counts come from repeated evaluation, not a predefined success response. Source files remain unchanged; fixes are written as proposals.

## Use an OpenAI model

```bash
python -m pip install -e '.[ai]'
cp .env.example .env
```

Set `OPENAI_API_KEY` in your local `.env`. The template sets `OPENAI_MODEL` to `gpt-4.1-mini`. Preserve an existing `.env` instead of overwriting it. Then run:

```bash
living-readme examples/security-demo --mode ai --output output/ai
```

AI mode replaces the README editing step with a model call. Security masking and evaluation remain deterministic. The model receives the masked README, file names, script names, variable names, and findings. Collected source-file contents and configuration `.env` contents are not sent. Pattern matching can miss sensitive information; inspect documents before sending them to a provider. API usage is billed to your account.

Settings load from the current working directory. Choose another file with `--env-file /path/to/.env`. Existing environment variables take priority over the file; `--model` takes priority over `OPENAI_MODEL`.

## How it works

```mermaid
flowchart LR
    A[README + repository evidence] --> B[Evaluate]
    B --> C{Findings remain?}
    C -->|Fixable and within limit| D[Revise candidate]
    D --> B
    C -->|Passed, stalled, or needs review| E[Report + proposed files]
```

1. Collect a bounded file inventory and documentation evidence.
2. Evaluate README consistency and supported secret patterns.
3. Mask detected values and propose ignore rules first.
4. Revise documentation using rules or an OpenAI model.
5. Re-evaluate; retain improvements and reject non-progressing revisions.
6. Export the report, Markdown proposal, diff, and source-file proposals.

The default limit is five revision rounds. This workflow does not retrain models or learn across separate runs.

## Inspect your repository

The target directory must contain a root-level `README.md`.

```bash
# Propose changes without editing source files
living-readme /path/to/repository --output output/review

# Evaluate without revisions
living-readme /path/to/repository --check --output output/check

# Fail CI if the original document has findings
living-readme /path/to/repository --fail-on-drift --output output/ci
```

| Output | Contents |
| --- | --- |
| `report.html` | Offline report with iteration history and rendered Markdown |
| `report.json` | Findings, evidence, coverage, and stopping reason |
| `README.proposed.md` | Proposed documentation |
| `README.original.md` | Original documentation with recognized secrets masked |
| `changes.diff` | Masked document diff |
| `security-proposals/` | Proposed source-file and ignore-rule changes |
| `workflow.mmd` | LangGraph workflow diagram |

`--apply` updates the local README only in rule mode, after checks pass and when there are no source-file proposals. AI proposals and security source changes require manual review. Exit codes: `0` checks passed, `1` unresolved findings or requested drift detection, `2` execution/configuration error.

## Scope and limitations

- Checks are static. Repository commands are never executed.
- Secret detection is heuristic. Findings are possible exposures, not confirmed valid credentials. One value may match multiple rules.
- Coverage: 200 supported text files, 256 KB per file, 5 MB total. Skipped files appear in the JSON report.
- The scanner excludes `.env` contents. The settings loader reads only the selected local configuration file.
- Git-index checks do not inspect commit history. Ignore rules cannot remove tracked files or revoke leaked keys.
- Report Markdown has raw HTML and image rendering disabled. The report loads no remote fonts, scripts, or images.
- Zero findings means the supported checks passed; it does not establish complete documentation accuracy or application security.

Intentionally vulnerable examples and test fixtures may be flagged when scanning this entire source tree. CI runs tests and isolated demo workflows instead of treating fixtures as production code.

## Development

```bash
python -m pip install -r requirements.lock -e '.[ai]'
python -m unittest discover -s tests -v
```

AI dependencies support mocked provider tests. Tests make no paid model calls.

```text
src/living_readme/
  analysis.py       Repository evidence and README rules
  security.py       Secret-pattern checks and masking
  workflow.py       LangGraph evaluation/revision loop
  reporting.py      Offline report renderer
  report.css        Responsive report styles
  config.py         Environment settings
  cli.py            CLI and artifact export
examples/           Documentation and security fixtures
tests/              Workflow, configuration, and security tests
```

## Next steps

- Analyze sections affected by a Git diff.
- Validate commands in isolated containers.
- Open draft pull requests with attached evidence.
- Record reviewer feedback for future suggestions.
- Add Python-command and API-documentation checks.

## License

[MIT](LICENSE) © Berfin Hazar
