"""Tables for TEN-01 batch 2: só tensão × base (D8 conditions, eps 1000-1999) and os dois s5/s9 rerun."""
import json, sys, os
new = json.load(open(sys.argv[1]))['arms']
old = json.load(open(os.path.expanduser(
    '~/Mestrado/Simulation/.worktrees/apr-01-slides/slides/mudancas/2026-11-16-ten-01/resultado.json')))['arms']
R = '1000-1999'
W = ['0-499', '500-999', '1000-1499', '1500-1999']
def row(arm, s, w=R):
    d = arm[str(s)]['windows'][w]
    n = int(w.split('-')[1]) - int(w.split('-')[0]) + 1
    return d['successes'], 100 * d['drops'] / n, d['reach'], d['grasps'], d['transports'], d['collisions']
print('== só tensão / base, eps 1000-1999')
print('seed 1º-suc  sucessos   quedas/100  reach      pegas/100    transp/100   colis/100  tensão-abrir')
lim = {}
for s in range(1, 10):
    t, b = row(new['so_tensao'], s), row(new['base'], s)
    print(s, new['so_tensao'][str(s)]['firstSuccess'], '/', new['base'][str(s)]['firstSuccess'],
          '| %d / %d | %.1f / %.1f | %.0f / %.0f | %.1f / %.1f | %.1f / %.1f | %.0f / %.0f | %s' % (
          t[0], b[0], t[1], b[1], t[2], b[2], t[3], b[3], t[4], b[4], t[5], b[5],
          new['so_tensao'][str(s)]['open_tension_credit']))
bs = [row(new['base'], s) for s in range(1, 10)]
ts = [row(new['so_tensao'], s) for s in range(1, 10)]
print('limites (pior seed da base): quedas <= %.1f, reach <= %.0f, pegas >= %.1f, transp >= %.1f' % (
    max(x[1] for x in bs), max(x[2] for x in bs), min(x[3] for x in bs), min(x[4] for x in bs)))
mean = lambda xs: sum(xs) / len(xs)
print('médias tensão/base: suc %.0f/%.0f quedas %.2f/%.2f reach %.0f/%.0f pegas %.1f/%.1f transp %.1f/%.1f' % (
    mean([x[0] for x in ts]), mean([x[0] for x in bs]), mean([x[1] for x in ts]), mean([x[1] for x in bs]),
    mean([x[2] for x in ts]), mean([x[2] for x in bs]), mean([x[3] for x in ts]), mean([x[3] for x in bs]),
    mean([x[4] for x in ts]), mean([x[4] for x in bs])))
print('soma sucessos 1000-1999: tensão %d base %d; mais sucessos na mesma seed: %d de 9' % (
    sum(x[0] for x in ts), sum(x[0] for x in bs), sum(t[0] > b[0] for t, b in zip(ts, bs))))
for arm in ('so_tensao', 'base'):
    print(arm, 'sucessos por janela (soma):', [sum(new[arm][str(s)]['windows'][w]['successes'] for s in range(1, 10)) for w in W])
print('aberturas no release, 1000-1999: tensão %d base %d' % (
    sum(new['so_tensao'][str(s)]['windows'][R]['opens'] for s in range(1, 10)),
    sum(new['base'][str(s)]['windows'][R]['opens'] for s in range(1, 10))))
print('\n== s5/s9: os dois (original) / os dois (repete) / só esquecimento')
for s in (5, 9):
    o, r, e = old['os_dois'][str(s)], new['os_dois_repete'][str(s)], old['so_esquecimento'][str(s)]
    print('s%d 1º sucesso %s / %s / %s' % (s, o['firstSuccess'], r['firstSuccess'], e['firstSuccess']))
    for w in W + [R]:
        a, b, c = o['windows'][w], r['windows'][w], e['windows'][w]
        print('  %-9s suc %3d/%3d/%3d  reach %3.0f/%3.0f/%3.0f  transp %4.1f/%4.1f/%4.1f  pegas %4.1f/%4.1f/%4.1f  quedas %d/%d/%d' % (
            w, a['successes'], b['successes'], c['successes'], a['reach'], b['reach'], c['reach'],
            a['transports'], b['transports'], c['transports'], a['grasps'], b['grasps'], c['grasps'],
            a['drops'], b['drops'], c['drops']))
    print('  tensão do abrir: %.2f / %.2f' % (o['open_tension_credit'], r['open_tension_credit']))
od = [row(old['so_esquecimento'], s) for s in range(1, 10)]
print('limites do gêmeo (só esquecimento): reach <= %.0f, transp >= %.1f, pegas >= %.1f, quedas <= %.1f' % (
    max(x[2] for x in od), min(x[4] for x in od), min(x[3] for x in od), max(x[1] for x in od)))
