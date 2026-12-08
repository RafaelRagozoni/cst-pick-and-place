"""Writes the comparison pilot's slides (_NN-*.qmd and slides.qmd) from fatos.py's list of targets:
the opening that says how to read them, one slide per target value, and the two per-seed tables.

    python3 slides/mudancas/2026-12-08-met-01-piloto/gerar_slides.py   # after fatos.py

Every number on a slide is a {{< fato >}} (fatos.json) or sits inside a chart (graficos/, drawn by
fatos.py from the logs), put inline so the legend can fade lines: a click on a strategy's name fades
the others; on the slides with the split (steps of stages 1-3) a second click shows that strategy's
episodes with the task completed (strong tone) and without (light tone); the next click goes back.
The slides are generated so the next comparison only changes the strategies.

The standard (user, 08/12): this deck is the comparison standard used during development. It is
still a pilot: the batches (medidas.BATCHES), the strategies and colours (fatos.ARMS) and the footer
(FONTE, COMMITS) are written for TEN-01. At the next implementation, generating its comparison is the
test: move the three scripts to tools/ with the strategies in a small file of their own.
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fatos                                    # noqa: E402

CHANGE = fatos.CHANGE
FONTE = 'logs do ENV-01 e da TEN-01 (pastas e commits nas notas do 1º slide)'
COMMITS = ('base e só esquecimento: código do ENV-01 (5e7d22d; base s1–s3 em d1b4c3d); só tensão e '
           'os dois: código da TEN-01 (fe25a75). Medido por medidas.py e fatos.py deste deck.')
ORDER = ['tarefas', 'etapa1', 'etapa2', 'etapa3', 'etapa4', 'passos1', 'passos2', 'passos3',
         'passos4', 'passos_tarefa', 'energia', 'precisao', 'colisoes', 'quedas', 'quiques']
PANEL_TITLE = {'soma': 'soma das {{< fato cmp.n_seeds >}} seeds', 'mediana': 'mediana das seeds',
               'media': 'média das seeds', 'melhor': 'melhor seed', 'pior': 'pior seed'}


def focus_css():
    rules = []
    for a, _, _, _ in fatos.ARMS:
        on = 'section[data-foco="%s"]' % a
        rules.append('%s .ln.arm-%s, %s .bar.arm-%s { opacity: 1; }' % (on, a, on, a))
        rules.append('%s .cmp-leg span[data-arm="%s"] { opacity: 1; font-weight: 700; }' % (on, a))
        rules.append('%s[data-modo="2"] .ln.arm-%s.sub-all { display: none; }' % (on, a))
        rules.append('%s[data-modo="2"] .ln.arm-%s.sub-ok, %s[data-modo="2"] .ln.arm-%s.sub-fail '
                     '{ display: inline; }' % (on, a, on, a))
    return '\n'.join(rules)


STYLE = """```{=html}
<style>
section.sem-titulo > h2 { display: none; }
.cmp-leg { display: flex; gap: 22px; font-size: 16px; color: var(--ink2); margin: 0 0 8px; align-items: center; }
.cmp-leg span { display: inline-flex; align-items: center; gap: 7px; }
.cmp-leg span[data-arm] { cursor: pointer; user-select: none; }
.cmp-leg i { display: inline-block; width: 22px; height: 3px; border-radius: 2px; }
.cmp-leg .cmp-modo2 { display: none; margin-left: auto; font-size: 14px; color: var(--ink3); }
section[data-modo="2"] .cmp-leg .cmp-modo2 { display: inline-flex; }
.cmp-grid { display: grid; grid-template-columns: repeat(3, 372px); column-gap: 22px; row-gap: 34px; }
body:has(section.present.cmp) .apr-chrome .fonte { font-size: 11.5px; }
.reveal .cmp-grid p { margin: 0; line-height: 1.25; }
.cmp-p .cmp-t { display: block; font-size: 14.5px; font-weight: 700; color: var(--ink2); margin: 0 0 3px 40px; }
.cmp-svg { display: block; overflow: visible; }
.ln.sub-ok, .ln.sub-fail { display: none; }
.ln, .bar { transition: opacity .2s; }
section[data-foco] .ln, section[data-foco] .bar { opacity: .12; }
section[data-foco] .cmp-leg span[data-arm] { opacity: .4; }
%s
.cmp-alvo { align-self: start; max-height: 100%%; background: #fbe9f0; border: 1.5px solid #f1bfd2; border-radius: 10px; padding: 10px 14px; font-size: 15px; color: var(--ink2); overflow: hidden; display: flex; flex-direction: column; gap: 6px; }
.cmp-alvo .cmp-h { display: block; font-size: 18px; font-weight: 800; color: #9e2f5a; }
.cmp-alvo strong { color: var(--ink); }
.cmp-alvo .cmp-fora { display: block; font-size: 14px; color: var(--ink3); }
.cmp-total { align-self: start; background: #fff; border: 1px solid var(--rule); border-radius: 10px; padding: 9px 10px 6px; overflow: hidden; }
.cmp-total .cmp-h2 { display: block; font-size: 14.5px; font-weight: 700; color: var(--ink2); margin-bottom: 8px; }
.cmp-h3 { font-size: 19px; font-weight: 800; color: var(--ink); margin: 0 0 10px; }
.cmp-arms { display: grid; grid-template-columns: repeat(2, 1fr); gap: 14px; }
.cmp-arm { background: #fff; border: 1px solid var(--rule); border-radius: 10px; padding: 12px 16px; }
.cmp-arm h3 { font-size: 21px; margin: 0 0 4px; display: flex; align-items: center; gap: 10px; }
.cmp-arm h3 i { display: inline-block; width: 28px; height: 4px; border-radius: 2px; }
.cmp-arm div { font-size: 16px; color: var(--ink2); line-height: 1.3; }
.reveal ul.cmp-lista { margin: 0 0 6px 22px; padding: 0; font-size: 20px; line-height: 1.6; }
.cmp-janela { background: #fbe9f0; border: 1.5px solid #f1bfd2; border-radius: 10px; padding: 12px 16px; font-size: 16px; color: var(--ink2); }
.cmp-janela b { display: block; font-size: 20px; color: #9e2f5a; margin-bottom: 4px; }
table.cmp-tab { border-collapse: collapse; font-size: 14px; font-variant-numeric: tabular-nums; margin: 0; width: 100%%; }
table.cmp-tab th, table.cmp-tab td { padding: 3px 4px; text-align: right; border: none; }
table.cmp-tab thead th { font-size: 14px; color: var(--ink2); text-align: center; line-height: 1.15; vertical-align: bottom; }
table.cmp-tab thead tr.k th { padding: 2px 4px 5px; }
table.cmp-tab thead tr.k i { display: inline-block; width: 18px; height: 3px; border-radius: 2px; }
table.cmp-tab td.s, table.cmp-tab th.s { text-align: left; font-weight: 700; color: var(--ink2); }
table.cmp-tab .g1 { background: #f3f2ee; }
table.cmp-tab tbody tr { border-top: 1px solid var(--rule); }
</style>
<script>
document.addEventListener('click', function (event) {
  var item = event.target.closest('.cmp-leg [data-arm]');
  if (!item) return;
  var slide = item.closest('section');
  var arm = item.getAttribute('data-arm');
  var hasSplit = slide.querySelector('.ln.sub-ok') !== null;
  if (slide.getAttribute('data-foco') !== arm) {
    slide.setAttribute('data-foco', arm);
    slide.setAttribute('data-modo', '1');
  } else if (slide.getAttribute('data-modo') === '1' && hasSplit) {
    slide.setAttribute('data-modo', '2');
  } else {
    slide.removeAttribute('data-foco');
    slide.removeAttribute('data-modo');
  }
});
</script>
```
""" % focus_css()


def legend(clickable=True, split=False):
    attr = (lambda a: ' data-arm="%s"' % a) if clickable else (lambda a: '')
    spans = ''.join('<span%s><i style="background:%s"></i>%s</span>' % (attr(a), c, n)
                    for a, n, c, _ in fatos.ARMS)
    if split:
        spans += ('<span class="cmp-modo2">tom forte: episódios com tarefa completa · tom claro: '
                  'sem tarefa completa</span>')
    return '<div class="cmp-leg">%s</div>\n' % spans


def inline(name):
    with open(os.path.join(fatos.CHARTS, name + '.svg'), encoding='utf-8') as f:
        return '```{=html}\n%s```\n' % f.read()


def panel(title, name):
    return '::: {.cmp-p}\n[%s]{.cmp-t}\n\n%s:::\n' % (title, inline(name))


def cap_text(t, p):
    """'(máx.: …)' after a panel's title: the most a seed (or the sum of seeds) can reach."""
    if t['cap'] == 'window':
        if p == 'soma':
            return ' (máx.: {{< fato cmp.max_soma >}} %s)' % t['unit']
        return ' (máx.: {{< fato cmp.max_seed >}})'
    if t['cap']:
        return ' (máx.: {{< fato cmp.%s.max >}})' % t['key']
    return ''


STAGE_NUMBER = re.compile(r'Etapa \d')
ON_PURPOSE = ' <!-- número digitado: o número da etapa -->'


def mark(line):
    """A line naming a stage by its number passes the lint, with the reason in the source."""
    return line + ON_PURPOSE if STAGE_NUMBER.search(line) else line


def target_slide(t, facts):
    key = t['key']
    names = fatos.panel_names(t)
    heading = t['title'] or t['lead'].split('– ', 1)[-1].capitalize()
    cls = '.res .cmp' if t['title'] else '.res .cmp .sem-titulo'
    rows = 200 if t['title'] else 240
    out = ['## %s {%s fonte="%s"}\n' % (heading, cls, FONTE),
           '::: eb\n%s\n:::\n' % mark('Comparação · ' + t['eyebrow']),
           legend(split=t['split']),
           '::: {.cmp-grid style="grid-template-rows: %dpx %dpx"}\n' % (rows, rows)]
    out += [panel(PANEL_TITLE[p] + cap_text(t, p), '%s_%s' % (key, p)) for p in names[:2]]
    box = ['::: {.cmp-alvo}\n[Valor alvo]{.cmp-h}\n\n%s\n' % mark('**%s:** %s' % (t['lead'], t['box']))]
    if t['kind'] == 'value' and facts.get('cmp.%s.fora' % key, {}).get('texto'):
        box.append('\n[Seeds sem valor ficaram de fora: {{< fato cmp.%s.fora >}}]{.cmp-fora}\n' % key)
    box.append(':::\n')
    out.append(''.join(box))
    out += [panel(PANEL_TITLE[p] + cap_text(t, p), '%s_%s' % (key, p)) for p in names[2:]]
    if t['kind'] == 'count':
        head = 'total da corrida, somando as seeds'
    else:
        head = 'total da corrida: mediana das seeds' + cap_text(t, 'mediana')
    out.append('::: {.cmp-total}\n[%s]{.cmp-h2}\n\n%s:::\n' % (head, inline(key + '_total')))
    out.append(':::\n')
    definition = t['box'][0].upper() + t['box'][1:]
    notes = ['::: notes\n',
             '**Como foi medido?** %s Cada seed é lida no próprio log, episódio a episódio. '
             '→ `medidas.py` (definições na docstring) e `fatos.py` deste deck.\n\n' % definition]
    if t['kind'] == 'count':
        notes.append('**Por que não há gráfico da média?** Com as mesmas {{< fato cmp.n_seeds >}} '
                     'seeds em toda estratégia, a média é a soma dividida por '
                     '{{< fato cmp.n_seeds >}}: a mesma linha em outra escala. → padrão de '
                     'comparação de 08/12.\n\n')
    else:
        notes.append('**Por que a melhor e a pior pulam seeds?** Uma seed sem episódio com o valor '
                     'na janela fica de fora daquela janela; cada seed entra com a mediana dos seus '
                     'episódios. → padrão de comparação de 08/12.\n\n')
    notes.append('**Como destacar uma estratégia?** Clique no nome dela na legenda: as outras '
                 'apagam. ')
    if t['split']:
        notes.append('Neste slide, o 2º clique separa os episódios com tarefa completa (tom forte) '
                     'dos sem (tom claro): onde os dois se afastam, os episódios que falham perdem '
                     'tempo nesta etapa. O 3º clique volta.\n\n')
    else:
        notes.append('Clicar de novo volta.\n\n')
    notes.append('**O que é a linha tracejada?** Quando aparece, é a janela a partir da qual todas '
                 'as estratégias ficam a até {{< fato cmp.settle_pct >}} da mediana do resto da '
                 'corrida, por pelo menos {{< fato cmp.settle_min >}} janelas. O número ao lado de '
                 'cada linha é o valor da última janela. → `fatos.py`, `settle`.\n\n')
    if key == 'quedas':
        split = ' · '.join('%s: {{< fato cmp.quedas.transport_%s >}} no transport e '
                           '{{< fato cmp.quedas.recover_%s >}} no recover' % (n, a, a)
                           for a, n, _, _ in fatos.ARMS)
        notes.append('**Onde caem, na corrida inteira?** %s. A condição de quedas da TEN-01 só '
                     'contava o transport; o recover entrou aqui (item em aberto da spec). '
                     '→ `medidas.py`.\n\n' % split)
    notes.append(':::\n')
    return '\n'.join(out) + '\n' + ''.join(notes)


def opening():
    arms = '\n'.join('<div class="cmp-arm"><h3><i style="background:%s"></i>%s</h3><div>%s</div></div>'
                     % (c, n, desc) for _, n, c, desc in fatos.ARMS)
    items = ['soma / mediana', 'mediana / média', 'melhor seed', 'pior seed', 'total da corrida']
    lista = '\n'.join('<li><b>%s</b></li>' % i for i in items)
    return """## Quatro estratégias, {{< fato cmp.n_seeds >}} seeds, {{< fato cmp.n_eps >}} episódios {.res .cmp fonte="%s"}

%s
::: eb
Comparação · como ler
:::

<div class="body" style="gap:44px">
<div class="col" style="flex:1.2">
<div class="cmp-h3">Estratégias comparadas</div>
<div class="cmp-arms">
%s
</div>
</div>
<div class="col">
<div class="cmp-h3">Em cada slide, um valor alvo:</div>
<ul class="cmp-lista">
%s
</ul>
<div class="cmp-janela"><b>Cada valor é medido de {{< fato cmp.janela >}} em {{< fato cmp.janela >}} episódios.</b>Em passos, energia e distância, cada seed entra com a mediana dos seus episódios na janela.</div>
</div>
</div>

::: notes
**Por que essas quatro estratégias?** São as quatro da TEN-01: a base, o esquecimento sozinho, a tensão sozinha e os dois juntos, todas com as mesmas {{< fato cmp.n_seeds >}} seeds até o fim da corrida. → spec TEN-01, Testing; entradas 58, 61 e 62.

**Rodaram no mesmo código?** Não exatamente: a base e o só esquecimento rodaram no código do ENV-01, e a tensão no da TEN-01. Desligada, a tensão não muda nada (o golden master do só esquecimento passa sem ser regravado). %s → entrada 60.

**De quais pastas?** {{< fato cmp.runs_base >}} · {{< fato cmp.runs_so_esquecimento >}} · {{< fato cmp.runs_so_tensao >}} · {{< fato cmp.runs_os_dois >}}.

**Como destacar uma estratégia?** Em qualquer slide de gráfico, clique no nome dela na legenda. → `gerar_slides.py`.
:::
""" % (FONTE, STYLE, arms, lista, COMMITS)


def table(title, columns, eyebrow):
    """A per-seed table: one group of four strategy columns per target, rows = seeds."""
    head1 = ['<th class="s" rowspan="2">seed</th>']
    head2 = []
    for i, (label, _) in enumerate(columns):
        cls = ' class="g1"' if i % 2 == 0 else ''
        head1.append('<th colspan="4"%s>%s</th>' % (cls, label))
        head2 += ['<th%s><i style="background:%s"></i></th>' % (cls, c) for _, _, c, _ in fatos.ARMS]
    rows = []
    for s in range(1, fatos.N_SEEDS + 1):
        cells = ['<td class="s">s%d</td>' % s]
        for i, (_, fact) in enumerate(columns):
            cls = ' class="g1"' if i % 2 == 0 else ''
            cells += ['<td%s>{{< fato cmp.seed.%s.%s.%d >}}</td>' % (cls, fact, a, s)
                      for a, _, _, _ in fatos.ARMS]
        rows.append('<tr>%s</tr>' % ''.join(cells))
    return ("""## %s {.res .cmp fonte="%s"}

::: eb
Comparação · %s
:::

%s
<table class="cmp-tab">
<thead><tr>%s</tr><tr class="k">%s</tr></thead>
<tbody>
%s
</tbody>
</table>

::: notes
**Por que a corrida inteira, e não o fim?** A tabela resume cada seed nos {{< fato cmp.n_eps >}} episódios; a evolução está nos gráficos. "—": a seed não teve o valor (por exemplo, nenhuma tarefa completa). → `fatos.py`.

**Onde estão os gráficos por seed?** Ficam fora por padrão; saem quando pedidos. → padrão de comparação de 08/12.
:::
""" % (title, FONTE, eyebrow, legend(clickable=False), ''.join(head1), ''.join(head2), '\n'.join(rows)))


def main():
    with open(os.path.join(HERE, 'fatos.json'), encoding='utf-8') as f:
        facts = json.load(f)['fatos']
    by_key = {t['key']: t for t in fatos.TARGETS}
    files = [('00-leitura', opening())]
    for i, key in enumerate(ORDER, start=1):
        files.append(('%02d-%s' % (i, key.replace('_', '-')), target_slide(by_key[key], facts)))
    n = len(files)
    files.append(('%02d-seeds-conclusoes' % n, table(
        'Seed a seed, nos eps. {{< fato cmp.tudo >}}: quando veio o 1º sucesso e quanto cada seed concluiu',
        [('1º sucesso (ep.)', 'primeiro'), ('tarefas completas', 'tarefas'),
         ('chegou ao cubo (eps.)', 'etapa1'), ('pegou o cubo (eps.)', 'etapa2'),
         ('levou ao pad (eps.)', 'etapa3')],
        'seed a seed')))
    files.append(('%02d-seeds-erros-gasto' % (n + 1), table(
        'Seed a seed, nos eps. {{< fato cmp.tudo >}}: os erros e o gasto de cada seed',
        [('colisões por episódio', 'colisoes_ep'), ('quedas', 'quedas'), ('quiques', 'quiques'),
         ('passos por tarefa (mediana)', 'passos_tarefa'),
         ('energia por tarefa (mediana)', 'energia'),
         ('distância ao centro, cm (mediana)', 'precisao')],
        'seed a seed')))
    for old in os.listdir(HERE):
        if old.startswith('_') and old.endswith('.qmd') and old[1:3].isdigit():
            os.remove(os.path.join(HERE, old))
    includes = []
    for stem, text in files:
        with open(os.path.join(HERE, '_%s.qmd' % stem), 'w', encoding='utf-8') as f:
            f.write(text)
        includes.append('{{< include /mudancas/%s/_%s.qmd >}}' % (CHANGE, stem))
    with open(os.path.join(HERE, 'slides.qmd'), 'w', encoding='utf-8') as f:
        f.write('\n\n'.join(includes) + '\n')
    print('wrote', len(files), 'slides')


if __name__ == '__main__':
    main()
