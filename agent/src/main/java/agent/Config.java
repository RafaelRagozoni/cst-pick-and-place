package agent;

import agent.credit.CreditSnapshot;
import agent.credit.Forgetting;
import agent.habit.MacroRule;
import agent.motivation.Drives;
import agent.motivation.Yields;
import agent.selection.Selectors;

/**
 * Every tunable of the agent, and the ablation conditions of cap4 4.6.1 as settings of them.
 *
 * <p>The values are starting points, not tuned results. Each one says what it is in the units the
 * code uses; cap4 names most of them without fixing a number.
 */
public final class Config {

    public String condition = "C0";

    // --- Drive Generator (cap4 4.3.2) -----------------------------------------
    /**
     * Per-drive gain applied before DriveMO, indexed by Drives.*. Effort starts at 0 (bootstrap); the
     * Tension is 0 here and set to tensionGain by the Drive Generator when {@link #tension} is on.
     */
    public double[] gains = {1.0, 1.0, 1.0, 0.0, 0.0};
    /** Effort's gain in Phase 2 (refinement), cap4 4.6.2. */
    public double effortRefineGain = 1.0;
    /** Task level = target distance / this, capped at 1. Meters; ~ the arm's reach across the table. */
    public double taskDistanceScale = 0.5;
    /**
     * w of vault spec CRE-01: what one task stage weighs in the Task level, against the current
     * stage's distance, which weighs 1. Task = (w * stages left, the current one counted, + distance
     * term) / (4w + 1), and 0 when done (TaskStages#taskLevel). Completing a stage lowers it by
     * w / (4w + 1), and undoing one raises it as much, so Credit Assignment credits the jump: letting
     * the cube go mid-transport is charged the progress it undoes. 0 = the Task before CRE-01,
     * distance only: its target moves at each stage change, Credit zeroes that jump, and dropping the
     * cube cost nothing (P1: 95% of grasps ended with the cube dropped away from the pad).
     */
    public double taskStageWeight = 1.0;
    /** Safety rises as a joint comes within this many radians of its limit. */
    public double safetyMargin = Math.toRadians(15);
    /** Effort level = cycles on the current goal / this. */
    public double effortScale = 100.0;
    /**
     * Curiosity level = 1 / (1 + novelty / noveltyScale): 1 when bored, toward 0 when novel, 0.5 at
     * novelty == noveltyScale. NOT calibrated. In a live C0 run (2026-10-14, 3000 steps) novelty had
     * median 0.006 and 90th percentile 0.066, so at 1.0 Curiosity sits near 0.97 and holds the goal
     * almost always. Setting it to the median (0.01) made the run lock into two habits that never
     * leave the home bin -- larger credit swings make greedy selection lock in sooner (README, "First
     * live runs"). Fix selection before calibrating this.
     */
    public double noveltyScale = 1.0;
    /** k nearest neighbours in the novelty archive. */
    public int noveltyK = 5;
    /** A characterization enters the archive when its sparseness exceeds this many bins. */
    public double archiveAddThreshold = 1.0;
    public int archiveCap = 5000;
    /** Per-cycle decay of bin visit counts: 0.9997 halves a count in ~2300 cycles (~5 episodes). */
    public double visitDecay = 0.9997;
    /** Weight of the holding and contact events in the characterization, in bins. */
    public double salience = 3.0;
    /**
     * Curiosity = boredom * yield, the yield by name (Yields.byName), or --curiosity: "none" (yield
     * 1, cap4 as written), "count", "count:<W>", "lp", "lp:<W>"; W the cycles of its running mean.
     * "none" is NOT a safe default but the old behavior, kept to compare with earlier batches: with
     * it Task cannot take the goal from Curiosity at all (Task is capped at 1, it must beat Curiosity
     * by goalHysteresis, and boredom sits at ~0.995). Vault spec CUR-01; README, "Curiosity that runs
     * out".
     */
    public String curiosityYield = "none";

    // --- Goal Generator (cap4 4.3.3) -------------------------------------------
    /** A drive must exceed the one that set the current goal by this much to replace it. */
    public double goalHysteresis = 0.1;
    /** Safety at or above this (after gain) sets the goal regardless of the others (subsumption). */
    public double safetyOverride = 0.5;
    /**
     * Curiosity's goal is met when its boredom falls below this -- boredom, not the level: a low
     * yield is exploring having stopped paying, not novelty found.
     */
    public double curiosityGoalMet = 0.3;
    /** Safety's goal is met when the raw Safety level falls below this. */
    public double safetyGoalMet = 0.2;

    // --- Credit Assignment (cap4 4.3.4) ----------------------------------------
    /**
     * Eligibility trace decay per cycle. C3 sets 0: only the habit that just executed is credited.
     * Was 0.9 until 2026-10-16: with primitives that last one cycle, each execution's credit was
     * shared with the ~30 executions after it, and ~60% of a habit's recorded credit was what the
     * habits after it did (a habit's own effect on Task kept its sign in 81-89% of repeats in a bin,
     * its recorded credit in 67-73%). At 0.5 a trace lasts ~7 cycles, ~2 executions' worth of weight.
     */
    public double lambda = 0.5;
    /**
     * Task credit is progress beyond the closest the arm came in the last this-many cycles of the
     * current stage: a cycle's Task credit is max(0, lowest recent Task level - this cycle's).
     * Coming back to where it had been earns nothing and moving away is not charged, so going back
     * and forth pays nothing. 0 = the plain per-cycle change. Live at 20 (2026-10-16, README
     * "Credit, round 1") it was worse in every seed: 70% of executions earn exactly 0, and the gap
     * between the best and worst habit in a bin fell 4-5x. Off.
     */
    public int progressWindow = 0;
    /**
     * With progressWindow on: a cycle that moves away from the target is charged its plain change
     * (negative), as with progressWindow 0, instead of 0. Only coming back over ground covered in
     * the window earns nothing. Off: moving away earns 0 too.
     */
    public boolean progressChargesRetreat = false;
    /**
     * A step's drive changes are credited minus what a step in its context (goal, state bin)
     * changes whatever runs there: an exponential running mean per context, this the weight of each
     * new step. It takes out what happens anyway -- Curiosity rising as a bin grows familiar charged
     * every habit that ran there. Per step, not per cycle times the step's length: scaled by
     * length, 44-cycle grabs were charged dozens of one-cycle bin crossings. 0 = no baseline. Live
     * at 0.1 (2026-10-16, README "Credit, round 1") no clear gain: a baseline every habit in a
     * context shares barely changes their ranking there. Off.
     */
    public double baselineRate = 0.0;
    /** Traces below this are dropped. */
    public double traceFloor = 0.01;
    /** False in C6: no credit updates at all. */
    public boolean creditUpdates = true;

    // --- Behavior Generator (cap4 4.3.5) ---------------------------------------
    /**
     * How a stored credit is read when scoring. cap4 says credit "accumulates"; read as a raw SUM, a
     * habit's score grows with how often it ran rather than with how well, and a context's sum and the
     * total it falls back to are on different scales. MEAN reads credit per execution. Both are
     * stored, so this is a reading choice, not a different learner.
     */
    public CreditSnapshot.Read creditRead = CreditSnapshot.Read.MEAN;
    /**
     * How the scores become a choice, by name (Selectors.byName). Swapping the mechanism is this one
     * line, or --selection: "greedy" (cap4 as written), "ucb", "ucb:<c>", "thompson". C6 sets
     * "random" and takes no other (withSelection).
     */
    public String selection = "greedy";
    /**
     * How many executions' worth of weight the repertoire's reference spread has in each habit's
     * spread (CreditSnapshot#spread): a habit run once has the reference; after this many more its
     * own results weigh as much. Before 2026-10-16 one spread was pooled over every execution, and a
     * no-op repeated thousands of times set it to ~0 for every habit.
     */
    public double spreadPriorWeight = 2.0;
    /**
     * n0 of vault spec CRE-01: how many executions' worth of weight a habit's record elsewhere has
     * where it has few or none, in a context with the cube in the hand (CreditTable#holdsTheCube).
     * There a habit's value under (goal, state bin) is its mean there shrunk toward its mean under
     * the same goal holding the cube (CreditTable#middleContext), or toward its total where that has
     * none: (sum here + n0 * that mean) / (executions here + n0). UCB's and Thompson's counts add n0
     * too, so a habit that ran elsewhere is no longer untried there: only a habit never run anywhere
     * is. In P1 the forced draws were 61% of the choices with the cube held in the first 500 episodes
     * (24-35% after), and 53-87% of the grab_open picks while holding (tools/carry_report.py).
     * Without the cube, and everywhere at 0, the rule before CRE-01: the context's mean, else the
     * total, and every habit not yet run in a context tried there first, in random order. Borrowing
     * without the cube too (commit 8253182) ended those draws, the agent's exploration, and 7 of 9
     * P1 seeds never reached a first success (spec amendment, 2026-10-28). Needs creditRead MEAN.
     */
    public double contextPriorWeight = 2.0;
    /**
     * How the memory of a habit left unused fades (vault spec ENV-01, D1), as "START,STEP,EVERY" or
     * "none" (Forgetting.byName; the table of what is left is in Forgetting): every episode a credit
     * cell goes without an execution multiplies its memory by a factor that starts at START and drops
     * by STEP every EVERY such episodes. The value read shrinks toward 0 and UCB's count fades, so the
     * agent comes back to what it gave up -- in C4's P1, one early failure of grab_open in release
     * with the cube held, and it never opened there again (code_notes entry 52). "none", the agent
     * before ENV-01; --forgetting on the command line (D4: off by default). Needs creditRead MEAN.
     */
    public String forgetting = "none";
    /**
     * D2 of vault spec ENV-01: the borrowed weight (contextPriorWeight) is capped by what the lender
     * -- the middle context, or the total -- knows: its executions, aged when forgetting is on. With
     * the fixed weight a lender that has forgotten still lends as two executions, and the count UCB
     * sees with the cube held never falls below it. Its own switch, off by default (D3): even without
     * forgetting it changes the agent, a lender with one execution lending with weight 1, not 2.
     * --borrowed-weight-capped true on the command line.
     */
    public boolean borrowedWeightCapped = false;
    /**
     * The tension of finishing (vault spec TEN-01): a fifth drive, 1 minus the lowest Task level so
     * far in the episode, 0 at success (FinishingTension), credited only when it falls -- which only
     * success does. It pays the habit that finishes the task the part already done, while a drop
     * pays nothing through it: the tension does not fall when the stage regresses. At release with
     * the cube, opening breaks even at ~21% of hits instead of ~78% (spec TEN-01, "As contas").
     * Off by default (D10): its gain stays 0 and the agent is the one before TEN-01. Needs the Task
     * (C5 has none). --tension true on the command line.
     */
    public boolean tension = false;
    /** The tension's gain when it is on (TEN-01 D9: 1, the Task's). */
    public double tensionGain = 1.0;
    /**
     * Where the gripper's state enters (vault spec VAL-01, G2): "none", the agent before VAL-01;
     * "credit", the context credit is recorded under gains a "g" field -- open, closing, closed on
     * nothing (Characterization.gripperState) -- so turning the wrist with the gripper open and
     * waiting while it closes stop sharing one credit; "credit-and-novelty", the Curiosity's bin and
     * novelty vector gain it too. --gripper-in-context on the command line (D8: none by default).
     */
    public String gripperInContext = GRIPPER_NONE;
    /**
     * The value of a context (vault spec VAL-01, V1): with it, a step's credit is what the drives did
     * during it plus this discount to the power of the step's cycles times the value of the context
     * it ended in -- what usually followed being there until the episode ended, a memory of past
     * episodes, not a prediction (D12) -- and the habits before it get the difference to what was
     * expected (TD). Null, the agent before VAL-01. Only
     * the Task and the tension use it (D5). The batches run 1, no discount (D10): speed is not a goal,
     * and the episode's time limit already makes a slow path worth less. A discount below 1 makes a
     * change k ticks later count discount^k -- faster success worth more; kept for when speed
     * matters (spec Deferred). --context-value-discount on the command line.
     */
    public Double contextValueDiscount = null;

    // Not public: Config.class.getFields() is what a checkpoint and agent.json are checked against.
    static final String GRIPPER_NONE = "none";
    static final String GRIPPER_IN_CREDIT = "credit";
    static final String GRIPPER_IN_CREDIT_AND_NOVELTY = "credit-and-novelty";

    /** Whether the credit context carries the gripper's state (VAL-01 G2, both variants). */
    public boolean gripperInCredit() {
        return !gripperInContext.equals(GRIPPER_NONE);
    }

    /** Whether the Curiosity's bin and novelty vector carry it too (VAL-01 D3, second variant). */
    public boolean gripperInNovelty() {
        return gripperInContext.equals(GRIPPER_IN_CREDIT_AND_NOVELTY);
    }

    /** Whether a step's credit adds the value of the context it ended in (VAL-01 V1). */
    public boolean contextValueOn() {
        return contextValueDiscount != null;
    }

    // --- HabitLearner (cap4 4.4) -------------------------------------------------
    /** False in C4 and C6: the pool stays the primitives. Credit is still copied in (C4). */
    public boolean generation = true;
    /** False in C2: no parallel fusion and no macros. */
    public boolean fusion = true;
    /**
     * How the steps that led to a Task goal become a macro (vault spec MAC-01), by name
     * (MacroRule.byName): "none" builds none, the agent before MAC-01; "copy" keeps every step (the
     * control); "sum" each joint's net turn between gripper events, as one parallel step. Needs
     * generation and fusion on, so C2, C4 and C6 refuse any other than none. --macro on the command
     * line; a protocol batch refuses the flag and runs this default.
     */
    public String macroRule = "none";
    /**
     * Most macros the pool holds at once, retired ones not counted (MAC-01 D10): a guard until
     * culling (REM-01) exists. P1's stretches would make ~41 per seed in 2000 episodes. A macro
     * refused for it is logged (macro event "refused").
     */
    public int maxActiveMacros = 100;
    /**
     * The challenger's slot (vault spec MAC-02): every starting point keeps its current macro, at most
     * one challenger, one waiting macro and the losers it remembers, and a macro new to a starting
     * point that already has one competes instead of being dropped unless shorter (MAC-01 D4). Only
     * the current macros count toward maxActiveMacros (D11). Needs a macro rule. --macro-challenger
     * on the command line (D12: off by default, the agent of MAC-01).
     */
    public boolean macroChallenger = false;
    /**
     * Amendment 1 of vault spec MAC-02, "duelo E+1": a duel tied on the stage is decided by the next
     * stage met in the same episode before the credit. Needs macroChallenger. --duel-next-stage on
     * the command line (off by default: the duel of MAC-02).
     */
    public boolean duelNextStage = false;
    /**
     * Credit through the chain of stages (vault spec COR-01, of the bucket brigade's family): when an
     * episode ends, the chain of stage attempts that stayed standing is paid, each concluded stage
     * paying the sets of the stages before it, in the Task's part of the credit (agent.credit.
     * StageChain). The per-cycle credit and the trace stay as they are. --chain-credit on the command
     * line (off by default: the agent before it).
     */
    public boolean chainCredit = false;
    /**
     * d, what one concluded stage is worth to the stage before it (COR-01, D6 and D11): the Task's
     * stage step, taskStageWeight / (taskStageWeight * 4 + 1), which is 0.2 at today's weight 1. Kept
     * as its own number, not derived, because the spec plans runs with 0.1 and 0.4 (its open item 11).
     */
    public double chainCreditStageStep = 0.2;
    /**
     * f, the part of a conclusion that passes one stage further back (COR-01, D10): the stage just
     * before gets d * f, the one before it d * f^2. The spec plans runs with 0.25 and 0.125 (item 10).
     */
    public double chainCreditPassFraction = 0.5;
    /**
     * A visit to a stage of at most this many ticks, between two stretches of one same stage, does
     * not split the attempt (COR-01, amendment 1 to D4): the agent's stage flickers at a stage's
     * border. 2 covers 37-47% of such visits in the reference batch, and 3 or 4 paid the same.
     */
    public int chainCreditBriefVisitTicks = 2;

    // --- buffers -------------------------------------------------------------------
    public int executionBufferSize = 4096;

    /** Refuse settings that mean nothing, when a mind starts rather than at its first cycle. */
    public void validate() {
        if (!(taskStageWeight >= 0)) {
            throw new IllegalArgumentException("taskStageWeight needs >= 0, got " + taskStageWeight);
        }
        if (!(contextPriorWeight >= 0)) {
            throw new IllegalArgumentException("contextPriorWeight needs >= 0, got "
                    + contextPriorWeight);
        }
        if (!macroRule.equals("none") && !(generation && fusion)) {
            throw new IllegalArgumentException("macro rule '" + macroRule + "' needs generation and "
                    + "fusion on, and " + condition + " turns " + (generation ? "fusion" : "generation")
                    + " off: the rule would build nothing");
        }
        if (macroChallenger && macroRule.equals("none")) {
            throw new IllegalArgumentException("the challenger's slot (MAC-02) needs a macro rule: "
                    + "set --macro copy or sum");
        }
        if (duelNextStage && !macroChallenger) {
            throw new IllegalArgumentException("the duel's next stage (MAC-02, amendment 1) needs the "
                    + "challenger's slot: set --macro-challenger on");
        }
        if (chainCredit && gains[Drives.TASK] == 0.0) {
            throw new IllegalArgumentException("the chain credit (COR-01) pays in the Task's part of "
                    + "the credit, and " + condition + " has no Task (its gain is 0): set it off");
        }
        if (chainCredit && !(chainCreditStageStep > 0)) {
            throw new IllegalArgumentException("chainCreditStageStep needs > 0 with the chain credit "
                    + "on, got " + chainCreditStageStep);
        }
        if (chainCredit && chainCreditBriefVisitTicks < 0) {
            throw new IllegalArgumentException("chainCreditBriefVisitTicks needs >= 0, got "
                    + chainCreditBriefVisitTicks);
        }
        if (chainCredit && !(chainCreditPassFraction > 0 && chainCreditPassFraction <= 1)) {
            throw new IllegalArgumentException("chainCreditPassFraction needs 0 < f <= 1, got "
                    + chainCreditPassFraction);
        }
        if (maxActiveMacros < 0) {
            throw new IllegalArgumentException("maxActiveMacros needs >= 0, got " + maxActiveMacros);
        }
        if (tension && gains[Drives.TASK] == 0.0) {
            throw new IllegalArgumentException("tension is 1 minus the Task's lowest level, and "
                    + condition + " has no Task (its gain is 0): set tension off");
        }
        if (tension && !(tensionGain > 0)) {
            throw new IllegalArgumentException("tensionGain needs > 0 with tension on, got "
                    + tensionGain);
        }
        if (!Forgetting.byName(forgetting).isOff() && creditRead == CreditSnapshot.Read.SUM) {
            throw new IllegalArgumentException("forgetting " + forgetting + " shrinks a mean toward 0,"
                    + " and creditRead SUM reads none: set it to none");
        }
        if (!gripperInContext.equals(GRIPPER_NONE) && !gripperInContext.equals(GRIPPER_IN_CREDIT)
                && !gripperInContext.equals(GRIPPER_IN_CREDIT_AND_NOVELTY)) {
            throw new IllegalArgumentException("gripperInContext is " + GRIPPER_NONE + ", "
                    + GRIPPER_IN_CREDIT + " or " + GRIPPER_IN_CREDIT_AND_NOVELTY + ", got "
                    + gripperInContext);
        }
        if (contextValueOn() && !(contextValueDiscount >= 0.0 && contextValueDiscount <= 1.0)) {
            throw new IllegalArgumentException("contextValueDiscount needs 0..1, got "
                    + contextValueDiscount);
        }
        if (contextValueOn() && !macroRule.equals("none")) {
            // A macro's steps all carry the context its plan started in, so bootstrapping each step
            // would add the value of every intermediate context to one execution. A macro needs the
            // value only at its end (the SMDP form, Sutton, Precup & Singh 1999): not built yet.
            throw new IllegalArgumentException("the context value (VAL-01) bootstraps every step, and"
                    + " macro rule '" + macroRule + "' makes steps of one execution: set it to none");
        }
        if (contextValueOn() && baselineRate > 0) {
            throw new IllegalArgumentException("the context value adds what followed a step to its "
                    + "change, and baselineRate subtracts what a step there usually changes: set it 0");
        }
        if (contextValueOn() && creditRead == CreditSnapshot.Read.SUM) {
            throw new IllegalArgumentException("the context value is a mean, and creditRead SUM "
                    + "reads sums: the two would add different things");
        }
        if (contextPriorWeight > 0 && creditRead == CreditSnapshot.Read.SUM) {
            throw new IllegalArgumentException("contextPriorWeight " + contextPriorWeight
                    + " shrinks a mean toward a mean, and creditRead SUM reads none: set it to 0");
        }
    }

    /** Set the Curiosity yield by name, refusing a bad name now rather than at the first cycle. */
    public Config withCuriosity(String name) {
        Yields.byName(name);
        curiosityYield = name;
        return this;
    }

    /** Set the macro rule by name ("none", or one MacroRule.byName knows), refusing a bad one now. */
    public Config withMacroRule(String name) {
        if (!name.equals("none")) {
            MacroRule.byName(name);
        }
        macroRule = name;
        return this;
    }

    /** Set the selection by name, refusing a bad name now rather than at the first cycle. */
    public Config withSelection(String name) {
        Selectors.byName(name);
        if (condition.equals("C6") && !name.equals("random")) {
            throw new IllegalArgumentException(
                    "C6 is the random baseline: selection '" + name + "' would make it another run");
        }
        selection = name;
        return this;
    }

    public static Config forCondition(String c) {
        Config k = new Config();
        k.condition = c;
        switch (c) {
            case "C0":
                break;
            case "C1":                                  // no Curiosity
                k.gains[Drives.CURIOSITY] = 0.0;
                break;
            case "C2":                                  // no fusion
                k.fusion = false;
                break;
            case "C3":                                  // one-step credit
                k.lambda = 0.0;
                break;
            case "C4":                                  // pool frozen at the primitives
                k.generation = false;
                break;
            case "C5":                                  // Curiosity only: no Task, no Effort, ever
                k.gains[Drives.TASK] = 0.0;
                k.effortRefineGain = 0.0;
                break;
            case "C6":                                  // random baseline
                k.selection = "random";
                k.creditUpdates = false;
                k.generation = false;
                break;
            default:
                throw new IllegalArgumentException("unknown condition " + c + " (C0..C6)");
        }
        return k;
    }
}
