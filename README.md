# articles

Code behind Plicara's published research articles. This is the public
counterpart to
[`articles-workbench`](https://github.com/plicara/articles-workbench), which
stays private: drafts are written there, and the code that produced their
numbers is published here once the piece is out.

## Layout

```
<project>/    one folder per project, self-contained
```

A project folder is the whole record of how its numbers were produced, so a
reader who doubts a figure can rerun it:

```
<project>/
  README.md     what the project is, what each script answers, how to run it
  scripts/      the analysis, grouped by the article it belongs to
  results/      machine-readable exports the articles are built from
  pyproject.toml, uv.lock, .python-version
```

One folder per project rather than per article: a series shares its dataset,
its cleaning rules and its helpers, and splitting those across folders would
duplicate them. Scripts are grouped by article inside `scripts/`.

## What's here

| Project | Articles |
|---|---|
| [`gitskills-analysis/`](gitskills-analysis) | The GitSkills series, on 3.8M `SKILL.md` agent-skill files from GitHub. Article 01: what natural language are agent skills written in? |
| [`filter-censorship/`](filter-censorship) | How provider-side content filters corrupt benchmark results. Article 01: a safety filter moved our benchmark by seven places. |
| [`jev-systemone/`](jev-systemone) | TypeSafe's Jev System One model. Article 01: a model that answers in probabilities. Article 02: jev, three use cases, a ton of learnings. |
| [`pi-audit-loop/`](pi-audit-loop) | The evidence behind the Pi Audit Loop article: fixtures, scorer, per-session counts and the v0.4.0 sweep outcomes. Raw session logs are not published. |
| [`bitter-lesson/`](bitter-lesson) | The data behind "the bitter lesson is still upon us": every figure redrawn from the numbers its source published, each with its URL and read date, plus the figure builder. |

Code arrives here only once the piece that uses it is out, so a folder may
cover fewer articles than its series eventually runs to. Until then it lives
in the workbench alongside the draft, so there is one copy of the work
instead of two that drift apart.

## Running anything here

Each project is self-contained and managed with
[uv](https://docs.astral.sh/uv/):

```sh
cd <project>
uv sync --locked
uv run --locked scripts/<script>.py
```

Datasets are not vendored. Each project's README says where its data comes
from and how to fetch it.

## Corrections

If a number here is wrong we would rather know. Open an issue; the analysis
is public precisely so it can be checked.

## License

Code is Apache-2.0; see [LICENSE](LICENSE).
Article text and figures are not covered by that licence; all rights reserved.
Third-party datasets keep their own licences, stated in each project's README.

## Working in this repository

Project metadata and research context live in [.plicara/README.md](.plicara/README.md); agent constraints live in [AGENTS.md](AGENTS.md). Use `make setup` and `make check` for the default local environment and verification. Expensive experiments, model downloads, and publication are separate explicit steps. Project status is authoritative in `.plicara/project.yaml`; no central board update is required.
