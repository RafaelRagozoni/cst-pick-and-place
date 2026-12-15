"""Facts and charts of a comparison deck (the standard of 08/12, code_notes entry 64): the deck's
strategies, nine seeds each, episodes 0-1999, every target value per window of 100 episodes.

    cd ~/Mestrado/Simulation
    python3 tools/comparison_measures.py slides/mudancas/<deck>    # once: the logs -> episodios.json.gz
    python3 tools/comparison_facts.py slides/mudancas/<deck>       # fatos.json and graficos/*.svg
    python3 tools/comparison_slides.py slides/mudancas/<deck>      # the slides

The strategies (key, name, colour, what it is, batches) come from the deck's estrategias.json. A deck
with slides of its own keeps a fatos.py that calls build() and adds its facts to the same sheet
before writing it (one fatos.json per deck).

Reads episodios.json.gz (comparison_measures.py: one row per episode) and writes fatos.json and
graficos/*.svg, which comparison_slides.py puts inline in the slides (inline, so a click on the
legend can fade lines). Every number on a chart and in a fact comes from that file or from each
seed's run.json.

The standard, as the user set it on 08/12 (vault memory run-comparison-standard):
  counts   (tasks completed, stages completed, collisions, drops, bounces) per window of 100 per seed;
           across the seeds: the total, the median, the best seed and the worst seed. The mean is the
           total / 9, the same line, so it is left out. Beside them, the run's total per strategy and,
           when there is one, the most it could be (every episode of every seed).
  values   (steps per stage, steps to complete the task, energy, precision): each seed's median over
           its episodes in the window that have the value; across the seeds that have one: the median,
           the mean, the best seed and the worst seed. A seed without a value in a window is left out
           of that window; the slide names the seeds that never had one. Beside them, the whole run:
           the median of the seeds, each with the median of all its episodes.
  split    the steps of stages 1-3 also split by how the episode ended: with the task completed or
           not (a click on the legend shows them, one strategy at a time).
Every line ends in a label with its last window's value. A dashed line marks where a panel's lines
settle: the first window from which every strategy stays within 15% of the median of the rest of its
run, for at least 5 windows (soma, mediana and media panels only).

Colours: each strategy keeps its colour from deck to deck (base orange, os dois purple, ...); a new
one gets a hue checked against the others under protan/deutan/tritan simulation (the dataviz
validator, --pairs all) before it goes into estrategias.json.
"""
import argparse
import gzip
import json
import math
import os
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import comparison_measures as measures          # noqa: E402
import slide_facts as sf                        # noqa: E402

SIM = measures.SIM                              # the runs' checkout (main)
SIM_CHECKOUT = os.path.dirname(HERE)            # this checkout, where the slides are
CHARTS_FOLDER = 'graficos'
FACTS_FILE = 'fatos.json'
N_SEEDS, N_EPISODES, WINDOW = 9, 2000, 100
N_WINDOWS = N_EPISODES // WINDOW
SETTLE_TOL, SETTLE_MIN = 0.15, 5
SRC = ('comparison_measures.py → episodios.json.gz (logs das estratégias), agregado por '
       'comparison_facts.py')


def strategies_of(deck_dir):
    """[(key, name, colour, what it is)], in the deck's order."""
    return [(s['chave'], s['nome'], s['cor'], s['descricao'])
            for s in measures.read_strategies(deck_dir)['estrategias']]


SURFACE, GRID, INK, INK2, INK3 = '#fbfbf9', '#e4e3de', '#141a26', '#4d5260', '#7b7f8a'


def stage_steps(stage, before):
    """Steps from the end of `before` (the episode start if None) to the first completion of
    `stage`, in an episode that completed both."""
    def get(row):
        end = row['stage'][stage]
        start = 0 if before is None else row['stage'][before]
        if end is None or start is None or end < start:
            return None
        return end - start
    return get


def when_success(field):
    return lambda row: row[field] if row['success'] else None


def stage_done(stage):
    return lambda row: int(row['stage'][stage] is not None)


STAGE = {1: 'chegar ao cubo', 2: 'pegar o cubo', 3: 'transporte do cubo', 4: 'posicionar o cubo'}


def target(key, kind, better, eyebrow, title, lead, box, get, unit=None, cap=None, split=False,
           decimals=0):
    """kind: 'count' (added per window) or 'value' (median per window); better: 'max' or 'min';
    eyebrow: after "Comparação · "; title: None leaves the slide without one; lead + box: the target
    box; unit and cap: the most a seed can reach in a window ('window' for counts of episodes,
    'limit' for the step limit, 'radius' for the success radius); split: also by task completed."""
    return dict(key=key, kind=kind, better=better, eyebrow=eyebrow, title=title, lead=lead, box=box,
                get=get, unit=unit, cap=cap, split=split, decimals=decimals)


TARGETS = [
    target('tarefas', 'count', 'max', 'Tarefa', 'Tarefas completas', 'Tarefas completas',
           'o cubo levado até o pad e solto, parado em cima dele (o teste de sucesso estrito do BAS-01).',
           lambda r: int(r['success']), unit='tarefas', cap='window'),
    target('etapa1', 'count', 'max', 'Etapa 1', None, 'Etapa 1 – ' + STAGE[1],
           'episódios em que a garra chegou ao cubo (a etapa reach) pelo menos uma vez.',
           stage_done('reach'), unit='episódios', cap='window'),
    target('etapa2', 'count', 'max', 'Etapa 2', None, 'Etapa 2 – ' + STAGE[2],
           'episódios em que a garra pegou o cubo (a etapa grasp) pelo menos uma vez.',
           stage_done('grasp'), unit='episódios', cap='window'),
    target('etapa3', 'count', 'max', 'Etapa 3', None, 'Etapa 3 – ' + STAGE[3],
           'episódios em que o cubo foi levado, erguido, até sobre o pad (a etapa transport) pelo menos uma vez.',
           stage_done('transport'), unit='episódios', cap='window'),
    target('etapa4', 'count', 'max', 'Etapa 4', None, 'Etapa 4 – ' + STAGE[4],
           'episódios em que o cubo foi solto e parou sobre o pad (a etapa release). Ela só é concluída quando o cubo para: por isso, é igual às tarefas completas.',
           stage_done('release'), unit='episódios', cap='window'),
    target('passos1', 'value', 'min', 'Eficiência · Etapa 1', 'Passos para chegar ao cubo',
           'Etapa 1 – ' + STAGE[1],
           'passos do começo do episódio até a garra chegar ao cubo pela 1ª vez, nos episódios em que chegou.',
           stage_steps('reach', None), unit='passos', cap='limit', split=True),
    target('passos2', 'value', 'min', 'Eficiência · Etapa 2', 'Passos para pegar o cubo',
           'Etapa 2 – ' + STAGE[2],
           'passos de chegar ao cubo até pegá-lo pela 1ª vez, nos episódios com as duas etapas.',
           stage_steps('grasp', 'reach'), unit='passos', cap='limit', split=True),
    target('passos3', 'value', 'min', 'Eficiência · Etapa 3', 'Passos no transporte do cubo',
           'Etapa 3 – ' + STAGE[3],
           'passos de pegar o cubo até levá-lo sobre o pad pela 1ª vez, nos episódios com as duas etapas.',
           stage_steps('transport', 'grasp'), unit='passos', cap='limit', split=True),
    target('passos4', 'value', 'min', 'Eficiência · Etapa 4', 'Passos para posicionar o cubo',
           'Etapa 4 – ' + STAGE[4],
           'passos de levar o cubo sobre o pad até ele parar ali (a tarefa completa), nos episódios com as duas etapas.',
           stage_steps('release', 'transport'), unit='passos', cap='limit'),
    target('passos_tarefa', 'value', 'min', 'Eficiência · Tarefa completa', 'Passos por tarefa completa',
           'Passos por tarefa completa', 'os passos do episódio inteiro, nos episódios com tarefa completa.',
           when_success('steps'), unit='passos', cap='limit'),
    target('energia', 'value', 'min', 'Eficiência · Energia', 'Energia por tarefa completa',
           'Energia por tarefa completa',
           'a energia gasta pelas juntas no episódio (jointEnergy), nos episódios com tarefa completa.',
           when_success('energy'), decimals=1),
    target('precisao', 'value', 'min', 'Eficiência · Precisão', 'Distância do cubo ao centro do pad',
           'Distância ao centro do pad (cm)',
           'no fim de cada tarefa completa, medida no plano da mesa.',
           when_success('precision'), unit='cm', cap='radius', decimals=1),
    target('colisoes', 'count', 'min', 'Erros · Colisões', 'Colisões', 'Colisões',
           'cada vez que o braço passa a tocar a mesa, o cenário ou a si mesmo (envCollision ou selfCollision liga).',
           lambda r: r['collisions']),
    target('quedas', 'count', 'min', 'Erros · Quedas', 'Quedas do cubo', 'Quedas do cubo',
           'o cubo sai da garra com o goal em transport ou recover, a mais de {{< fato cmp.raio >}} do centro do pad.',
           lambda r: r['drops']),
    target('quiques', 'count', 'min', 'Erros · Quiques', 'Quiques', 'Quiques',
           'o cubo é solto com o goal em release e não termina em sucesso antes de ser pego de novo ou do fim do episódio.',
           lambda r: r['bounces']),
]
SUBSETS = {'all': lambda r: True, 'ok': lambda r: r['success'], 'fail': lambda r: not r['success']}


def panel_names(t):
    return ['soma', 'mediana', 'melhor', 'pior'] if t['kind'] == 'count' else \
           ['mediana', 'media', 'melhor', 'pior']


def per_seed(data, t, subset='all'):
    """{arm: {seed: [value per window]}}: a count's sum, or a value's median (None: no episode)."""
    keep = SUBSETS[subset]
    out = {}
    for arm in data['arms']:
        out[arm] = {}
        for seed, d in data['arms'][arm].items():
            buckets = [[] for _ in range(N_WINDOWS)]
            for row in d['episodes']:
                if row['ep'] < N_EPISODES and keep(row):
                    v = t['get'](row)
                    if v is not None:
                        buckets[row['ep'] // WINDOW].append(v)
            if t['kind'] == 'count':
                out[arm][seed] = [sum(b) for b in buckets]
            else:
                out[arm][seed] = [statistics.median(b) if b else None for b in buckets]
    return out


def across(values, better, kind):
    """The panels of one window, over the seeds' numbers (None left out)."""
    present = [v for v in values if v is not None]
    if not present:
        return dict.fromkeys(['soma', 'mediana', 'media', 'melhor', 'pior'])
    best, worst = (max, min) if better == 'max' else (min, max)
    return {'soma': sum(present) if kind == 'count' else None,
            'mediana': statistics.median(present), 'media': statistics.mean(present),
            'melhor': best(present), 'pior': worst(present)}


def panels_of(seeds, t):
    """{arm: {panel: [value per window]}}."""
    out = {}
    for arm in seeds:
        cols = [across([seeds[arm][s][i] for s in seeds[arm]], t['better'], t['kind'])
                for i in range(N_WINDOWS)]
        out[arm] = {p: [c[p] for c in cols] for p in cols[0]}
    return out


def whole_run(data, t, arm):
    """Each seed over the whole run: a count's sum, or the median of its episodes (None: none)."""
    out = {}
    for seed, d in data['arms'][arm].items():
        vals = [t['get'](r) for r in d['episodes'] if r['ep'] < N_EPISODES]
        vals = [v for v in vals if v is not None]
        out[seed] = sum(vals) if t['kind'] == 'count' else (statistics.median(vals) if vals else None)
    return out


def settle(values):
    """The first window from which the series stays within SETTLE_TOL of the median of the rest of
    the run, for at least SETTLE_MIN windows; None if it never does (or the rest has a gap or is 0)."""
    for i in range(0, N_WINDOWS - SETTLE_MIN + 1):
        tail = values[i:]
        if any(v is None for v in tail):
            continue
        m = statistics.median(tail)
        if m > 0 and all(abs(v - m) <= SETTLE_TOL * m for v in tail):
            return i
    return None


# --- charts -----------------------------------------------------------------------------------
W = 372                                         # px; three panels across the slide's 1160 px
PAD_L, PAD_R, PAD_T, PAD_B = 40, 52, 9, 22
LABEL_GAP = 13


def nice_top(v):
    """A round top for the y axis, at or above v."""
    if v is None or v <= 0:
        return 1
    exp = 10 ** math.floor(math.log10(v))
    for m in (1, 1.2, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10):
        if m * exp >= v - 1e-9:
            return m * exp
    return 10 * exp


def tick_text(v):
    return sf.fmt_number(v, 0 if v == int(v) else 1)


def tint(hex_colour, keep=0.42):
    """The colour mixed with the surface: the lighter tone of a strategy."""
    c = [int(hex_colour[i:i + 2], 16) for i in (1, 3, 5)]
    s = [int(SURFACE[i:i + 2], 16) for i in (1, 3, 5)]
    return '#%02x%02x%02x' % tuple(round(keep * a + (1 - keep) * b) for a, b in zip(c, s))


def spread(ys, low, high):
    """Label positions near ys, at least LABEL_GAP apart, inside [low, high]."""
    order = sorted(range(len(ys)), key=lambda i: ys[i])
    pos = [ys[i] for i in order]
    for k in range(1, len(pos)):
        pos[k] = max(pos[k], pos[k - 1] + LABEL_GAP)
    if pos and pos[-1] > high:
        pos[-1] = high
        for k in range(len(pos) - 2, -1, -1):
            pos[k] = min(pos[k], pos[k + 1] - LABEL_GAP)
    pos = [max(low, p) for p in pos]
    out = [0.0] * len(ys)
    for k, i in enumerate(order):
        out[i] = pos[k]
    return out


def svg_panel(lines, top, height, decimals, marker=None):
    """One small-multiple panel: x = episodes 0-2000 (a point per window of 100, at its middle),
    y = 0..top; one 2 px line per strategy and subset, broken where a window has no value (an
    isolated point drawn as a dot), its last value written at the right; hairline grid; a dashed
    line at window `marker` if the lines settle there.
    lines: [{'arm', 'sub' ('all'|'ok'|'fail'), 'colour', 'values'}]. Each line is a <g> with the
    classes ln, arm-<arm> and sub-<sub>, which the slide's CSS fades and shows."""
    pw, ph = W - PAD_L - PAD_R, height - PAD_T - PAD_B

    def x(i):
        return PAD_L + pw * (i + 0.5) / N_WINDOWS

    def y(v):
        return PAD_T + ph * (1 - v / top)

    out = ['<svg xmlns="http://www.w3.org/2000/svg" class="cmp-svg" width="%d" height="%d" '
           'viewBox="0 0 %d %d" font-family="Inter, system-ui, sans-serif">' % (W, height, W, height)]
    for frac in (0, 0.5, 1):
        v = frac * top
        out.append('<line x1="%d" x2="%d" y1="%.1f" y2="%.1f" stroke="%s" stroke-width="1"/>'
                   % (PAD_L, PAD_L + pw, y(v), y(v), GRID))
        out.append('<text x="%d" y="%.1f" font-size="12" fill="%s" text-anchor="end" '
                   'dominant-baseline="middle">%s</text>' % (PAD_L - 5, y(v), INK3, tick_text(v)))
    for ep in (0, 500, 1000, 1500, 2000):
        out.append('<text x="%.1f" y="%d" font-size="12" fill="%s" text-anchor="middle">%s</text>'
                   % (PAD_L + pw * ep / N_EPISODES, height - 5, INK3, sf.fmt_number(ep)))
    if marker:
        mx = PAD_L + pw * marker / N_WINDOWS
        out.append('<line x1="%.1f" x2="%.1f" y1="%d" y2="%.1f" stroke="%s" stroke-width="1.2" '
                   'stroke-dasharray="4 3"/>' % (mx, mx, PAD_T, PAD_T + ph, INK2))
        label = 'estável desde o ep. %s' % sf.fmt_number(marker * WINDOW)
        anchor, lx = ('end', mx - 4) if mx > PAD_L + pw * 0.6 else ('start', mx + 4)
        after = [v for ln in lines if ln['sub'] == 'all' for v in ln['values'][marker:] if v is not None]
        high = after and statistics.median(after) > top / 2      # the lines sit high: label below
        ly = PAD_T + ph - 5 if high else PAD_T + 9
        out.append('<text x="%.1f" y="%d" font-size="11.5" fill="%s" text-anchor="%s" '
                   'paint-order="stroke" stroke="%s" stroke-width="3">%s</text>'
                   % (lx, ly, INK2, anchor, SURFACE, label))
    groups = {}                                 # labels spread among the lines seen together
    for ln in lines:
        groups.setdefault('all' if ln['sub'] == 'all' else ln['arm'], []).append(ln)
    labelled = {}
    for group in groups.values():
        lasts = []
        for ln in group:
            last = next(((i, v) for i, v in reversed(list(enumerate(ln['values']))) if v is not None), None)
            lasts.append(last)
        ys = [y(l[1]) if l else 0 for l in lasts]
        pos = spread(ys, PAD_T + 4, PAD_T + ph)
        for ln, last, p in zip(group, lasts, pos):
            labelled[id(ln)] = (last, p)
    for ln in lines:
        values, colour = ln['values'], ln['colour']
        out.append('<g class="ln arm-%s sub-%s">' % (ln['arm'], ln['sub']))
        runs, run = [], []
        for i, v in enumerate(values):
            if v is None:
                if run:
                    runs.append(run)
                run = []
            else:
                run.append((x(i), y(v)))
        if run:
            runs.append(run)
        for r in runs:
            if len(r) == 1:
                out.append('<circle cx="%.1f" cy="%.1f" r="3" fill="%s"/>' % (r[0][0], r[0][1], colour))
            else:
                out.append('<polyline points="%s" fill="none" stroke="%s" stroke-width="2" '
                           'stroke-linejoin="round" stroke-linecap="round"/>'
                           % (' '.join('%.1f,%.1f' % p for p in r), colour))
        last, label_y = labelled[id(ln)]
        if last:
            out.append('<circle cx="%.1f" cy="%.1f" r="3.5" fill="%s" stroke="%s" stroke-width="1.5"/>'
                       % (x(last[0]), y(last[1]), colour, SURFACE))
            out.append('<rect x="%.1f" y="%.1f" width="8" height="3" rx="1.5" fill="%s"/>'
                       % (PAD_L + pw + 6, label_y - 1.5, colour))
            out.append('<text x="%.1f" y="%.1f" font-size="12" font-weight="600" fill="%s" '
                       'dominant-baseline="middle">%s</text>'
                       % (PAD_L + pw + 17, label_y, INK2, sf.fmt_number(last[1], decimals)))
        out.append('</g>')
    out.append('</svg>')
    return '\n'.join(out)


LABEL_ONE_LINE = 16                             # characters; a longer name goes on two lines


def label_lines(name):
    """A strategy's name as the bars write it: one line, or two cut at the space nearest the
    middle when it is longer than LABEL_ONE_LINE."""
    spaces = [i for i, c in enumerate(name) if c == ' ']
    if len(name) <= LABEL_ONE_LINE or not spaces:
        return [name]
    cut = min(spaces, key=lambda i: abs(i - len(name) / 2))
    return [name[:cut], name[cut + 1:]]


def svg_bars(arms, values, decimals, cap=None):
    """The run's box: a bar per strategy, its value (and the most it could be) at the end."""
    width, row, bar, left = 352, 34, 20, 118
    if any(len(label_lines(name)) > 1 for _, name, _, _ in arms):
        left = 128
    height = row * len(arms) + 2
    top = nice_top(max(v for v in values.values() if v is not None) or 1)
    out = ['<svg xmlns="http://www.w3.org/2000/svg" class="cmp-svg" width="%d" height="%d" '
           'viewBox="0 0 %d %d" font-family="Inter, system-ui, sans-serif">' % (width, height, width, height)]
    span = width - left - (112 if cap else 52)
    for i, (arm, name, colour, _) in enumerate(arms):
        yy = 6 + i * row
        v = values[arm]
        out.append('<g class="bar arm-%s">' % arm)
        lines = label_lines(name)
        if len(lines) == 1:
            out.append('<text x="%d" y="%.1f" font-size="13.5" fill="%s" text-anchor="end" '
                       'dominant-baseline="middle">%s</text>' % (left - 8, yy + bar / 2, INK2, name))
        else:
            out.append('<text x="%d" y="%.1f" font-size="12.5" fill="%s" text-anchor="end" '
                       'dominant-baseline="middle"><tspan x="%d" dy="-7">%s</tspan>'
                       '<tspan x="%d" dy="14">%s</tspan></text>'
                       % (left - 8, yy + bar / 2, INK2, left - 8, lines[0], left - 8, lines[1]))
        if v is None:
            out.append('<text x="%d" y="%.1f" font-size="13.5" fill="%s" dominant-baseline="middle">'
                       'sem valor</text>' % (left, yy + bar / 2, INK3))
        else:
            w = max(3.0, span * v / top)
            out.append('<path d="M%d,%.1f h%.1f a4,4 0 0 1 4,4 v%.1f a4,4 0 0 1 -4,4 h-%.1f z" fill="%s"/>'
                       % (left, yy, w - 4, bar - 8, w - 4, colour))
            text = sf.fmt_number(v, decimals)
            tail = ('<tspan fill="%s" font-weight="500"> / %s</tspan>' % (INK3, sf.fmt_number(cap))) if cap else ''
            out.append('<text x="%.1f" y="%.1f" font-size="13.5" font-weight="700" fill="%s" '
                       'dominant-baseline="middle">%s%s</text>' % (left + w + 6, yy + bar / 2, INK, text, tail))
        out.append('</g>')
    out.append('</svg>')
    return '\n'.join(out)


def write(charts, name, svg):
    with open(os.path.join(charts, name + '.svg'), 'w', encoding='utf-8') as f:
        f.write(svg + '\n')


# --- facts ------------------------------------------------------------------------------------
def fmt(v, decimals=0):
    return '—' if v is None else sf.fmt_number(v, decimals)


def run_settings(data):
    """forgetting (the strategies with it) and stepLimit (every seed), from each seed's run.json;
    None for the forgetting if no strategy forgets."""
    forgetting, limits = set(), set()
    for seeds in data['arms'].values():
        for d in seeds.values():
            with open(os.path.join(SIM, d['run'], 'run.json')) as f:
                meta = json.load(f)
            limits.add(meta['stepLimit'])
            if meta.get('forgetting'):
                forgetting.add(meta['forgetting'])
    if len(forgetting) > 1 or len(limits) != 1:
        raise SystemExit('the seeds ran with different settings: %s %s' % (forgetting, limits))
    return (forgetting.pop() if forgetting else None), limits.pop()


def build(deck_dir):
    """The deck's charts (graficos/*.svg, redrawn) and its comparison facts (cmp.*): a FactSheet,
    not yet written, so a deck's own fatos.py can add to it."""
    arms = strategies_of(deck_dir)
    arm_name = {a: n for a, n, _, _ in arms}
    charts = os.path.join(deck_dir, CHARTS_FOLDER)
    with gzip.open(os.path.join(deck_dir, measures.EPISODES_FILE), 'rt', encoding='utf-8') as f:
        data = json.load(f)
    if list(data['arms']) != [a for a, _, _, _ in arms]:
        raise SystemExit('episodios.json.gz has %s, estrategias.json %s: run comparison_measures.py again'
                         % (list(data['arms']), [a for a, _, _, _ in arms]))
    os.makedirs(charts, exist_ok=True)
    for old in os.listdir(charts):
        if old.endswith('.svg'):
            os.remove(os.path.join(charts, old))
    for arm, _, _, _ in arms:
        if len(data['arms'][arm]) != N_SEEDS:
            raise SystemExit('%s has %d seeds, not %d' % (arm, len(data['arms'][arm]), N_SEEDS))
    forgetting, step_limit = run_settings(data)
    facts = sf.FactSheet()
    P = 'cmp.'
    facts.add(P + 'n_seeds', N_SEEDS, sf.fmt_number(N_SEEDS), SRC)
    facts.add(P + 'n_eps', N_EPISODES, sf.fmt_number(N_EPISODES), SRC)
    facts.add(P + 'janela', WINDOW, sf.fmt_number(WINDOW), SRC)
    facts.add(P + 'tudo', [0, N_EPISODES - 1], sf.fmt_number_range(0, N_EPISODES - 1), SRC)
    facts.add(P + 'max_seed', WINDOW, sf.fmt_number(WINDOW), SRC + ': um por episódio da janela')
    facts.add(P + 'max_soma', N_SEEDS * WINDOW, sf.fmt_number(N_SEEDS * WINDOW), SRC + ': 9 seeds × a janela')
    facts.add(P + 'settle_pct', SETTLE_TOL, sf.fmt_percent(SETTLE_TOL), 'comparison_facts.py: SETTLE_TOL')
    facts.add(P + 'settle_min', SETTLE_MIN, sf.fmt_number(SETTLE_MIN), 'comparison_facts.py: SETTLE_MIN')
    facts.add_manual(P + 'raio', '5 cm', 'coppelia_environment/goals.py: EPS_TASK e TRANSPORT_XY = 0.05 m, o raio do sucesso e do transporte',
                     valor=0.05)
    facts.add(P + 'limite', step_limit, sf.fmt_number(step_limit), 'run.json de cada seed: stepLimit')
    if forgetting:
        facts.add(P + 'esquecimento', forgetting,
                  ' · '.join(sf.fmt_number(float(x), 3).rstrip('0').rstrip(',') if '.' in x else x
                             for x in forgetting.split(',')),
                  'run.json de cada seed (forgetting) das estratégias com esquecimento')
    for arm, name, _, _ in arms:
        runs = sorted({os.path.dirname(d['run']) for d in data['arms'][arm].values()})
        facts.add(P + 'runs_' + arm, runs,
                  '%s: %s' % (name, ', '.join(os.path.basename(r) for r in runs)), SRC)
    caps = {'window': WINDOW, 'limit': step_limit, 'radius': 5}
    for t in TARGETS:
        key, dec = t['key'], t['decimals']
        height = 178 if t['title'] else 218
        seeds = per_seed(data, t)
        panels = panels_of(seeds, t)
        split = {}
        if t['split']:
            for sub in ('ok', 'fail'):
                split[sub] = panels_of(per_seed(data, t, sub), t)
        names = panel_names(t)
        for p in names:
            series = [panels[a][p] for a, _, _, _ in arms]
            series += [split[s][a][p] for s in split for a, _, _, _ in arms]
            vals = [v for s in series for v in s if v is not None]
            if p == 'soma':
                top = nice_top(max(vals) if vals else 1)
            else:                               # the seed panels share one scale
                shared = [v for q in names if q != 'soma' for a, _, _, _ in arms
                          for src in [panels] + list(split.values()) for v in src[a][q] if v is not None]
                top = nice_top(max(shared) if shared else 1)
            if t['cap']:                        # the axis stops at the most it could be
                cap = caps[t['cap']] * (N_SEEDS if p == 'soma' else 1)
                if vals and max(vals) <= cap < top:
                    top = cap
            marker = None
            if p in ('soma', 'mediana', 'media'):
                found = [settle(panels[a][p]) for a, _, _, _ in arms]
                if all(s is not None for s in found) and max(found) > 0:
                    marker = max(found)
            lines = [dict(arm=a, sub='all', colour=c, values=panels[a][p]) for a, _, c, _ in arms]
            for a, _, c, _ in arms:
                if split:
                    lines.append(dict(arm=a, sub='ok', colour=c, values=split['ok'][a][p]))
                    lines.append(dict(arm=a, sub='fail', colour=tint(c), values=split['fail'][a][p]))
            write(charts, '%s_%s' % (key, p), svg_panel(lines, top, height, dec, marker))
        whole = {arm: whole_run(data, t, arm) for arm, _, _, _ in arms}
        if t['kind'] == 'count':
            totals = {arm: sum(whole[arm].values()) for arm in whole}
            cap = N_SEEDS * N_EPISODES if t['cap'] == 'window' else None
            write(charts, '%s_total' % key, svg_bars(arms, totals, 0, cap))
        else:
            run_medians = {}
            for arm in whole:
                present = [v for v in whole[arm].values() if v is not None]
                run_medians[arm] = statistics.median(present) if present else None
            write(charts, '%s_total' % key, svg_bars(arms, run_medians, dec))
            never = {}
            for arm, _, _, _ in arms:
                never[arm] = [s for s in sorted(seeds[arm], key=int)
                              if all(v is None for v in seeds[arm][s])]
            text = '; '.join('%s: %s' % (arm_name[a], ', '.join('s' + s for s in out))
                             for a, out in never.items() if out)
            facts.add(P + '%s.fora' % key, never, text, SRC)
        if t['cap']:
            facts.add(P + '%s.max' % key, caps[t['cap']],
                      sf.fmt_number(caps[t['cap']]) + (' ' + t['unit'] if t['cap'] != 'window' else ''),
                      SRC)
        for arm, _, _, _ in arms:
            for s, v in whole[arm].items():
                facts.add(P + 'seed.%s.%s.%s' % (key, arm, s), v, fmt(v, dec), SRC)
    for arm, _, _, _ in arms:
        for s, d in data['arms'][arm].items():
            facts.add(P + 'seed.primeiro.%s.%s' % (arm, s), d['firstSuccess'], fmt(d['firstSuccess']), SRC)
            eps = [r for r in d['episodes'] if r['ep'] < N_EPISODES]
            per_ep = sum(r['collisions'] for r in eps) / len(eps)
            facts.add(P + 'seed.colisoes_ep.%s.%s' % (arm, s), per_ep, sf.fmt_number(per_ep, 1), SRC)
        for goal in ('transport', 'recover'):
            total = sum(r['drops_' + goal] for d in data['arms'][arm].values()
                        for r in d['episodes'] if r['ep'] < N_EPISODES)
            facts.add(P + 'quedas.%s_%s' % (goal, arm), total, sf.fmt_number(total), SRC)
    print(len(os.listdir(charts)), 'charts in', charts)
    return facts


def write_facts(deck_dir, facts, command):
    """fatos.json in the deck folder, naming the command that wrote it."""
    path = os.path.join(deck_dir, FACTS_FILE)
    facts.write(path, command)
    print('wrote', path)


def deck_path(deck_dir):
    """The deck folder as the slides name it: slides/mudancas/<deck>."""
    return os.path.relpath(os.path.abspath(deck_dir), SIM_CHECKOUT)


def main():
    parser = argparse.ArgumentParser(description=(__doc__ or '').split('\n\n')[0])
    parser.add_argument('deck', help='the deck folder, with its estrategias.json and episodios.json.gz')
    deck_dir = os.path.abspath(parser.parse_args().deck)
    write_facts(deck_dir, build(deck_dir), 'python3 tools/comparison_facts.py %s' % deck_path(deck_dir))


if __name__ == '__main__':
    main()
