"""Facts of the deck "como o agente funciona" (a companion to the 2026-11-11 meeting): every number
it shows, read from the agent's source at the commit the ENV-01 runs used, and from real runs.

    python3 slides/reunioes/2026-11-11-agente/fatos.py    # -> fatos.json beside this file

The source is read from the main checkout (~/Mestrado/Simulation, the parent of sf.RUNS), not from
this worktree: the slides branch does not carry the ENV-01 code. Its commit goes in every fonte.

  - settings: Config.java defaults, the constants of StepCompletion, Characterization, TaskStages,
    SumRule and coppelia_environment/actions.py, parsed from the text (a missing one fails loudly).
  - one real decision: ENV-01 (forgetting + D2) seed 1, the first episode with a success, the cycle
    where grab_open is chosen under release with the cube held -- the episode of the ENV-01 video.
  - its eligibility trace: the habits that ran before that open, weighed lambda^(cycles since each
    last ended), as CreditAssignmentCodelet.credit does when the open's step is credited.
  - two real macros: MAC-01 amendment, seed 1, from the checkpoints (copy: macro_grasp_1; sum:
    macro_grasp_2).
"""
import gzip
import json
import math
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', '..', 'tools'))
import slide_facts as sf                        # noqa: E402

SIM = os.path.dirname(sf.RUNS)
JAVA = os.path.join(SIM, 'agent', 'src', 'main', 'java', 'agent')
COMMIT = subprocess.run(['git', '-C', SIM, 'rev-parse', '--short', 'HEAD'], capture_output=True,
                        text=True, check=True).stdout.strip()

DECISION_BATCH = '2026-11-10_1015_C4_ucb-0.1_lp_forget0.999-0.001-10_capped_env01-esquecimento'
DECISION_SEED = 1
MACRO_BATCH = '2026-11-06_2025_C0_ucb-0.1_lp_macro-%s_emenda1'
COPY_MACRO, SUM_MACRO = 'macro_grasp_1', 'macro_grasp_2'
FORGET_AGES = (100, 200, 300)


def src(relative):
    with open(os.path.join(JAVA, relative), encoding='utf-8') as source:
        return source.read()


def constant(relative, name):
    """The value of `name = <expr>;` in a Java file: a number, Math.toRadians(x), an array or a
    string. Fails if absent or ambiguous."""
    found = re.findall(r'(?:double|int|boolean|String|double\[\])\s+%s\s*=\s*([^;]+);' % re.escape(name),
                       src(relative))
    if len(found) != 1:
        raise SystemExit('%s: %d definitions of %s' % (relative, len(found), name))
    expr = found[0].strip()
    if expr.startswith('"'):
        return expr.strip('"')
    if expr in ('true', 'false'):
        return expr == 'true'
    expr = expr.replace('Math.toRadians', 'radians').replace('{', '[').replace('}', ']')
    if not re.fullmatch(r'[0-9eE.+\-*/ (),\[\]radians]+', expr):
        raise SystemExit('%s: %s = %s is not a plain number' % (relative, name, found[0]))
    return eval(expr, {'__builtins__': {}}, {'radians': math.radians})


def python_constant(relative, name):
    text = open(os.path.join(SIM, relative), encoding='utf-8').read()
    found = re.findall(r'^%s\s*=\s*([^#\n]+)' % re.escape(name), text, re.M)
    if len(found) != 1:
        raise SystemExit('%s: %d definitions of %s' % (relative, len(found), name))
    return eval(found[0].strip().replace('math.radians', 'radians'), {'__builtins__': {}},
                {'radians': math.radians})


def fmt(value, decimals=0):
    return sf.fmt_number(value, decimals)


def deg(rad, decimals=0):
    return fmt(math.degrees(rad), decimals) + '°'


def where(relative, name):
    return '%s, %s (commit %s)' % (relative, name, COMMIT)


# --- one real decision and its trace ------------------------------------------------------------
def first_success_episode(seed_dir):
    with open(os.path.join(seed_dir, 'agent.out'), errors='replace') as out:
        for line in out:
            if 'success true' in line:
                return int(re.search(r' ep +(\d+) ', line).group(1))
    raise SystemExit('no success in %s' % seed_dir)


def decision(seed_dir, episode):
    """The cycle grab_open is chosen under release with the cube held, in that episode; every cycle
    of the episode up to it; and the tick the open's step ended (the first with another plan)."""
    cycles, chosen = [], None
    with gzip.open(os.path.join(seed_dir, 'log.jsonl.gz'), 'rt') as log:
        for line in log:
            record = json.loads(line)
            if record.get('episode') != episode:
                if cycles:
                    break
                continue
            if chosen is not None:
                if record.get('plan') != chosen.get('plan'):
                    return chosen, cycles, record['step']
                continue
            cycles.append(record)
            previous = cycles[-2] if len(cycles) > 1 else None
            if (record.get('goal') == 'release' and record.get('habit_id') == 'grab_open'
                    and record['obs']['innerSense']['gripper']['isHolding']
                    and (previous is None or previous.get('plan') != record.get('plan'))):
                chosen = record
    raise SystemExit('no open under release with the cube held in episode %d, or it never ended'
                     % episode)


def trace(cycles, open_end, lam, floor):
    """(ticks ago, habit, weight) when the open's step is credited, at the tick it ended: each habit
    weighs lambda to the ticks since its last execution ended, the open itself 1, and those under the
    floor drop out (CreditAssignmentCodelet.credit). An execution ends on the tick the next plan
    starts: the PlanTracker loads the next one in the same cycle."""
    last_end = {}
    for position, record in enumerate(cycles[:-1]):
        nxt = cycles[position + 1]
        if record.get('habit_id') and nxt.get('plan') != record.get('plan'):
            last_end[record['habit_id']] = nxt['step']
    last_end['grab_open'] = open_end
    return sorted((open_end - end, habit, lam ** (open_end - end)) for habit, end in last_end.items())


def situation(record):
    """Characterization.key of one logged observation, through its Python twin metrics.characterise
    (CharacterizationParityTest keeps the two equal): the parts e, c, h, k, d as the key writes them."""
    sys.path.insert(0, os.path.join(SIM, 'coppelia_environment'))
    import metrics                                                       # noqa: E402
    eef, cube, holding, contact, disp = metrics.characterise(record['obs'])
    return {'e': 'e' + ','.join(str(v) for v in eef), 'c': 'c' + ','.join(str(v) for v in cube),
            'h': 'h%d' % holding, 'k': 'k%d' % contact, 'd': 'd%d' % disp}


# --- real macros ----------------------------------------------------------------------------------
def macro(arm, macro_id):
    path = os.path.join(sf.run_path(MACRO_BATCH % arm), 's1', 'checkpoint.json.gz')
    with gzip.open(path, 'rt') as checkpoint:
        built = json.load(checkpoint)['learner']['built']
    for habit in built:
        if habit['id'] == macro_id:
            return habit, path
    raise SystemExit('%s not in %s' % (macro_id, path))


def chip(command):
    if command['action'] == 'GRAB':
        return 'abre' if command['force'] < 0 else 'fecha'
    angle = math.degrees(command['angle'])
    return 'j%d %s%s°' % (command['joint'], '+' if angle > 0 else sf.MINUS, fmt(abs(angle)))


def main():
    facts = sf.FactSheet()
    cfg = 'Config.java'

    # the cycle
    codelets = sorted(f for f in os.listdir(os.path.join(JAVA, 'codelets'))
                      if f.endswith('Codelet.java') and f != 'AgentCodelet.java')
    facts.add('ag.n_codelets', len(codelets), str(len(codelets)),
              'agent/codelets/*Codelet.java sem AgentCodelet (commit %s)' % COMMIT)
    schedule = re.search(r'schedule = List\.of\(([^)]*)\)', src('AgentMind.java')).group(1)
    facts.add('ag.n_chamadas', len(schedule.split(',')), str(len(schedule.split(','))),
              where('AgentMind.java', 'schedule'))
    tick = constant('sim/StepCompletion.java', 'TICK_SECONDS')
    facts.add('ag.tick_ms', tick, fmt(tick * 1000) + ' ms', where('sim/StepCompletion.java', 'TICK_SECONDS'))

    # Sensory: the bin
    pos_bin = constant('motivation/Characterization.java', 'POS_BIN')
    disp_bin = constant('motivation/Characterization.java', 'DISP_BIN')
    facts.add('ag.bin_cm', pos_bin, fmt(pos_bin * 100) + ' cm', where('motivation/Characterization.java', 'POS_BIN'))
    facts.add('ag.disp_cm', disp_bin, fmt(disp_bin * 100) + ' cm', where('motivation/Characterization.java', 'DISP_BIN'))
    dims = constant('motivation/Characterization.java', 'DIMS')
    facts.add('ag.bin_dims', dims, str(dims), where('motivation/Characterization.java', 'DIMS'))

    n_drives = constant('motivation/Drives.java', 'N')
    facts.add('ag.n_drives', n_drives, str(n_drives), where('motivation/Drives.java', 'N'))
    n_stages = len(re.search(r'STAGES = \{([^}]*)\}', src('task/TaskStages.java')).group(1).split(','))
    facts.add('ag.n_etapas', n_stages, str(n_stages), where('task/TaskStages.java', 'STAGES'))

    # Drives
    gains = constant(cfg, 'gains')
    facts.add('ag.ganhos', gains, ' / '.join(fmt(g) for g in gains), where(cfg, 'gains'))
    task_scale = constant(cfg, 'taskDistanceScale')
    facts.add('ag.task_escala', task_scale, fmt(task_scale * 100) + ' cm', where(cfg, 'taskDistanceScale'))
    w = constant(cfg, 'taskStageWeight')
    facts.add('ag.peso_etapa', w, fmt(w), where(cfg, 'taskStageWeight'))
    margin = constant(cfg, 'safetyMargin')
    facts.add('ag.margem_seg', margin, deg(margin), where(cfg, 'safetyMargin'))
    effort = constant(cfg, 'effortScale')
    facts.add('ag.esforco_escala', effort, fmt(effort), where(cfg, 'effortScale'))
    refine = constant(cfg, 'effortRefineGain')
    facts.add('ag.ganho_fase2', refine, fmt(refine), where(cfg, 'effortRefineGain'))

    # Goals
    for key, name in (('histerese', 'goalHysteresis'), ('seg_assume', 'safetyOverride'),
                      ('cur_cumprido', 'curiosityGoalMet'), ('seg_cumprido', 'safetyGoalMet')):
        value = constant(cfg, name)
        facts.add('ag.' + key, value, fmt(value, 1), where(cfg, name))
    for key, name in (('alcance_cm', 'REACH_DIST'), ('pad_cm', 'TRANSPORT_XY'), ('ergue_cm', 'TRANSPORT_MIN_LIFT')):
        value = constant('task/TaskStages.java', name)
        facts.add('ag.' + key, value, fmt(value * 100) + ' cm', where('task/TaskStages.java', name))
    settle = constant('task/TaskStages.java', 'SETTLE_STEPS')
    facts.add('ag.parado_ticks', settle, str(settle), where('task/TaskStages.java', 'SETTLE_STEPS'))

    # Habits: the primitives
    actions = 'coppelia_environment/actions.py'
    angle = python_constant(actions, 'PRIMITIVE_ANGLE')
    speed = python_constant(actions, 'JOINT_SPEED')
    force = python_constant(actions, 'GRIP_FORCE_N')
    facts.add('ag.prim_angulo', angle, deg(angle), where(actions, 'PRIMITIVE_ANGLE'))
    facts.add('ag.prim_vel', speed, fmt(speed, 1) + ' rad/s', where(actions, 'JOINT_SPEED'))
    facts.add('ag.forca', force, fmt(force) + ' N', where(actions, 'GRIP_FORCE_N'))
    joints = int(re.search(r'for j in range\((\d+)\)', open(os.path.join(SIM, actions)).read()).group(1))
    facts.add('ag.n_juntas', joints, str(joints), where(actions, 'primitive_repertoire'))
    n_primitives = joints * 2 + 2
    facts.add('ag.n_primitivos', n_primitives, str(n_primitives),
              where(actions, 'primitive_repertoire') + ': duas por junta, mais abrir e fechar')

    # PlanTracker: when a step ends
    tol = constant('sim/StepCompletion.java', 'ANGLE_TOL')
    facts.add('ag.tol_angulo', tol, deg(tol, 1), where('sim/StepCompletion.java', 'ANGLE_TOL'))
    cap = constant('sim/StepCompletion.java', 'STEP_TICK_CAP')
    facts.add('ag.teto_ticks', cap, str(cap), where('sim/StepCompletion.java', 'STEP_TICK_CAP'))
    grip = constant('sim/StepCompletion.java', 'GRIP_MIN_TICKS')
    facts.add('ag.garra_ticks', grip, str(grip), where('sim/StepCompletion.java', 'GRIP_MIN_TICKS'))

    # Credit
    lam = constant(cfg, 'lambda')
    floor = constant(cfg, 'traceFloor')
    facts.add('ag.lambda', lam, fmt(lam, 1), where(cfg, 'lambda'))
    facts.add('ag.piso', floor, fmt(floor, 2), where(cfg, 'traceFloor'))
    longest = max(k for k in range(1, 100) if lam ** k >= floor)
    facts.add('ag.traco_ciclos', longest, str(longest), 'maior k com λ^k ≥ piso (%s e %s, Config.java, commit %s)'
              % (fmt(lam, 1), fmt(floor, 2), COMMIT))
    for k in (1, 2, 3):
        facts.add('ag.peso_%d' % k, lam ** k, fmt(lam ** k, 3 if k == 3 else 2), 'λ^%d, λ de Config.java (commit %s)' % (k, COMMIT))
    n0 = constant(cfg, 'contextPriorWeight')
    facts.add('ag.n0', n0, fmt(n0), where(cfg, 'contextPriorWeight'))

    # Forgetting (ENV-01), the arm tested: 0.999, 0.001, 10
    start, step, every = 0.999, 0.001, 10
    facts.add_manual('ag.esq_regra', '0,999 / 0,001 / 10',
                     'spec ENV-01, D1; o braço testado (--forgetting 0.999,0.001,10, runs/%s)' % DECISION_BATCH)
    for age in FORGET_AGES:
        left = 1.0
        for k in range(1, age + 1):
            left *= max(0.0, start - step * ((k - 1) // every))
        facts.add('ag.esq_%d' % age, left, fmt(left, 2),
                  'W(%d) = ∏ max(0, 0,999 − 0,001·⌊(k−1)/10⌋), a regra de credit/Forgetting.java (commit %s)'
                  % (age, COMMIT))
        facts.add('ag.esq_idade_%d' % age, age, str(age), 'idades da tabela de credit/Forgetting.java')

    # Macros
    max_macros = constant(cfg, 'maxActiveMacros')
    facts.add('ag.max_macros', max_macros, str(max_macros), where(cfg, 'maxActiveMacros'))
    min_speed = constant('habit/SumRule.java', 'MINIMUM_JOINT_SPEED')
    facts.add('ag.vel_min', min_speed, fmt(min_speed, 2) + ' rad/s', where('habit/SumRule.java', 'MINIMUM_JOINT_SPEED'))
    copy_macro, copy_path = macro('copy', COPY_MACRO)
    sum_macro, sum_path = macro('sum', SUM_MACRO)
    rel = lambda p: os.path.relpath(p, SIM)                                    # noqa: E731
    facts.add('ag.copia_id', COPY_MACRO, COPY_MACRO, rel(copy_path))
    facts.add('ag.copia_passos', copy_macro['stretchSteps'], str(copy_macro['stretchSteps']),
              rel(copy_path) + ', stretchSteps de ' + COPY_MACRO)
    steps = sorted(set(c['step'] for c in copy_macro['commands']))
    facts.add('ag.copia_seq', None, ' → '.join(chip(c) for c in copy_macro['commands']),
              rel(copy_path) + ', commands de ' + COPY_MACRO)
    facts.add('ag.copia_n', len(steps), str(len(steps)), rel(copy_path) + ', passos de ' + COPY_MACRO)
    facts.add('ag.soma_id', SUM_MACRO, SUM_MACRO, rel(sum_path))
    facts.add('ag.soma_trecho', sum_macro['stretchSteps'], str(sum_macro['stretchSteps']),
              rel(sum_path) + ', stretchSteps de ' + SUM_MACRO)
    sum_steps = sorted(set(c['step'] for c in sum_macro['commands']))
    facts.add('ag.soma_n', len(sum_steps), str(len(sum_steps)), rel(sum_path) + ', passos de ' + SUM_MACRO)
    for index in sum_steps:
        commands = [c for c in sum_macro['commands'] if c['step'] == index]
        facts.add('ag.soma_p%d' % index, None, ' + '.join(chip(c) for c in commands),
                  rel(sum_path) + ', passo %d de %s' % (index, SUM_MACRO))
        moves = [c for c in commands if c['action'] == 'MOVE']
        if moves:
            facts.add('ag.soma_vel%d' % index, [c['speed'] for c in moves],
                      ' / '.join(fmt(c['speed'], 1) for c in moves) + ' rad/s',
                      rel(sum_path) + ', velocidades do passo %d de %s' % (index, SUM_MACRO))
    key = re.fullmatch(r'(\w+)\|e(-?\d+,-?\d+,-?\d+)c(-?\d+,-?\d+,-?\d+)h(\d)k(\d)d(-?\d+)',
                       sum_macro['initiation'])
    for part, name in zip(key.groups(), ('goal', 'e', 'c', 'h', 'k', 'd')):
        prefix = '' if name == 'goal' else name
        facts.add('ag.chave_' + name, part, prefix + part, rel(sum_path) + ', initiation de ' + SUM_MACRO)
    facts.add('ag.soma_contexto', sum_macro['initiation'], sum_macro['initiation'],
              rel(sum_path) + ', initiation de ' + SUM_MACRO)

    # One real decision
    seed_dir = os.path.join(sf.run_path(DECISION_BATCH), 's%d' % DECISION_SEED)
    episode = first_success_episode(seed_dir)
    record, cycles, open_end = decision(seed_dir, episode)
    log = 'runs/%s/s%d/log.jsonl.gz, ep. %d, tick %d' % (DECISION_BATCH, DECISION_SEED, episode, record['step'])
    facts.add('ag.dec_ep', episode, 'ep. %d' % episode, 'runs/%s/s%d/agent.out: 1º sucesso' % (DECISION_BATCH, DECISION_SEED))
    facts.add('ag.dec_tick', record['step'], str(record['step']), log)
    for drive, name in (('curiosity', 'cur'), ('task', 'task'), ('safety', 'seg'), ('effort', 'esf')):
        facts.add('ag.dec_%s' % name, record['drives'][drive], fmt(record['drives'][drive], 2), log + ', drives.' + drive)
    facts.add('ag.dec_goal', record['goal'], record['goal'], log + ', goal')
    facts.add('ag.dec_fonte', record['goalSource'], record['goalSource'], log + ', goalSource')
    choice = record['choice']
    facts.add('ag.dec_candidatos', choice['candidates'], str(choice['candidates']), log + ', choice.candidates')
    facts.add('ag.dec_aqui', choice['executionsHere'], fmt(choice['executionsHere']), log + ', choice.executionsHere')
    facts.add('ag.dec_emprestado', choice['priorCount'], fmt(choice['priorCount'], 2), log + ', choice.priorCount')
    facts.add('ag.dec_nunca', choice['untried'], str(choice['untried']), log + ', choice.untried')
    facts.add('ag.dec_selecao', record['selection'], record['selection'], log + ', selection')
    command = record['action'][0]
    for field in ('action', 'joint', 'angle', 'speed', 'force', 'step'):
        value = command[field]
        facts.add('ag.dec_c_' + field, value, value if isinstance(value, str) else fmt(value),
                  log + ', action[0].' + field)
    facts.add('ag.dec_repertorio', record['repertoire']['size'], str(record['repertoire']['size']), log + ', repertoire.size')
    facts.add('ag.dec_plano', record['plan'], fmt(record['plan']), log + ', plan (número da escolha na vida da seed)')
    weights = trace(cycles, open_end, lam, floor)
    facts.add('ag.abrir_ticks', open_end - record['step'], str(open_end - record['step']),
              log + ': ticks até o passo do abrir acabar (a garra parar)')
    for position, (ago, habit, weight) in enumerate(weights[:4]):
        facts.add('ag.tr%d_habito' % position, habit, habit, log + ': o %dº hábito mais recente ao fim do abrir' % (position + 1))
        facts.add('ag.tr%d_atras' % position, ago, str(ago), log + ': ticks entre o fim dele e o fim do abrir')
        facts.add('ag.tr%d_peso' % position, weight, fmt(weight, 3) if weight >= 0.001 else '< 0,001',
                  'λ^%d (λ de Config.java, commit %s)' % (ago, COMMIT))
        facts.add('ag.tr%d_fica' % position, weight >= floor, 'recebe' if weight >= floor else 'sai (abaixo do piso)',
                  'λ^%d contra o piso traceFloor (Config.java, commit %s)' % (ago, COMMIT))
    facts.add('ag.tr_n', sum(w >= floor for _, _, w in weights), str(sum(w >= floor for _, _, w in weights)),
              log + ': hábitos com peso ≥ piso ao fim do abrir')
    # The same episode, four moments: how the situation key follows the movement
    moments = [('inicio', 0)]
    reach = next(i for i, r in enumerate(cycles) if r['obs']['derived']['eefToCube'] <= constant('task/TaskStages.java', 'REACH_DIST'))
    grasp = next(i for i, r in enumerate(cycles) if r['obs']['innerSense']['gripper']['isHolding'])
    moments += [('chega', reach), ('pega', grasp), ('abre', len(cycles) - 1)]
    previous = None
    for name, index in moments:
        r = cycles[index]
        key = situation(r)
        where_ = log.replace('tick %d' % record['step'], 'tick %d' % r['step'])
        facts.add('ag.mv_%s_tick' % name, r['step'], str(r['step']), where_ + ', step')
        hand = r['obs']['innerSense']['eef']['pos']
        facts.add('ag.mv_%s_mao' % name, hand, ' / '.join(fmt(v * 100) for v in hand),
                  where_ + ', obs.innerSense.eef.pos, em cm')
        cube = r['obs']['vision']['cube']['pos']
        facts.add('ag.mv_%s_cubo' % name, cube, ' / '.join(fmt(v * 100) for v in cube),
                  where_ + ', obs.vision.cube.pos, em cm')
        facts.add('ag.mv_%s_task' % name, r['drives']['task'], fmt(r['drives']['task'], 2), where_ + ', drives.task')
        for part, text in key.items():
            facts.add('ag.mv_%s_%s' % (name, part), text, text, where_ + ': metrics.characterise (o par Python de Characterization.key)')
            changed = previous is not None and previous[part] != text
            facts.add('ag.mv_%s_%s_cls' % (name, part), changed, 'muda' if changed else 'igual',
                      'comparado com o momento anterior da tabela')
        previous = key
    keys = [tuple(situation(r).values()) for r in cycles]
    changes = sum(a != b for a, b in zip(keys, keys[1:]))
    facts.add('ag.mov_ticks', len(keys) - 1, str(len(keys) - 1), log + ': ticks do episódio até o abrir')
    facts.add('ag.mov_mudou', changes, str(changes), log + ': ticks em que a chave da situação mudou')
    facts.add('ag.mov_distintas', len(set(keys)), str(len(set(keys))), log + ': chaves diferentes até o abrir')
    window = constant('codelets/CreditAssignmentCodelet.java', 'DRIVE_CHANGE_WINDOW')
    facts.add('ag.janela_quedas', window, fmt(window), where('codelets/CreditAssignmentCodelet.java', 'DRIVE_CHANGE_WINDOW'))
    buffer = constant('Config.java', 'sensoryBufferSize')
    facts.add('ag.buffer_obs', buffer, str(buffer), where('Config.java', 'sensoryBufferSize'))

    # Java structure: the command as it travels, and the macro's whole Idea
    facts.add('ag.json_cmd', command, json.dumps(command), log + ', action[0]: o JSON que vai ao simulador')
    facts.add('ag.mc_origem', sum_macro['origin'], sum_macro['origin'], rel(sum_path) + ', origin de ' + SUM_MACRO)
    facts.add('ag.mc_pais', sum_macro['parents'], ' '.join(sum_macro['parents']), rel(sum_path) + ', parents de ' + SUM_MACRO)
    facts.add('ag.mc_unidades', sum_macro['stretchUnits'], fmt(sum_macro['stretchUnits'], 1),
              rel(sum_path) + ', stretchUnits de ' + SUM_MACRO)
    facts.add('ag.mc_aposentado', sum_macro['retired'], 'true' if sum_macro['retired'] else 'false',
              rel(sum_path) + ', retired de ' + SUM_MACRO)
    facts.add('ag.mc_n_cmds', len(sum_macro['commands']), str(len(sum_macro['commands'])),
              rel(sum_path) + ', commands de ' + SUM_MACRO)
    if len(sum_macro['commands']) != 6:
        raise SystemExit('the macro slide lists 6 commands; %s has %d' % (SUM_MACRO, len(sum_macro['commands'])))
    for index, c in enumerate(sum_macro['commands']):
        where_c = rel(sum_path) + ', commands[%d] de %s' % (index, SUM_MACRO)
        facts.add('ag.mc_r%d_action' % index, c['action'], c['action'], where_c)
        facts.add('ag.mc_r%d_joint' % index, c['joint'], fmt(c['joint']), where_c)
        facts.add('ag.mc_r%d_angle' % index, c['angle'], fmt(c['angle'], 3)
                  + (' (%s)' % deg(c['angle']) if c['action'] == 'MOVE' else ''), where_c)
        facts.add('ag.mc_r%d_speed' % index, c['speed'], fmt(c['speed'], 1), where_c)
        facts.add('ag.mc_r%d_force' % index, c['force'], fmt(c['force']), where_c)
        facts.add('ag.mc_r%d_step' % index, c['step'], str(c['step']), where_c)

    facts.add('ag.commit', COMMIT, COMMIT, 'git -C ~/Mestrado/Simulation rev-parse --short HEAD')
    facts.write(os.path.join(HERE, 'fatos.json'), 'python3 slides/reunioes/2026-11-11-agente/fatos.py')
    for key, fact in facts.facts.items():
        print('%-22s %s' % (key, fact['texto']))


if __name__ == '__main__':
    main()
