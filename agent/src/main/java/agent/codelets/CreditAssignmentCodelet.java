package agent.codelets;

import agent.Checkpoint;
import agent.Config;
import agent.credit.CreditTable;
import agent.credit.Forgetting;
import agent.credit.StageChain;
import agent.habit.HabitIdeas;
import agent.memory.CreditUpdate;
import agent.memory.ExecutionBuffer;
import agent.memory.Goal;
import agent.motivation.Drives;
import agent.sim.Observation;
import agent.task.TaskStages;
import br.unicamp.cst.core.entities.Memory;
import com.google.gson.JsonElement;
import com.google.gson.JsonObject;

import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.Iterator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;

/**
 * Credit Assignment (cap4 4.3.4): relates the steps in ExecutionBuffer to the drive changes they
 * caused, and accumulates per-drive credit in CreditMO.
 *
 * <p>Every cycle it records the change in each drive, lowered = positive, as a vector that is never
 * collapsed. Two kinds of change are not the habit's doing and are zeroed: Effort restarting because
 * a new goal was set, and Task jumping because the inferred stage -- its target -- changed. A third
 * is taken out: Curiosity's yield drifting by itself (CuriosityYield) would credit every habit for
 * the time it ran, so Curiosity's change is measured at this cycle's yield -- the previous level
 * rescaled to it -- and only boredom's change counts. Task's
 * change counts only as progress beyond the lowest Task level of the last {@code progressWindow}
 * cycles of the stage: returning to where the arm had been earns nothing and moving away is not
 * charged, so going back and forth pays nothing. The levels come from DriveMO, kept here; recomputing
 * them from perception would need a second copy of the formula. For each
 * newly executed step it sums those changes over the step's cycles, subtracts what a step in its
 * context changes whatever runs there (a running mean per context, {@code baselineRate}; the
 * advantage of policy-gradient methods), and distributes the rest through
 * an eligibility trace: the habit that ran gets weight 1, every habit that ran before gets
 * lambda^(cycles since it last ran), and traces under {@code traceFloor} are dropped. Each eligible
 * habit's credit goes to the (goal, state) it was selected under. No credit crosses an episode
 * boundary.
 *
 * <p>With the context value on (vault spec VAL-01, V1), each context also keeps a value: what usually
 * followed a step chosen there, until the episode ended. A step's target is its change plus
 * discount^cycles times the value of the context it ended in (zero after the episode's last step,
 * D11); the habit that ran receives the target, and the habits before it their trace weight times
 * the target minus the value of the context the step was chosen in (the TD error). The value itself
 * is learned from what really followed (D12, Monte Carlo): when the episode ends, each of its steps
 * adds to the value of its context the change of that step and of every later one, each discounted
 * by the cycles before it. A target built from a value would feed the value on itself: in "closing",
 * 15 of every 16 steps end in "closing" again, and a mean of such samples keeps its early zeros --
 * 0.05 of the right 0.2 after 50 grasps, 0.087 after 5000. Only the Task and the tension have a
 * value (D5); the other drives are credited as without it. With every value zero this is the rule
 * above, exactly, as it is in a run's first episode. It is how closing the gripper, whose grasp comes
 * ~16 ticks after its step ends, gets the grasp's worth: through the value of "closing".
 *
 * <p>With the chain credit on (vault spec COR-01), the end of an episode adds one more payment: the
 * chain of stage attempts that stayed standing is paid what happened, each concluded stage paying
 * the sets of the stages before it, in the Task's part of the credit, split by units
 * ({@link StageChain}). It is added after the episode's executions are closed, so it moves each
 * habit's mean but not the spread of its samples. Everything above stays as it is.
 *
 * <p>Inputs: ExecutionBuffer, DriveMO, SensoryMO (cycle and episode boundaries), and GoalMO with the
 * chain credit on (the stage the agent is in); changes in perception enter only through the drives.
 * Output: CreditMO.
 */
public final class CreditAssignmentCodelet extends AgentCodelet {

    /** Cycles of per-cycle drive changes kept; a step longer than this is credited partially. */
    private static final int DRIVE_CHANGE_WINDOW = 1024;
    /** The drives a context value is kept for (vault spec VAL-01, D5): the Task and the tension. */
    private static final boolean[] HAS_CONTEXT_VALUE = hasContextValue();

    private static boolean[] hasContextValue() {
        boolean[] hasValue = new boolean[Drives.N];
        hasValue[Drives.TASK] = true;
        hasValue[Drives.TENSION] = true;
        return hasValue;
    }

    private record Trace(long lastEndCycle, String context) {
    }

    /** One step of this episode, for its context's value when the episode ends (VAL-01, D12). */
    private record StepForValue(String context, double[] change, long cycles) {
    }

    private final Config cfg;
    private final CreditTable creditTable;
    private final Map<String, Trace> eligibilityTraces = new LinkedHashMap<>();
    private final Map<Long, double[]> driveChangeByCycle = new LinkedHashMap<>() {
        @Override
        protected boolean removeEldestEntry(Map.Entry<Long, double[]> eldest) {
            return size() > DRIVE_CHANGE_WINDOW;
        }
    };
    private Memory executionMO;
    private Memory driveMO;
    private Memory sensoryMO;
    private Memory creditMO;
    /** The agent's goal, read for its stage while the chain credit is on (COR-01); else null. */
    private Memory goalMO;
    /** This episode's stage attempts and the Task executions in each (COR-01). */
    private final StageChain stageChain = new StageChain();
    /** What the last episode's chain paid, per stage, for the agent's per-episode line (COR-01). */
    private List<StageChain.StagePaid> lastChainPaid = List.of();
    /** Per context (goal, state bin): the running mean change of each drive per step, any habit. */
    private final Map<String, double[]> contextBaselines = new HashMap<>();
    /** This episode's steps, oldest first, while the context value is on. */
    private final List<StepForValue> episodeSteps = new ArrayList<>();
    /** Task levels of the last progressWindow cycles of this stage, this episode. */
    private final ArrayDeque<Double> recentTaskLevels = new ArrayDeque<>();
    private double[] previousDriveLevels;
    private double previousYieldFactor;
    private int previousTaskStage;
    private long nextUnreadSeq;

    public CreditAssignmentCodelet(Config cfg) {
        super("CreditAssignment");
        this.cfg = cfg;
        this.creditTable = new CreditTable(Forgetting.byName(cfg.forgetting));
    }

    public CreditTable table() {
        return creditTable;
    }

    /**
     * What outlives an episode, for a checkpoint: the table, the per-context baselines and how far
     * ExecutionBuffer was read.
     */
    public JsonObject state() {
        JsonObject baselinesJson = new JsonObject();
        for (Map.Entry<String, double[]> entry : contextBaselines.entrySet()) {
            baselinesJson.add(entry.getKey(), Checkpoint.array(entry.getValue()));
        }
        JsonObject stateJson = new JsonObject();
        stateJson.add("table", creditTable.state());
        stateJson.add("baselines", baselinesJson);
        stateJson.addProperty("readSeq", nextUnreadSeq);
        return stateJson;
    }

    public void restore(JsonObject stateJson) {
        creditTable.restore(stateJson.getAsJsonObject("table"));
        contextBaselines.clear();
        for (Map.Entry<String, JsonElement> entry : stateJson.getAsJsonObject("baselines").entrySet()) {
            contextBaselines.put(entry.getKey(), Checkpoint.doubles(entry.getValue()));
        }
        nextUnreadSeq = stateJson.get("readSeq").getAsLong();
    }

    @Override
    public void accessMemoryObjects() {
        if (executionMO == null) {
            executionMO = in("ExecutionBuffer");
            driveMO = in("DriveMO");
            sensoryMO = in("SensoryMO");
            creditMO = out("CreditMO");
            if (cfg.chainCredit) {
                goalMO = in("GoalMO");
            }
        }
    }

    @Override
    public void proc() {
        Observation observation = Observation.of(sensoryMO);
        Drives drives = Drives.of(driveMO);
        double[] driveLevels = drives.levels();
        creditTable.setCurrentEpisode(observation.episode());
        if (observation.episodeStart() || previousDriveLevels == null) {
            eligibilityTraces.clear();
            creditTable.closeExecutions();
            driveChangeByCycle.clear();
            recentTaskLevels.clear();
            episodeSteps.clear();
            stageChain.clear();
        } else {
            double[] driveChange = new double[Drives.N];
            for (int drive = 0; drive < Drives.N; drive++) {
                driveChange[drive] = previousDriveLevels[drive] - driveLevels[drive];
            }
            if (drives.effortRestarted()) {
                driveChange[Drives.EFFORT] = 0.0;
            }
            // The tension of finishing is credited only when it falls (vault spec TEN-01, D5), and
            // it falls only at success: its rises, as the task gets further than ever this episode,
            // cost nothing. Off, its level is 0 and so is this.
            driveChange[Drives.TENSION] = Math.max(0.0, driveChange[Drives.TENSION]);
            double yieldFactor = drives.curiosityYield();
            if (yieldFactor != previousYieldFactor) {
                // gain * y * (boredom before - boredom now): the yield's own drift is no habit's doing.
                driveChange[Drives.CURIOSITY] = previousYieldFactor > 0.0
                        ? previousDriveLevels[Drives.CURIOSITY] * (yieldFactor / previousYieldFactor)
                            - driveLevels[Drives.CURIOSITY]
                        : 0.0;
            }
            if (drives.taskStage() != previousTaskStage) {
                // At taskStageWeight 0 the Task's target moves with the stage and its level jumps
                // with it, which no habit earned: zeroed. Above 0 the jump is mostly the stage gained
                // or undone (CRE-01) and is credited as it is, outside the progress window.
                if (cfg.taskStageWeight == 0.0) {
                    driveChange[Drives.TASK] = 0.0;
                }
                recentTaskLevels.clear();
            } else if (cfg.progressWindow > 0) {
                boolean taskRetreated = driveLevels[Drives.TASK] > previousDriveLevels[Drives.TASK];
                driveChange[Drives.TASK] = taskRetreated && cfg.progressChargesRetreat
                        ? previousDriveLevels[Drives.TASK] - driveLevels[Drives.TASK]
                        : Math.max(0.0, Collections.min(recentTaskLevels) - driveLevels[Drives.TASK]);
            }
            driveChangeByCycle.put(observation.cycle(), driveChange);
        }
        if (cfg.progressWindow > 0) {
            recentTaskLevels.addLast(driveLevels[Drives.TASK]);
            if (recentTaskLevels.size() > cfg.progressWindow) {
                recentTaskLevels.removeFirst();
            }
        }
        previousDriveLevels = driveLevels;
        previousYieldFactor = drives.curiosityYield();
        previousTaskStage = drives.taskStage();
        if (cfg.chainCredit) {
            // The Goal Generator's stage, which goes on under the Safety's and the Curiosity's goals
            // and goes back when a precondition fails: what an attempt is (COR-01, D4).
            Goal goal = Goal.of(goalMO);
            if (goal != null) {
                stageChain.stageAt(observation.cycle(), goal.stage());
            }
        }

        ExecutionBuffer executionBuffer = (ExecutionBuffer) executionMO.getI();
        for (ExecutionBuffer.Entry entry : executionBuffer.since(nextUnreadSeq)) {
            if (entry instanceof ExecutionBuffer.Step step && cfg.creditUpdates) {
                credit(step);
            }
        }
        nextUnreadSeq = executionBuffer.nextSeq();
        if (observation.terminal()) {
            eligibilityTraces.clear();
            creditTable.closeExecutions();
            valuesFromWhatFollowed();
            if (cfg.chainCredit) {
                payTheStandingChain();
            }
        }
        creditMO.setI(new CreditUpdate(creditTable, creditTable.drainDirty(), observation.cycle()));
    }

    /**
     * The episode ended: each step's context takes, as one sample, what followed it until the end --
     * its own change and every later step's, each discounted by the cycles of the steps before it
     * (VAL-01, D12). Nothing follows the last step (D11).
     */
    private void valuesFromWhatFollowed() {
        double[] followed = new double[Drives.N];
        for (int i = episodeSteps.size() - 1; i >= 0; i--) {
            StepForValue stepForValue = episodeSteps.get(i);
            double discount = Math.pow(cfg.contextValueDiscount, stepForValue.cycles());
            double[] sample = new double[Drives.N];
            for (int drive = 0; drive < Drives.N; drive++) {
                sample[drive] = stepForValue.change()[drive] + discount * followed[drive];
            }
            creditTable.addContextValueSample(stepForValue.context(), sample);
            followed = sample;
        }
        episodeSteps.clear();
    }

    /**
     * The episode ended: the chain of stage attempts that stayed standing is paid (vault spec COR-01).
     * After closeExecutions, so the payment reaches each habit's mean and not the sample of an
     * execution that happened to be the last one open; through no trace, so it brings no units.
     */
    private void payTheStandingChain() {
        for (StageChain.Payment payment : stageChain.payments(cfg.chainCreditStageStep,
                cfg.chainCreditPassFraction, cfg.chainCreditBriefVisitTicks)) {
            double[] taskCredit = new double[Drives.N];
            taskCredit[Drives.TASK] = payment.taskCredit();
            creditTable.add(payment.habit(), payment.context(), taskCredit, 1.0, false, 0.0);
        }
        lastChainPaid = stageChain.paidByStage(cfg.chainCreditStageStep, cfg.chainCreditPassFraction,
                cfg.chainCreditBriefVisitTicks);
    }

    /**
     * What the last episode's chain paid, as the agent's per-episode line shows it: per stage, the
     * set's value, its units and its steps; empty while the chain credit is off (COR-01).
     */
    public String lastChainPaidSummary() {
        if (!cfg.chainCredit) {
            return "";
        }
        StringBuilder summary = new StringBuilder("chain");
        if (lastChainPaid.isEmpty()) {
            summary.append(" none");
        }
        for (StageChain.StagePaid paid : lastChainPaid) {
            summary.append(String.format(Locale.ROOT, " %s %.3f over %.0f units in %d steps;",
                    TaskStages.name(paid.stage()), paid.value(), paid.units(), paid.steps()));
        }
        return summary.toString();
    }

    /**
     * The units a step brings to its own habit's mean: a macro's step its units (vault spec MAC-01,
     * emenda 1, E2), a primitive's execution one.
     */
    private static double ownStepUnits(ExecutionBuffer.Step step) {
        return HabitIdeas.isMacroId(step.habit()) ? step.units() : step.stepIndex() == 0 ? 1.0 : 0.0;
    }

    private void credit(ExecutionBuffer.Step step) {
        double[] stepChange = new double[Drives.N];
        int cyclesCounted = 0;
        for (long cycle = step.startCycle() + 1; cycle <= step.endCycle(); cycle++) {
            double[] cycleChange = driveChangeByCycle.get(cycle);
            if (cycleChange != null) {
                cyclesCounted++;
                for (int drive = 0; drive < Drives.N; drive++) {
                    stepChange[drive] += cycleChange[drive];
                }
            }
        }
        if (cfg.baselineRate > 0 && cyclesCounted > 0) {
            // What a step in this context changes whatever runs, before this step joins the average.
            // Per step, not per cycle: a drive's change does not grow with the step's length.
            double[] contextBaseline = contextBaselines.computeIfAbsent(step.context(),
                    k -> new double[Drives.N]);
            for (int drive = 0; drive < Drives.N; drive++) {
                double rawChange = stepChange[drive];
                stepChange[drive] = rawChange - contextBaseline[drive];
                contextBaseline[drive] += cfg.baselineRate * (rawChange - contextBaseline[drive]);
            }
        }
        // What the habit that ran receives, and what the habits before it are weighed against:
        // without the context value both are the step's change.
        double[] ownTarget = stepChange;
        double[] tracedChange = stepChange;
        if (cfg.contextValueOn()) {
            ownTarget = new double[Drives.N];
            tracedChange = new double[Drives.N];
            double[] changeForValue = new double[Drives.N];   // valued drives only (D5)
            double[] valueWhereChosen = creditTable.contextValue(step.context());
            double[] valueWhereEnded = step.endContext() == null ? new double[Drives.N]
                    : creditTable.contextValue(step.endContext());
            double discount = Math.pow(cfg.contextValueDiscount, step.endCycle() - step.startCycle());
            for (int drive = 0; drive < Drives.N; drive++) {
                if (HAS_CONTEXT_VALUE[drive]) {
                    ownTarget[drive] = stepChange[drive] + discount * valueWhereEnded[drive];
                    tracedChange[drive] = ownTarget[drive] - valueWhereChosen[drive];   // TD error
                    changeForValue[drive] = stepChange[drive];
                } else {
                    ownTarget[drive] = stepChange[drive];
                    tracedChange[drive] = stepChange[drive];
                }
            }
            episodeSteps.add(new StepForValue(step.context(), changeForValue,
                    step.endCycle() - step.startCycle()));
        }
        if (cfg.chainCredit && StageChain.isTaskStage(step.goal())) {
            // Only what the Task chose joins a set (COR-01, D12): the Safety's "recover" and the
            // Curiosity's "explore" stay out.
            stageChain.taskStepRan(TaskStages.index(step.goal()), step.startCycle(), step.habit(),
                    step.context(), ownStepUnits(step));
        }
        eligibilityTraces.remove(step.habit());
        eligibilityTraces.put(step.habit(), new Trace(step.endCycle(), step.context()));
        Iterator<Map.Entry<String, Trace>> traceIterator = eligibilityTraces.entrySet().iterator();
        while (traceIterator.hasNext()) {
            Map.Entry<String, Trace> traceEntry = traceIterator.next();
            String tracedHabit = traceEntry.getKey();
            Trace trace = traceEntry.getValue();
            double traceWeight = Math.pow(cfg.lambda, step.endCycle() - trace.lastEndCycle());
            if (traceWeight < cfg.traceFloor) {
                traceIterator.remove();
                continue;
            }
            boolean ownStep = tracedHabit.equals(step.habit());
            boolean countsAsExecution = ownStep && step.stepIndex() == 0;
            // A macro's own steps bring their units, what its mean divides by (vault spec MAC-01,
            // emenda 1, E2); a primitive's execution is one unit, as before.
            double units = ownStep ? ownStepUnits(step) : 0.0;
            creditTable.add(tracedHabit, trace.context(), ownStep ? ownTarget : tracedChange,
                    traceWeight, countsAsExecution, units);
        }
    }
}
