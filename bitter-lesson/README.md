# bitter-lesson

An essay arguing that Sutton's bitter lesson bites hardest while the underlying technology is still improving quickly, that the November and December 2026 evidence says it still is, and that specialised engineering at the capability frontier therefore has a very short shelf life.

## Article

| Article | Status |
| --- | --- |
| [`01-bitter-lesson-still-upon-us/`](01-bitter-lesson-still-upon-us/) | final, 2026-12-19; ships to the site's Essays section as `essays/articles/bitter-lesson-still-upon-us.md` |

`article.md.tmpl` is the only prose file to edit. `scripts/build_article.py` draws the ten figures from `results/` and writes `article.md`, `article.site.md` (the copy that ships, with inline SVG) and `preview.html` (the designed page, for reading here).

## Data

Every figure is redrawn from a source's own published numbers. Each file in `results/` records its source URL, the date it was read and how the values were taken:

- `frontier-loss-and-aeci.json`: pretraining loss and Anthropic's capability index for Anthropic and OpenAI models, read from the data labels of the interactive charts in Anthropic's "Measuring model capabilities for pacing the frontier".
- `bench-the-weights.json`: problems solved and release dates for 19 models, from the paper's tables.
- `freehand-crutch-to-cage.json`: first-party harness against Freehand on Terminal-Bench 4, from the project page.
- `hatchery-dreaming.json`: memory results with and without consolidation, from Hatchery's post.
- `weight-space-programming.json`: Qwen3.5-0.8B before and after GPT-6 Astra edited its weights, from the post's Experiment 8.
- `harness-cost-per-ticket.json`: cost per ticket with and without four anti-patterns, from the bar values in Anthropic's "Unhobbling agent harnesses".
- `model-churn.json`: Vercel's production index quotes and OpenRouter's weekly rankings.

## Build and check

From the workbench root:

```sh
uv run --locked python bitter-lesson/scripts/build_article.py
python3 shared/check_style.py bitter-lesson/01-bitter-lesson-still-upon-us/article.md
```

Open questions, facts to confirm and the source conversation are in [`notes.md`](notes.md).
