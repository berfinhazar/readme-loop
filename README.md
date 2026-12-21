<div align="center">

# Readme Loop

**Code changes. Documentation should keep up.**

A LangGraph workflow that detects README drift and potential secret exposure, proposes focused fixes, and evaluates its own output again.

[Quick start](#quick-start) · [How it works](#how-it-works) · [GitHub Action](#github-action) · [Türkçe rehber](docs/USAGE.tr.md) · [MIT License](LICENSE)

</div>

---

![Readme Loop report with review metrics, revision history, and document changes](docs/assets/report-preview.jpg)

Readme Loop turns repository evidence into a reviewable documentation proposal. Each candidate goes through the same checks as the original. If a revision does not reduce the finding count, the previous candidate is kept.

## What it checks

| Check | Evidence | Proposed action |
| --- | --- | --- |
| Outdated npm commands | Script names in `package.json` | Suggest a supported alias; leave ambiguous changes for review |
| Renamed Python scripts | `cd`, `python`, `uv run`, and `poetry run` commands in fenced blocks, plus the latest commit's Git rename evidence | Update the affected command to the verified new path |
| Missing environment documentation | Variable names in `.env.example` | Add documentation without copying values |
| Broken local links | Repository file inventory | Suggest a unique filename match |
| Potential exposed secrets | Token patterns, credential-like assignments, and private-key blocks | Mask recognized values in candidate files |
| Missing `.env` exclusion | Limited `.gitignore` text check | Propose exclusion rules |
| Tracked environment files | Current Git index | Flag for manual remediation |

## Quick start

Requires Python 3.11 or newer. From the cloned repository:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.lock -e .
living-readme examples/security-demo --output output/demo
```

Open `output/demo/report.html` in your browser. On Windows, activate the environment using `.venv/Scripts/activate`.

The security fixture contains **synthetic values only**. The rule-based demo produces:

```text
Initial analysis    8 findings
Security revision   4 findings
Command revision    3 findings
Environment docs    1 finding
Link revision       0 findings
```

These counts come from repeated evaluation, not a predefined success response. Source files remain unchanged; results are saved as proposals.

## Use an OpenAI model

```bash
python -m pip install -e '.[ai]'
cp .env.example .env
```

Preserve an existing `.env` instead of overwriting it. Set `OPENAI_API_KEY` in your local file. Choose the model with `OPENAI_MODEL`; the template uses `gpt-4.1-mini`.

```bash
living-readme examples/security-demo --mode ai --output output/ai
```

AI mode uses a model to edit the README. Security masking and evaluation remain rule-based. The model receives the masked README, file names, script names, variable names, and findings. Collected source-file contents and configuration `.env` contents are not sent. Pattern matching can miss sensitive information; inspect documents before sending them to a provider. API usage is billed to your account.

Settings load from the current working directory. Use `--env-file /path/to/.env` to select another file. Existing environment variables take priority over the file; `--model` takes priority over `OPENAI_MODEL`.

## How it works

```mermaid
flowchart LR
    A[README and repository evidence] --> B[Evaluate]
    B --> C{Findings remain?}
    C -->|Fixable and within limit| D[Revise candidate]
    D --> B
    C -->|Passed, stalled, or needs review| E[Report and proposals]
```

1. Collect a bounded file inventory and documentation evidence.
2. Evaluate README consistency and supported secret patterns.
3. Prepare masking and ignore-rule proposals first.
4. Revise documentation using rules or an OpenAI model.
5. Re-evaluate the candidate; reject revisions that do not reduce findings.
6. Export the report, Markdown proposal, diff, and source-file proposals.

The default limit is five revision rounds. The workflow does not retrain models or learn across separate runs.

## Inspect your repository

The target directory must contain a root-level `README.md`.

```bash
# Propose changes without editing source files
living-readme /path/to/repository --output output/review

# Evaluate without revision rounds
living-readme /path/to/repository --check --output output/check

# Fail CI if the original document contains findings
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

The optional local `--apply` flag updates the README only in rule mode, after checks pass and when there are no source-file proposals. Omit it for proposal-only use. The GitHub Action does not use `--apply`; it prepares a separate suggestion branch.

Exit codes: `0` checks passed, `1` unresolved findings or requested drift detection, `2` execution/configuration error.

## GitHub Action

A **pull request (PR)** presents changes on a separate branch for review. Opening a PR does not update the base branch.

Readme Loop can run after code is pushed. When a README candidate passes the supported checks, the Action creates or updates a **draft PR containing only `README.md`**. It does not approve or merge the PR. Security source-file proposals stay in the report and are excluded from the PR.

No README change means no new PR. Unresolved findings leave the README untouched and produce a report for review.

Add the following workflow to the repository you want to monitor. Pin the Readme Loop Action to a reviewed commit SHA for repeatable runs.

```yaml
name: README suggestions
on:
  push:
    branches-ignore:
      - 'readme-loop/suggestions/**'
  workflow_dispatch:

permissions:
  contents: read

concurrency:
  group: readme-loop-${{ github.ref }}
  cancel-in-progress: true

jobs:
  suggest:
    runs-on: ubuntu-latest
    permissions:
      contents: write
      pull-requests: write
    steps:
      - uses: actions/checkout@v4
        with:
          ref: ${{ github.ref_name }}
          fetch-depth: 0
          persist-credentials: false
      - uses: actions/setup-python@v5
        with:
          python-version: '3.13'
      - uses: berfinhazar/readme-loop@391d59e6e92e8947ecfa5d7d1ca19d95a7718d6e
        with:
          mode: rules
```

The example targets the branch that received the push. Suggestion branches are excluded to prevent a feedback loop. Each base branch has a stable suggestion branch so subsequent proposals can update the same open PR.

GitHub must allow Actions to create pull requests. In repository settings, the relevant option is **Actions → General → Workflow permissions → Allow GitHub Actions to create and approve pull requests**. GitHub groups those capabilities under one setting; this Action never approves PRs. Organization policy may restrict the setting. An administrator must authorize it separately.

To use AI mode, add `OPENAI_API_KEY` as a repository Actions secret, then set `mode: ai` and `openai-api-key: ${{ secrets.OPENAI_API_KEY }}` in the Action's inputs. Do not place the key directly in the workflow. Rule mode requires no model key.

Detailed setup guide in Turkish: [GitHub Actions](docs/GITHUB_ACTIONS.tr.md).

## Scope and limitations

- Checks are static. Repository commands are never executed.
- Secret detection is heuristic. Findings are possible exposures, not confirmed valid credentials. One value may match multiple rules.
- Coverage is limited to 200 supported text files, 256 KB per file, and 5 MB total. Skipped files appear in the JSON report.
- The scanner excludes real `.env` contents. The settings loader reads only the selected local configuration file; the Action does not load the target repository's `.env`.
- Git-index checks do not inspect commit history. Ignore rules cannot remove tracked files or revoke leaked keys.
- Report Markdown has raw HTML and image rendering disabled. Reports load no remote fonts, scripts, or images.
- Python rename checks use the latest commit's `HEAD^..HEAD` evidence. They do not interpret all shell syntax or package entry points.
- Zero findings means the supported checks passed. It does not establish complete documentation accuracy or application security.

Intentionally vulnerable examples and test fixtures may be flagged when scanning this entire source tree. CI runs tests and isolated demos instead of treating fixtures as production code.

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
  automation.py     README proposals in disposable Actions checkouts
  reporting.py      Offline report renderer
  report.css        Responsive report styles
  config.py         Environment settings
  cli.py            CLI and artifact export
examples/           Documentation and security fixtures
tests/              Workflow, automation, and security tests
```

## Next steps

- Analyze document sections affected by a Git diff.
- Validate commands in isolated containers.
- Use reviewer feedback to inform future suggestions.
- Add API-documentation and additional Python-command checks.

## License

[MIT](LICENSE) © Berfin Hazar
