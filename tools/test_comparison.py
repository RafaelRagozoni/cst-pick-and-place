"""Offline checks of the comparison deck tools (comparison_measures, comparison_facts,
comparison_slides): what a deck's estrategias.json may say, and how the bars write a long name.
The measures themselves have no test, by the user's choice (08/12, comparison_measures' docstring).

    python3 tools/test_comparison.py
"""
import json
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import comparison_facts as cf                       # noqa: E402
import comparison_measures as measures              # noqa: E402
import comparison_slides as cs                      # noqa: E402

FAILS = []


def check(name, ok):
    print('  %-64s %s' % (name, 'PASS' if ok else 'FAIL'))
    if not ok:
        FAILS.append(name)


def refuses(f, *args):
    try:
        f(*args)
    except SystemExit:
        return True
    return False


def deck(folder, strategies, **extra):
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, measures.STRATEGIES_FILE), 'w', encoding='utf-8') as f:
        json.dump(dict(fonte='x', estrategias=strategies, **extra), f)
    return folder


def strategy(key, name, batch='runs/none'):
    return {'chave': key, 'nome': name, 'cor': '#000000', 'descricao': key, 'baterias': [batch]}


def main():
    print('label_lines')
    check('a short name stays on one line', cf.label_lines('os dois') == ['os dois'])
    check('a long name is cut at the space nearest the middle',
          cf.label_lines('garra no crédito e na novidade') == ['garra no crédito', 'e na novidade'])
    check('a long name without spaces stays whole', cf.label_lines('x' * 30) == ['x' * 30])
    two = cf.svg_bars([('a', 'garra no crédito e na novidade', '#000000', ''), ('b', 'base', '#111111', '')],
                      {'a': 1, 'b': 2}, 0)
    check('the bars write both lines of a long name', 'garra no crédito</tspan>' in two
          and 'e na novidade</tspan>' in two)

    tmp = tempfile.mkdtemp()
    try:
        print('estrategias.json')
        d = deck(os.path.join(tmp, 'ordem'), [strategy('b', 'B'), strategy('a', 'A')])
        check('the strategies keep the file\'s order',
              [k for k, _, _, _ in cf.strategies_of(d)] == ['b', 'a'])
        d = deck(os.path.join(tmp, 'vazia'), [strategy('a', 'A', os.path.join(tmp, 'nada'))])
        check('a batch without seed folders is refused',
              refuses(measures.seed_runs, measures.read_strategies(d)))
        d = deck(os.path.join(tmp, 'digitos'), [strategy('a', 'A')], slides_depois=['_20-meu'])
        open(os.path.join(d, '_20-meu.qmd'), 'w').close()
        check('a deck slide named with two digits is refused', refuses(cs.read_deck, d))
        d = deck(os.path.join(tmp, 'falta'), [strategy('a', 'A')], slides_antes=['_meu'])
        check('a deck slide missing from the folder is refused', refuses(cs.read_deck, d))
        open(os.path.join(d, '_meu.qmd'), 'w').close()
        check('a deck slide that exists is accepted', cs.read_deck(d)['slides_antes'] == ['_meu'])
    finally:
        shutil.rmtree(tmp)

    print('%d failed' % len(FAILS))
    sys.exit(1 if FAILS else 0)


if __name__ == '__main__':
    main()
