#!/usr/bin/env python3
"""Build the article copies, inline figures and local preview.

Every figure is redrawn from a source's own published numbers, saved in
../results/ with the URL and the date it was read. Nothing is simulated.
"""

import base64
import datetime as dt
import html
import json
import math
import re
from pathlib import Path

import markdown

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
ART = ROOT / '01-bitter-lesson-still-upon-us'
RES = ROOT / 'results'
SHARED = ROOT.parent / 'shared'
ESC = html.escape
W = 760

CSS = '''
.bt-fig { margin: 2.4rem 0; padding: 1.35rem 0; border-top: 1px solid var(--pl-rule); border-bottom: 1px solid var(--pl-rule); }
.bt-fig .figlabel { display: block; margin-bottom: 1rem; font: .68rem/1.6 var(--pl-font-mono); letter-spacing: .08em; text-transform: uppercase; color: var(--pl-text-muted); }
.bt-scroll { overflow-x: auto; padding-bottom: .25rem; }
.bt-fig svg { display: block; width: 100%; height: auto; min-width: 600px; }
.bt-fig text { fill: var(--pl-text); font-family: var(--pl-font-body); font-size: 14px; }
.bt-fig .muted { fill: var(--pl-text-muted); }
.bt-fig .tick { font: 12px var(--pl-font-mono); fill: var(--pl-text-muted); }
.bt-fig .panel { font-size: 17px; font-weight: 600; }
.bt-fig .val { font-weight: 600; }
.bt-fig .big { font-size: 46px; font-weight: 600; }
.bt-fig .grid { stroke: var(--pl-rule); stroke-width: 1; fill: none; }
.bt-fig .base { stroke: var(--pl-text-muted); stroke-width: 1; fill: none; }
.bt-fig .lead { stroke: var(--pl-text-muted); stroke-width: 1; fill: none; }
.bt-fig .l1 { stroke: var(--pl-series-1); stroke-width: 2; fill: none; stroke-linejoin: round; stroke-linecap: round; }
.bt-fig .l2 { stroke: var(--pl-series-2); stroke-width: 2; fill: none; stroke-linejoin: round; stroke-linecap: round; }
.bt-fig .f1 { fill: var(--pl-series-1); }
.bt-fig .f2 { fill: var(--pl-series-2); }
.bt-fig .f3 { fill: var(--pl-series-3); }
.bt-fig .ring { stroke: var(--pl-bg); stroke-width: 2; }
.bt-fig .hollow { fill: var(--pl-bg); stroke: var(--pl-series-1); stroke-width: 2; }
.bt-fig .band { fill: var(--pl-series-3); opacity: .25; }
.bt-fig .tile { fill: var(--pl-surface); stroke: var(--pl-rule); }
.bt-fig figcaption { margin-top: 1rem; color: var(--pl-text-muted); font-size: .9rem; line-height: 1.5; }
.bt-fig details { margin-top: .8rem; font-size: .85rem; }
.bt-fig summary { cursor: pointer; font: .7rem var(--pl-font-mono); letter-spacing: .06em; text-transform: uppercase; color: var(--pl-text-muted); }
.bt-fig details table { margin: .6rem 0 0; font-size: .85rem; }
.bt-fig details td, .bt-fig details th { padding: .35rem .5rem; }
@media (max-width: 600px) { .bt-fig { margin: 1.8rem 0; } }
@media print { .bt-scroll { overflow: visible; } .bt-fig svg { min-width: 0; } .bt-fig { break-inside: avoid; } .bt-fig details { display: none; } }
'''


# ---------- drawing helpers ----------

def t(x, y, s, cls='', anchor='start'):
    c = f' class="{cls}"' if cls else ''
    return f'<text x="{x:.1f}" y="{y:.1f}"{c} text-anchor="{anchor}">{ESC(str(s))}</text>'


def ln(x1, y1, x2, y2, cls='grid'):
    return f'<path d="M{x1:.1f} {y1:.1f} L{x2:.1f} {y2:.1f}" class="{cls}"/>'


def poly(pts, cls):
    return '<path d="' + ' '.join(f'{"M" if i == 0 else "L"}{x:.1f} {y:.1f}' for i, (x, y) in enumerate(pts)) + f'" class="{cls}"/>'


def dot(x, y, cls, tip, r=4.5, shape='circle'):
    if shape == 'square':
        mark = f'<rect x="{x - r:.1f}" y="{y - r:.1f}" width="{2 * r:.1f}" height="{2 * r:.1f}" rx="1" class="{cls} ring"/>'
    else:
        mark = f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" class="{cls} ring"/>'
    hit = f'<circle cx="{x:.1f}" cy="{y:.1f}" r="11" fill="transparent"/>'
    return f'<g><title>{ESC(tip)}</title>{mark}{hit}</g>'


def hbar(x0, x1, y, h, cls, tip):
    """Horizontal bar from baseline x0 to data end x1: square at the baseline, 4px rounded data end."""
    r = min(4, abs(x1 - x0) / 2, h / 2)
    top, bot = y - h / 2, y + h / 2
    if x1 >= x0:
        d = f'M{x0:.1f} {top:.1f} H{x1 - r:.1f} Q{x1:.1f} {top:.1f} {x1:.1f} {top + r:.1f} V{bot - r:.1f} Q{x1:.1f} {bot:.1f} {x1 - r:.1f} {bot:.1f} H{x0:.1f} Z'
    else:
        d = f'M{x0:.1f} {top:.1f} H{x1 + r:.1f} Q{x1:.1f} {top:.1f} {x1:.1f} {top + r:.1f} V{bot - r:.1f} Q{x1:.1f} {bot:.1f} {x1 + r:.1f} {bot:.1f} H{x0:.1f} Z'
    return f'<g><title>{ESC(tip)}</title><path d="{d}" class="{cls}"/></g>'


def legend(x, y, items):
    out, cx = [], x
    for kind, cls, label in items:
        if kind == 'line':
            out.append(ln(cx, y - 4, cx + 18, y - 4, cls) + f'<circle cx="{cx + 9}" cy="{y - 4}" r="4" class="{cls.replace("l", "f")} ring"/>')
            cx += 26
        elif kind == 'square':
            out.append(f'<rect x="{cx}" y="{y - 8.5}" width="9" height="9" rx="1" class="{cls}"/>')
            cx += 15
        elif kind == 'hollow':
            out.append(f'<circle cx="{cx + 4}" cy="{y - 4}" r="4" class="hollow"/>')
            cx += 15
        else:
            out.append(f'<circle cx="{cx + 4}" cy="{y - 4}" r="4.5" class="{cls}"/>')
            cx += 15
        out.append(t(cx, y, label, 'muted'))
        cx += 8.2 * len(label) + 22
    return ''.join(out)


def table(headers, rows):
    head = ''.join(f'<th>{ESC(h)}</th>' for h in headers)
    body = ''.join('<tr>' + ''.join(f'<td>{ESC(str(c))}</td>' for c in r) + '</tr>' for r in rows)
    return f'<details><summary>Data</summary><div class="al-table-scroll"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div></details>'


def figure(n, title, caption, content, height, data):
    return (f'<figure class="pl-fig bt-fig" id="figure-{n}">\n<span class="figlabel">Figure {n}. {ESC(title)}</span>\n'
            f'<div class="bt-scroll" tabindex="0" role="region" aria-label="{ESC(title)}">'
            f'<svg viewBox="0 0 {W} {height}" role="img" aria-label="{ESC(caption)}">{content}</svg></div>\n'
            f'<figcaption>{ESC(caption)}</figcaption>\n{data}\n</figure>')


MONTHS = {m: i for i, m in enumerate(['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'])}


def year_of(label):
    m, y = label.split()
    return int(y) + (MONTHS[m] + .5) / 12


def day_of(iso):
    return dt.date.fromisoformat(iso).toordinal()


def load(name):
    return json.loads((RES / name).read_text())


# ---------- figures ----------

def fig_loss():
    d = load('frontier-loss-and-aeci.json')['pretraining_loss']
    H, top, bot = 400, 74, 350
    out = [legend(0, 22, [('line', 'l1', 'released, lowest loss so far'), ('dot', 'f3', 'other released'), ('dot', 'f2', 'internal or unreleased')])]
    panels = [('anthropic', 'Anthropic', 0, (0.22, 0.32), [0.22, 0.24, 0.26, 0.28, 0.30, 0.32]),
              ('openai', 'OpenAI', 392, (0.70, 1.00), [0.70, 0.80, 0.90, 1.00])]
    rows = []
    for key, name, ox, (lo, hi), ticks in panels:
        x0, x1 = ox + 44, ox + 262
        X = lambda yr: x0 + (yr - 2022) / 5 * (x1 - x0)
        Y = lambda v: bot - (math.log(v) - math.log(lo)) / (math.log(hi) - math.log(lo)) * (bot - top)
        out.append(t(ox, 56, name, 'panel'))
        out.append(t(ox + 80 if key == 'openai' else ox + 100, 56, 'loss on its own codebase, log scale', 'muted'))
        for v in ticks:
            out.append(ln(x0, Y(v), x1, Y(v)))
            out.append(t(x0 - 6, Y(v) + 4, f'{v:.2f}', 'tick', 'end'))
        out.append(ln(x0, bot, x1, bot, 'base'))
        for yr in (2022, 2024, 2026):
            out.append(t(X(yr), bot + 18, yr, 'tick', 'middle'))
        pts = d[key]
        frontier_groups = ('Released, lowest loss so far',) if key == 'anthropic' else ('Released models',)
        released = sorted([p for p in pts if p['group'] in frontier_groups], key=lambda p: year_of(p['date']))
        best, step = 9, []
        for p in released:
            if p['loss'] < best - 1e-9 or not step:
                best = p['loss']
                step.append(p)
        line = []
        for p in step:
            if line:
                line.append((X(year_of(p['date'])), line[-1][1]))
            line.append((X(year_of(p['date'])), Y(p['loss'])))
        out.append(poly(line, 'l1'))
        step_ids = {id(p) for p in step}
        for p in sorted(pts, key=lambda p: year_of(p['date'])):
            internal = p['group'].startswith(('Internal', 'Unreleased'))
            cls = 'f2' if internal else ('f1' if id(p) in step_ids else 'f3')
            x, y = X(year_of(p['date'])), Y(p['loss'])
            out.append(dot(x, y, cls, f"{name} · {p['model']}: {p['loss']:.3f} ({p['date']})"))
            rows.append([name, p['model'], p['date'], f"{p['loss']:.3f}", p['group']])
        first, last_rel = step[0], step[-1]
        last_int = [p for p in pts if p['group'].startswith(('Internal', 'Unreleased'))]
        last_int = max(last_int, key=lambda p: year_of(p['date']))
        out.append(t(X(year_of(first['date'])) - 4, Y(first['loss']) - 12, f"{first['model']} {first['loss']:.3f}"))
        lx = x1 + 12
        ly1, ly2 = Y(last_rel['loss']), Y(last_int['loss'])
        if ly2 - ly1 < 30:
            ly1, ly2 = (ly1 + ly2) / 2 - 15, (ly1 + ly2) / 2 + 15
        for p, ly in ((last_rel, ly1), (last_int, ly2)):
            px, py = X(year_of(p['date'])), Y(p['loss'])
            out.append(ln(px + 6, py, lx - 3, ly - 4, 'lead'))
            label = 'Unreleased' if key == 'openai' and p is last_int else ('Internal' if p is last_int else p['model'])
            out.append(t(lx, ly - 7, label))
            out.append(t(lx, ly + 9, f"{p['loss']:.3f}", 'val'))
    caption = ('Pretraining loss over time, redrawn from the values in Figure 1 of Anthropic\'s post, which also reproduces OpenAI\'s curve. '
               'Each lab measures loss on its own codebase, so heights are not comparable between the two panels, only shapes. '
               'Lower is better. OpenAI\'s curve fell further in 2026 than in the previous three and a half years.')
    return figure(1, 'Pretraining loss over time at Anthropic and OpenAI', caption, ''.join(out), H,
                  table(['Lab', 'Model', 'Date', 'Loss', 'Group'], rows))


def fig_aeci():
    d = load('frontier-loss-and-aeci.json')['aeci']
    H, top, bot, x0, x1 = 380, 60, 330, 48, 515
    lo, hi = 110, 190
    X = lambda yr: x0 + (yr - 2023.3) / (2027 - 2023.3) * (x1 - x0)
    Y = lambda v: bot - (v - lo) / (hi - lo) * (bot - top)
    out = [legend(0, 22, [('line', 'l1', 'Anthropic'), ('square', 'f2', 'OpenAI'), ('hollow', '', 'Anthropic internal'), ('dot', 'f3', 'Anthropic, other')])]
    for v in range(120, 191, 10):
        out.append(ln(x0, Y(v), x1, Y(v)))
        out.append(t(x0 - 6, Y(v) + 4, v, 'tick', 'end'))
    out.append(t(0, 46, 'Anthropic ECI (capability index)', 'muted'))
    for yr in (2024, 2025, 2026):
        out.append(t(X(yr), bot + 18, yr, 'tick', 'middle'))
    rows = []
    a = sorted(d['anthropic'], key=lambda p: year_of(p['date']))
    o = sorted(d['openai'], key=lambda p: year_of(p['date']))
    top_a = [p for p in a if p['group'] == 'top released models']
    out.append(poly([(X(year_of(p['date'])), Y(p['aeci'])) for p in top_a], 'l1'))
    out.append(poly([(X(year_of(p['date'])), Y(p['aeci'])) for p in o], 'l2'))
    for p in o:
        out.append(dot(X(year_of(p['date'])), Y(p['aeci']), 'f2', f"OpenAI · {p['model']}: {p['aeci']} ({p['date']})", 4, 'square'))
        rows.append(['OpenAI', p['model'], p['date'], p['aeci'], 'top released'])
    for p in a:
        g = p['group']
        x, y = X(year_of(p['date'])), Y(p['aeci'])
        tip = f"Anthropic · {p['model']}: {p['aeci']} ({p['date']})"
        if g.startswith('internal'):
            out.append(f'<g><title>{ESC(tip)}</title><circle cx="{x:.1f}" cy="{y:.1f}" r="4.5" class="hollow"/><circle cx="{x:.1f}" cy="{y:.1f}" r="11" fill="transparent"/></g>')
        else:
            out.append(dot(x, y, 'f1' if g == 'top released models' else 'f3', tip))
        rows.append(['Anthropic', p['model'], p['date'], p['aeci'], g])
    ends = [(a[-1], 'Anthropic internal', a[-1]['aeci']), (top_a[-1], 'Anthropic, ' + top_a[-1]['model'], top_a[-1]['aeci']), (o[-1], 'OpenAI, ' + o[-1]['model'], o[-1]['aeci'])]
    lys = [Y(186.3) - 6, Y(179.4) + 4, Y(176.4) + 22]
    for (p, label, v), ly in zip(ends, lys):
        px, py = X(year_of(p['date'])), Y(v)
        out.append(ln(px + 7, py, x1 + 14, ly - 4, 'lead'))
        out.append(t(x1 + 18, ly, f'{label} {v}'))
    caption = ('Anthropic\'s internal version of the Epoch Capabilities Index over time, redrawn from Figure 2 of Anthropic\'s post. '
               'Claude models are tested at their best internal settings and OpenAI models at public settings, so the two lines are not like-for-like. '
               'The axis starts at 110. Neither line has flattened.')
    return figure(2, 'Capability index over time at Anthropic and OpenAI', caption, ''.join(out), H,
                  table(['Lab', 'Model', 'Date', 'AECI', 'Group'], rows))


def fig_bench():
    d = load('bench-the-weights.json')['models']
    H, top, bot, x0, x1 = 380, 50, 330, 48, 690
    d0, d1 = day_of('2026-07-15'), day_of('2026-11-25')
    X = lambda iso: x0 + (day_of(iso) - d0) / (d1 - d0) * (x1 - x0)
    Y = lambda v: bot - v / 80 * (bot - top)
    out = [f'<rect x="{x0}" y="{top}" width="{X("2026-09-01") - x0:.1f}" height="{bot - top}" class="band"/>',
           t(x0 + 8, top + 18, 'Before September:', 'muted'), t(x0 + 8, top + 36, 'no model solves', 'muted'),
           t(x0 + 8, top + 54, 'more than 1 of 42', 'muted')]
    for v in range(0, 81, 20):
        out.append(ln(x0, Y(v), x1, Y(v), 'grid' if v else 'base'))
        out.append(t(x0 - 6, Y(v) + 4, f'{v}%', 'tick', 'end'))
    out.append(t(0, 30, 'Share of the 42 problems solved (75% recovery or more)', 'muted'))
    for iso, lab in (('2026-08-01', 'Aug'), ('2026-09-01', 'Sep'), ('2026-10-01', 'Oct'), ('2026-11-01', 'Nov')):
        out.append(t(X(iso), bot + 18, lab, 'tick', 'middle'))
    ms = sorted(d, key=lambda m: m['released'])
    best, step = -1, []
    for m in ms:
        if m['solved_pct'] > best:
            best = m['solved_pct']
            step.append(m)
    line = []
    for m in step:
        if line:
            line.append((X(m['released']), line[-1][1]))
        line.append((X(m['released']), Y(m['solved_pct'])))
    line.append((x1, line[-1][1]))
    out.append(poly(line, 'l1'))
    on_step = {m['model'] for m in step}
    for m in ms:
        out.append(dot(X(m['released']), Y(m['solved_pct']), 'f1' if m['model'] in on_step else 'f3',
                       f"{m['model']} ({m['provider']}, {m['harness']}), released {m['released']}: {m['solved_pct']}% solved"))
    for name, dx, dy, anchor in (('GPT-6 Astra', 8, -10, 'start'), ('GPT-6.2 Astra', -10, 4, 'end'), ('Gemini 4 Neon', -10, 20, 'end')):
        m = next(m for m in ms if m['model'] == name)
        out.append(t(X(m['released']) + dx, Y(m['solved_pct']) + dy, f"{name} {round(m['solved_pct'])}%", '', anchor))
    caption = ('Bench the Weights: each of 19 models is a dot at its release date, and the line steps up each time a model beats the best so far. '
               'Repairing a deliberately broken neural network in weight space went from essentially impossible in summer to 73% with GPT-6.2 Astra on 17 November. '
               'Values from the paper\'s results and release-date tables.')
    rows = [[m['model'], m['provider'], m['released'], f"{m['solved_pct']}%", f"{m['recovery_pct']}%"] for m in ms]
    return figure(3, 'Bench the Weights, problems solved against release date', caption, ''.join(out), H,
                  table(['Model', 'Provider', 'Released', 'Solved', 'Mean recovery'], rows))


def tiles(n, title, caption, items, rows):
    H, out, w, gap = 200, [], (W - 2 * 16) / 3, 16
    for i, (big, lines) in enumerate(items):
        x = i * (w + gap)
        out.append(f'<rect x="{x:.1f}" y="4" width="{w:.1f}" height="{H - 8}" rx="4" class="tile"/>')
        out.append(t(x + 20, 66, big, 'big'))
        for k, l in enumerate(lines):
            out.append(t(x + 20, 104 + k * 20, l, 'muted'))
    return figure(n, title, caption, ''.join(out), H, table(['Figure', 'What it measures', 'Source'], rows))


def fig_anthropic_tiles():
    src = 'claude.dev, Unhobbling agent harnesses, 8 December 2026'
    return tiles(4, 'What Anthropic took out of its own systems',
                 'Three changes Anthropic describes making to its own systems as models improved. From Lance Martin\'s "Unhobbling agent harnesses".',
                 [('80%+', ['of Claude Code\'s system prompt', 'removed for Opus 5 and Fable 5,', 'with no measurable loss']),
                  ('1/3', ['of the output tokens on the later', 'Fermat run, with git and SQL in', 'place of a coordination platform']),
                  ('~1,000', ['agents coordinated by an early', 'Fable 5.2 through a database', 'it was not told how to use'])],
                 [['80%+', 'Share of Claude Code\'s system prompt removed for Opus 5 and Fable 5', src],
                  ['1/3', 'Output tokens of the later Fermat\'s Last Theorem run relative to the earlier one', src],
                  ['~1,000', 'Size of the agent team in the later Fermat run', src]])


def diverging(rows, x0, x1, y0, scale_max, fmt, title, unit):
    zero = (x0 + x1) / 2
    X = lambda v: zero + v / scale_max * (x1 - x0) / 2
    out = [t(0, y0, title, 'panel'), t(0, y0 + 20, unit, 'muted')]
    y = y0 + 52
    first_y = y - 16
    for label, sub, v in rows:
        cls = 'f2' if v > 0 else 'f1'
        out.append(t(x0 - 12, y + 1, label, '', 'end'))
        if sub:
            out.append(t(x0 - 12, y + 16, sub, 'tick', 'end'))
        out.append(hbar(zero, X(v), y - 3, 14, cls, f'{label}{" · " + sub if sub else ""}: {fmt(v)}'))
        out.append(t(X(v) + (6 if v >= 0 else -6), y + 2, fmt(v), 'val', 'start' if v >= 0 else 'end'))
        y += 36 if sub else 30
    out.append(ln(zero, first_y, zero, y - 14, 'base'))
    return ''.join(out), y


def fig_crutch():
    fh = load('freehand-crutch-to-cage.json')['pairs']
    hy = load('hatchery-dreaming.json')
    order = ['GPT-6 Sol', 'GPT-6-astra', 'Claude Sonnet 5.5', 'Claude Opus 5.5', 'DeepSeek V4.1 Flash', 'Gemini 4 Carbon']
    rows_a = []
    for name in order:
        p = next(p for p in fh if p['model'] == name)
        rows_a.append((name, f"{p['family_harness']} · {p['tier']}", round(p['first_party'] - p['freehand'], 1)))
    legend_row = legend(0, 22, [('square', 'f2', 'the structure helps'), ('square', 'f1', 'the structure stops helping or hurts')])
    a, y = diverging(rows_a, 250, 700, 62, 10, lambda v: f'{v:+.1f}'.replace('-', '\u2212'), 'Agent harnesses (Freehand)',
                     'Lab\'s own harness minus Freehand on Terminal-Bench 4, points')
    order_b = sorted(hy['models'], key=lambda m: m['raw_logs'])
    rows_b = [(m['model'], '', hy['wiki_gain_as_published'][m['model']]) for m in order_b]
    b, y2 = diverging(rows_b, 250, 700, y + 24, 0.25, lambda v: f'{v:+.3f}'.replace('-', '\u2212'), 'Agent memory (Hatchery)',
                      'Gain from adding dreaming to raw logs, mean reward; weakest model first')
    caption = ('Top: the same first-party harness against Freehand\'s minimal one, with only the model changing. Each family\'s harness wins on its smaller model and loses on its frontier model. '
               'Bottom: what offline memory consolidation ("dreaming") adds on top of searchable raw logs, ordered by how well each model does with raw logs alone. '
               'Data from the Freehand project page and Hatchery\'s post.')
    rows = [[n, s, f'{v:+.1f} points'] for n, s, v in rows_a] + [[n, 'Hatchery, CL-Bench database_exploration', f'{v:+.3f} mean reward'] for n, _, v in rows_b]
    return figure(5, 'The same structure helps weaker models and stops helping stronger ones', caption, legend_row + a + b, y2 - 4,
                  table(['Model', 'Setting', 'Effect of the structure'], rows))


def fig_openrouter():
    d = load('model-churn.json')['openrouter']['top'][:8]
    H, x0, x1, y0 = 330, 230, 650, 50
    X = lambda v: x0 + v / 75 * (x1 - x0)
    out = [t(0, 24, 'Tokens processed on OpenRouter in the week to 10 December 2026, trillions', 'muted')]
    for v in (0, 25, 50, 75):
        out.append(ln(X(v), y0 - 10, X(v), y0 + 8 * 32 - 8, 'grid' if v else 'base'))
        out.append(t(X(v), y0 + 8 * 32 + 8, v, 'tick', 'middle'))
    for i, m in enumerate(d):
        y = y0 + i * 32 + 6
        out.append(t(x0 - 12, y + 5, m['model'], '', 'end'))
        out.append(hbar(X(0), X(m['tokens_trillions']), y, 16, 'f1', f"#{m['rank']} {m['model']} ({m['author']}): {m['tokens_trillions']}T tokens"))
        out.append(t(X(m['tokens_trillions']) + 6, y + 5, f"{m['tokens_trillions']}T", 'val'))
    caption = ('The eight most used models on OpenRouter by tokens processed in the week to 10 December 2026, read from its public rankings page. '
               'Cheap open-weight models lead by a wide margin; Claude Opus 5.5 is the top frontier model, in fourth place.')
    rows = [[m['rank'], m['model'], m['author'], f"{m['tokens_trillions']}T", '' if m['change_pct'] is None else f"{m['change_pct']:+d}%"] for m in load('model-churn.json')['openrouter']['top']]
    return figure(6, 'The most used models on OpenRouter this week', caption, ''.join(out), H,
                  table(['Rank', 'Model', 'Author', 'Tokens', 'Change on previous week'], rows))


def fig_vercel():
    src = 'Vercel, AI Gateway production index, November 2026'
    return tiles(7, 'How fast teams change models',
                 'From Vercel\'s November production index of traffic through its AI Gateway. Teams are those running at least 10 million tokens a month.',
                 [('~6 weeks', ['usage half-life of an AI model:', 'labs are only as good as', 'their latest model']),
                  ('~1 in 2', ['teams changed their most-used', 'model in October']),
                  ('6 in 10', ['of the teams that changed', 'moved to a different lab'])],
                 [['~6 weeks', 'Usage half-life of AI models', src],
                  ['~1 in 2', 'Teams that changed their most-used model in October', src],
                  ['6 in 10', 'Of those, teams that moved to a different lab', src]])


def fig_weights():
    d = load('weight-space-programming.json')
    H, x0, x1, y0 = 330, 130, 640, 78
    X = lambda v: x0 + v / 100 * (x1 - x0)
    out = [legend(0, 22, [('square', 'f3', 'Qwen3.5-0.8B as released'), ('square', 'f1', 'after GPT-6 Astra edited its weights')]),
           t(0, 50, 'Share of problems solved', 'muted')]
    for v in (0, 25, 50, 75, 100):
        out.append(ln(X(v), y0 - 12, X(v), y0 + 3 * 74 - 22, 'grid' if v else 'base'))
        out.append(t(X(v), y0 + 3 * 74 - 4, f'{v}%', 'tick', 'middle'))
    rows = []
    for i, b in enumerate(d['benchmarks']):
        y = y0 + i * 74 + 14
        out.append(t(x0 - 14, y + 18, b['benchmark'], 'panel', 'end'))
        out.append(hbar(X(0), X(b['base_pct']), y, 20, 'f3', f"{b['benchmark']}, base model: {b['base_pct']}%"))
        out.append(t(X(b['base_pct']) + 7, y + 5, f"{b['base_pct']}%", 'val'))
        out.append(hbar(X(0), X(b['edited_pct']), y + 26, 20, 'f1', f"{b['benchmark']}, edited model: {b['edited_pct']}%"))
        out.append(t(X(b['edited_pct']) + 7, y + 31, f"{b['edited_pct']}%", 'val'))
        rows.append([b['benchmark'], f"{b['base_pct']}%", f"{b['edited_pct']}%"])
    caption = ('Sparks of Weight-Space Programming: GPT-6 Astra changed 131,072 of the 0.8 billion weights in Qwen3.5-0.8B (0.016%) directly, with no gradient descent and no training run. '
               'The edit was built to stop reasoning loops, and the small model improved on all three benchmarks the post reports in its table. Values from the post\'s Experiment 8, after 50 forward passes.')
    return figure(8, 'A 0.016% edit to a small model\'s weights', caption, ''.join(out), H,
                  table(['Benchmark', 'Base model', 'After the edit'], rows))


def fig_ladder():
    d = load('frontier-loss-and-aeci.json')['pretraining_loss']['openai']
    lo_, hi_ = 0.64, 1.0
    H, x0, x1, axis = 340, 40, 720, 262
    X = lambda v: x0 + (hi_ - v) / (hi_ - lo_) * (x1 - x0)
    out = [t(0, 20, 'OpenAI pretraining loss (log-perplexity), lower is to the right', 'muted')]
    out.append(f'<rect x="{X(0.70):.1f}" y="{axis - 10}" width="{X(0.68) - X(0.70):.1f}" height="20" class="band"/>')
    out.append(ln(x0, axis, x1, axis, 'base'))
    for v in (1.0, 0.9, 0.8, 0.7):
        out.append(ln(X(v), axis - 5, X(v), axis + 5, 'base'))
        out.append(t(X(v), axis + 24, f'{v:.2f}', 'tick', 'middle'))
    marks = [(0.99, 'Fluent', 'conversation', '', 40, 'start'),
             (0.91, 'Chain-of-thought', 'reasoning that', 'actually helps', 100, 'start'),
             (0.80, 'Transformative in', 'cybersecurity and', 'mathematics', 160, 'end'),
             (0.76, 'Groundbreaking results', 'on open problems', 'in mathematics', 40, 'start'),
             (0.69, 'New capabilities,', 'not yet known', '(a prediction)', 160, 'middle')]
    rows = []
    for v, a, b, c, y, anchor in marks:
        x = X(v)
        tx = x - 4 if anchor == 'end' else (x + 4 if anchor == 'start' else x)
        lines = [l for l in (a, b, c) if l]
        for k, l in enumerate(lines):
            out.append(t(tx, y + k * 17, l, 'val' if k == 0 else '', anchor))
        out.append(ln(x, y + (len(lines) - 1) * 17 + 8, x, axis - 4, 'lead'))
        rows.append([f"{'below ' if v == 0.80 else 'about '}{v:.2f}" if v != 0.69 else 'about 0.68 to 0.70', ' '.join(lines)])
    models = [('GPT-5.2', 0.888, 'f3', 'middle'), ('GPT-6.2 Astra', 0.761, 'f1', 'end'), ('Unreleased model', 0.732, 'f2', 'start')]
    for name, v, cls, anchor in models:
        p = next(p for p in d if p['model'] == name)
        x = X(p['loss'])
        out.append(dot(x, axis, cls, f"OpenAI \u00b7 {p['model']}: {p['loss']:.3f} ({p['date']})", 5.5))
        out.append(ln(x, axis + 10, x, axis + 40, 'lead'))
        out.append(t(x + (-4 if anchor == 'end' else 4 if anchor == 'start' else 0), axis + 56, f"{p['model']} {p['loss']:.3f}", '', anchor))
    caption = ('What Pachocki says showed up at each level of OpenAI\'s pretraining loss, from \"Perplexity and Intelligence\" (22 November 2026), with three of OpenAI\'s own models placed on the same axis from Anthropic\'s Figure 1. '
               'The shaded band is a prediction, not an observation: he writes that he does not know what those capabilities will be.')
    return figure(9, 'What showed up as the loss fell', caption, ''.join(out), H,
                  table(['Log-perplexity', 'What showed up'], rows + [[f"{next(p for p in d if p['model'] == n)['loss']:.3f}", n] for n, _, _, _ in models]))


def fig_costs():
    d = load('harness-cost-per-ticket.json')['patterns']
    H, x0, x1, y0 = 330, 230, 600, 54
    X = lambda v: x0 + v / 4 * (x1 - x0)
    out = [legend(0, 22, [('square', 'f3', 'without it'), ('square', 'f2', 'with it')]),
           t(0, 46, 'Cost per ticket on a toy support-desk benchmark, US cents', 'muted')]
    for v in (0, 1, 2, 3, 4):
        out.append(ln(X(v), y0 + 8, X(v), y0 + 4 * 62 - 8, 'grid' if v else 'base'))
        out.append(t(X(v), y0 + 4 * 62 + 8, v, 'tick', 'middle'))
    rows = []
    for i, p in enumerate(d):
        y = y0 + i * 62 + 26
        out.append(t(x0 - 14, y + 18, p['pattern'], '', 'end'))
        out.append(hbar(X(0), X(p['without_cents']), y, 16, 'f3', f"{p['pattern']}, without: {p['without_cents']:.2f} cents"))
        out.append(t(X(p['without_cents']) + 6, y + 5, f"{p['without_cents']:.2f}", 'val'))
        out.append(hbar(X(0), X(p['with_cents']), y + 22, 16, 'f2', f"{p['pattern']}, with: {p['with_cents']:.2f} cents"))
        out.append(t(X(p['with_cents']) + 6, y + 27, f"{p['with_cents']:.2f}  (+{p['pct']}%)", 'val'))
        rows.append([p['pattern'], f"{p['without_cents']:.2f}", f"{p['with_cents']:.2f}", f"+{p['pct']}%"])
    caption = ('What four of the instructions Anthropic now tells developers to drop cost per ticket, as reported in \"Unhobbling agent harnesses\". '
               'These come from a small toy benchmark in which Anthropic planted the anti-patterns itself, and it describes them as illustrative, so read the direction, not the sizes.')
    return figure(10, 'What the old advice cost per ticket', caption, ''.join(out), H,
                  table(['Instruction', 'Without (cents)', 'With (cents)', 'Increase'], rows))


def renumber(fig, old, new):
    fig = fig.replace(f'id="figure-{old}"', f'id="figure-{new}"', 1)
    return fig.replace(f'>Figure {old}.', f'>Figure {new}.', 1)


def main():
    template = (ART / 'article.md.tmpl').read_text()
    template_text = template
    figures = {1: fig_loss(), 2: fig_aeci(), 3: fig_bench(), 4: fig_anthropic_tiles(), 5: fig_crutch(), 6: fig_openrouter(), 7: fig_vercel(), 8: fig_weights(), 9: fig_ladder(), 10: fig_costs()}
    order = [int(n) for n in re.findall(r'\[FIG-(\d+):', template_text)]
    assert sorted(order) == sorted(figures), 'every figure must be placed exactly once'
    number = {fid: i + 1 for i, fid in enumerate(order)}
    figures = {fid: renumber(f, fid, number[fid]) for fid, f in figures.items()}
    (ART / 'article.md').write_text(template)
    site = re.sub(r'\[FIG-(\d+):[^\]]+\]', lambda m: figures[int(m[1])], template)
    assert '[FIG-' not in site
    front, body = site[4:].split('\n---\n', 1)
    css_block = '\n'.join('  ' + l for l in CSS.strip().splitlines())
    (ART / 'article.site.md').write_text(f'---\n{front}\n---\n\n<style>\n{css_block}\n</style>\n{body}')
    meta = dict(l.split(': ', 1) for l in front.splitlines())
    rendered = markdown.markdown(body, extensions=['extra'], output_format='html5')
    rendered = rendered.replace('href="/essays/', 'href="https://plicara.ai/essays/').replace('href="/research/', 'href="https://plicara.ai/research/')
    faces = ''
    for family, filename, weights in [('Hedvig Letters Serif', 'hedvig-letters-serif', '400'), ('Figtree', 'figtree', '300 900'), ('JetBrains Mono', 'jetbrains-mono-400', '400')]:
        encoded = base64.b64encode((SHARED / f'brand/{filename}.woff2').read_bytes()).decode()
        faces += f'@font-face{{font-family:"{family}";font-weight:{weights};src:url(data:font/woff2;base64,{encoded}) format("woff2");}}\n'
    tokens = (SHARED / 'brand/tokens.css').read_text()
    preview_css = (SHARED / 'preview.css').read_text()
    preview = f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{ESC(meta['title'])} · Plicara draft</title><style>{faces}{tokens}{preview_css}{CSS}</style></head>
<body><header class="preview-nav"><span>plicara labs</span><span>essays / working draft</span></header>
<main><header class="article-head"><p class="eyebrow">essay · ai</p><h1>{ESC(meta['title'])}</h1>
<p class="standfirst">{ESC(meta['summary'])}</p><p class="byline">{ESC(meta['author'])} · {ESC(meta['date'])} · unpublished draft</p></header>
<div class="article-body">{rendered}</div></main><footer>plicara labs · article workbench</footer></body></html>'''
    (ART / 'preview.html').write_text(preview)
    print(f'Built article.md, article.site.md and preview.html ({len(figures)} figures).')


if __name__ == '__main__':
    main()
