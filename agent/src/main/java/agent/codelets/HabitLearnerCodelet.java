package agent.codelets;

import agent.Config;
import agent.credit.CreditSnapshot;
import agent.credit.CreditTable;
import agent.credit.Forgetting;
import agent.habit.ChallengerSlot;
import agent.habit.Command;
import agent.habit.HabitIdeas;
import agent.habit.MacroRule;
import agent.memory.CreditUpdate;
import agent.memory.ExecutionBuffer;
import agent.memory.Goal;
import agent.motivation.Drives;
import agent.task.TaskStages;
import br.unicamp.cst.core.entities.Memory;
import br.unicamp.cst.core.entities.MemoryContainer;
import br.unicamp.cst.core.entities.MemoryObject;
import br.unicamp.cst.core.entities.Mind;
import br.unicamp.cst.representation.idea.Idea;
import com.google.gson.JsonArray;
import com.google.gson.JsonElement;
import com.google.gson.JsonObject;

import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

/**
 * HabitLearner (cap4 4.4): the only writer of the HabitPool.
 *
 * <p>What it does: seeds the pool with the primary repertoire, one single-record habit per
 * primitive command, and every cycle copies the credit of the habits whose credit changed from
 * CreditMO into their pool members, where the Behavior Generator reads it. That copy runs in every
 * condition except C6, including C4, whose pool is frozen but whose selection is still motivated.
 *
 * <p>Macros at goal completion (vault spec MAC-01), when {@code Config.macroRule} is not "none":
 * <ol>
 *   <li>It reads the ExecutionBuffer's new entries, as Credit Assignment does, and keeps the steps
 *       since the last Task goal mark of the episode, or its start (D2). Curiosity's and Safety's
 *       steps in between stay in.</li>
 *   <li>At a Task goal mark (D3), the stretch's initiation is the goal met plus the state bin of its
 *       first step: the context the macro may be chosen in (D1).</li>
 *   <li>A stretch that is one whole execution of that context's active macro, first step to last
 *       (the last may be cut by the goal), is that macro having run: an event "ran", nothing built
 *       (emenda 1, E3). Who ran each step is on the step, so no command is compared.</li>
 *   <li>If that context has an active macro, and the stretch is not shorter in units
 *       (Step#units: ticks turning + one per gripper command; emenda 1, E4) than the one the macro
 *       came from, it is a repetition. A shorter one retires the active macro -- it stays in the
 *       pool with its credit, never chosen again -- and builds another (D4).</li>
 *   <li>The rule builds the macro's commands from the steps, a step whose commands were done as
 *       commanded (D8), any other -- cut short, timed out or stalled (E6) -- as far as it ran.
 *       Nothing is built from an empty result, one equal to a primitive, or one equal to a macro of
 *       the same initiation (E5): a macro is chosen only there, so one elsewhere does not stand in
 *       for it.</li>
 *   <li>A new context finds the pool at {@code maxActiveMacros} active macros: refused (D10).
 *       Otherwise the macro {@code macro_<goal>_<n>} joins the pool with empty credit (D5).</li>
 * </ol>
 * Each of these is a macro event, which the run log carries ({@link #macroEvents}).
 *
 * <p>With the challenger's slot on (vault spec MAC-02, {@code Config.macroChallenger}), step 4 has no
 * length test: a macro new to a starting point that already has a current macro becomes its
 * challenger, or waits as its next one, unless it equals the current one, the challenger, the
 * waiting one or a remembered loser (D5, D6). The challenger is chosen like any macro there; after
 * its tenth use the one that completed the stage more often stays, a tie going to the credit without
 * Curiosity (D9); the loser is retired and remembered, fading with the visits to the starting point
 * (D7, D8, D10). Only current macros count toward the cap (D11). See {@link ChallengerSlot}.
 * With the duel's next stage on as well (MAC-02 amendment 1, {@code Config.duelNextStage}), a use that
 * completed its stage waits until the end of its episode for the next stage, and a tie on the stage
 * goes to the next stage before the credit (E1, E2).
 *
 * <p>What it does not do yet (WP3): mutation, parallel fusion, culling.
 *
 * <p>Inputs: CreditMO, ExecutionBuffer. Output: HabitPoolMC.
 */
public final class HabitLearnerCodelet extends AgentCodelet {

    public static final String CREATED = "created";
    public static final String REPLACED = "replaced";
    public static final String REPEATED = "repeated";
    public static final String EXISTS = "exists";
    public static final String EMPTY = "empty";
    public static final String REFUSED = "refused";
    public static final String RAN = "ran";
    /** MAC-02: a new macro took the challenger's slot (from the waiting place or straight in). */
    public static final String CHALLENGER = "challenger";
    /** MAC-02: a new macro waits for the slot (D5); "detail" says whether it replaced another. */
    public static final String QUEUED = "queued";
    /** MAC-02: a duel was decided (D9); "macro" the winner, "retired" the loser, "detail" the scores. */
    public static final String DUEL = "duel";
    /** MAC-02: a loser left the list, faded (D10) or pushed out by the cap (D8). */
    public static final String FORGOTTEN = "forgotten";

    /**
     * What happened at one Task goal mark. {@code macro} is the macro created, or the habit already
     * there for a repetition, a run of it or an equal result (null when none); {@code retired} the
     * macro a shorter stretch replaced.
     */
    public record MacroEvent(String kind, String goal, String initiation, int stretchSteps,
                             double stretchUnits, String macro, String retired, JsonObject detail) {

        public MacroEvent(String kind, String goal, String initiation, int stretchSteps,
                          double stretchUnits, String macro, String retired) {
            this(kind, goal, initiation, stretchSteps, stretchUnits, macro, retired, null);
        }

        public JsonObject toJson() {
            JsonObject event = new JsonObject();
            event.addProperty("kind", kind);
            event.addProperty("goal", goal);
            event.addProperty("initiation", initiation);
            event.addProperty("stretchSteps", stretchSteps);
            event.addProperty("stretchUnits", stretchUnits);
            event.addProperty("macro", macro);
            event.addProperty("retired", retired);
            if (detail != null) {
                event.add("detail", detail);
            }
            return event;
        }
    }

    private final Config cfg;
    private final Mind mind;
    private final MacroRule macroRule;
    private final Map<String, Idea> habitsById = new LinkedHashMap<>();
    private int primitiveCount;
    private Memory creditMO;
    private Memory executionMO;
    private MemoryContainer habitPool;

    private long nextUnreadSeq;
    private int stretchEpisode = -1;
    private final List<ExecutionBuffer.Step> stretch = new ArrayList<>();
    private final Map<String, Idea> activeMacroByInitiation = new HashMap<>();
    private final Map<String, Integer> macrosBuiltByGoal = new HashMap<>();
    private final List<MacroEvent> macroEvents = new ArrayList<>();
    /** MAC-02: the slot of every starting point with a current macro; empty with the switch off. */
    private final Map<String, ChallengerSlot> slotsByInitiation = new LinkedHashMap<>();
    /** MAC-02: how a loser's memory fades with visits (D7): the credit's, or ENV-01's if off. */
    private final Forgetting loserForgetting;
    /** MAC-02: the execution of a current macro or challenger being followed, or null. */
    private MacroUse openUse;
    /**
     * MAC-02 amendment 1 (duelo E+1): uses that completed their stage and wait for the next one,
     * until a Task mark of it in the same episode (met) or an entry of another episode (not met).
     */
    private final List<MacroUse> awaitingNextStage = new ArrayList<>();
    private Memory driveMO;

    /** One execution of a slot's macro, from its first step until another plan's step. */
    private static final class MacroUse {
        final String initiation;
        final String macroId;
        final long instance;
        final int episode;
        boolean completed;
        /** Whether the last entry read was a step of this execution: a goal mark then is its doing. */
        boolean lastEntryWasMine = true;

        MacroUse(String initiation, String macroId, long instance, int episode) {
            this.initiation = initiation;
            this.macroId = macroId;
            this.instance = instance;
            this.episode = episode;
        }
    }

    public HabitLearnerCodelet(Config cfg, Mind mind) {
        super("HabitLearner");
        this.cfg = cfg;
        this.mind = mind;
        boolean buildsMacros = !cfg.macroRule.equals("none") && cfg.generation && cfg.fusion;
        this.macroRule = buildsMacros ? MacroRule.byName(cfg.macroRule) : null;
        Forgetting creditForgetting = Forgetting.byName(cfg.forgetting);
        this.loserForgetting = creditForgetting.isOff() ? new Forgetting(0.999, 0.001, 10)
                : creditForgetting;
    }

    private boolean challengerOn() {
        return macroRule != null && cfg.macroChallenger;
    }

    @Override
    public void accessMemoryObjects() {
        if (creditMO == null) {
            creditMO = in("CreditMO");
            executionMO = in("ExecutionBuffer");
            habitPool = (MemoryContainer) out("HabitPoolMC");
            driveMO = getInput("DriveMO");              // only the duel's tie reads it (MAC-02)
        }
    }

    /** Put the primary repertoire into the pool, before the first cycle. */
    public void seed(List<Idea> primitives) {
        accessMemoryObjects();
        for (Idea primitive : primitives) {
            add(primitive);
        }
        primitiveCount = habitsById.size();
    }

    private void add(Idea habit) {
        String habitId = HabitIdeas.id(habit);
        if (habitsById.containsKey(habitId)) {
            throw new IllegalArgumentException("duplicate habit id " + habitId);
        }
        MemoryObject poolMember = mind.createMemoryObject(habitId, habit);
        habitPool.add(poolMember);
        habitsById.put(habitId, habit);
    }

    public Map<String, Idea> habits() {
        return Collections.unmodifiableMap(habitsById);
    }

    /** The macro events of the last cycle, for the run log; empty on most cycles. */
    public List<MacroEvent> macroEvents() {
        return Collections.unmodifiableList(macroEvents);
    }

    /** Copy every habit's credit from the table: after a checkpoint is restored into it. */
    public void refreshCredit(CreditTable creditTable) {
        for (Map.Entry<String, Idea> habitEntry : habitsById.entrySet()) {
            HabitIdeas.setCredit(habitEntry.getValue(), creditTable.snapshot(habitEntry.getKey()));
        }
    }

    @Override
    public void proc() {
        macroEvents.clear();
        Object creditContent = creditMO.getI();
        if (creditContent instanceof CreditUpdate creditUpdate) {
            for (String habitId : creditUpdate.changed()) {
                Idea habit = habitsById.get(habitId);
                if (habit != null) {
                    HabitIdeas.setCredit(habit, creditUpdate.table().snapshot(habitId));
                }
            }
        }
        if (macroRule == null) {
            return;
        }
        ExecutionBuffer executionBuffer = (ExecutionBuffer) executionMO.getI();
        for (ExecutionBuffer.Entry entry : executionBuffer.since(nextUnreadSeq)) {
            if (challengerOn()) {
                followSlots(entry);
            }
            if (entry instanceof ExecutionBuffer.Step step) {
                startStretchIfNewEpisode(step.episode());
                stretch.add(step);
            } else if (entry instanceof ExecutionBuffer.GoalMark goalMark) {
                startStretchIfNewEpisode(goalMark.episode());
                if (Goal.TASK.equals(goalMark.source())) {
                    if (!stretch.isEmpty()) {
                        consolidate(goalMark.goal());
                    }
                    stretch.clear();
                }
            }
        }
        nextUnreadSeq = executionBuffer.nextSeq();
    }

    private void startStretchIfNewEpisode(int episode) {
        if (episode != stretchEpisode) {
            stretch.clear();
            stretchEpisode = episode;
        }
    }

    /** Steps 2-5 of the class comment, for the stretch that ended with {@code goal} met. */
    private void consolidate(String goal) {
        String firstContext = stretch.get(0).context();
        String initiation = CreditTable.context(goal,
                firstContext.substring(firstContext.indexOf('|') + 1));
        int stretchSteps = stretch.size();
        double stretchUnits = 0.0;
        for (ExecutionBuffer.Step step : stretch) {
            stretchUnits += step.units();
        }
        Idea activeMacro = activeMacroByInitiation.get(initiation);
        if (activeMacro != null && isOneWholeExecutionOf(activeMacro)) {
            macroEvents.add(new MacroEvent(RAN, goal, initiation, stretchSteps, stretchUnits,
                    HabitIdeas.id(activeMacro), null));
            return;
        }
        ChallengerSlot slot = challengerOn() ? slotsByInitiation.get(initiation) : null;
        if (slot != null && slot.challengerMacroId != null) {
            Idea challenger = habitsById.get(slot.challengerMacroId);
            if (isOneWholeExecutionOf(challenger)) {
                macroEvents.add(new MacroEvent(RAN, goal, initiation, stretchSteps, stretchUnits,
                        slot.challengerMacroId, null));
                return;
            }
        }
        if (!challengerOn() && activeMacro != null
                && stretchUnits >= HabitIdeas.stretchUnits(activeMacro)) {
            macroEvents.add(new MacroEvent(REPEATED, goal, initiation, stretchSteps, stretchUnits,
                    HabitIdeas.id(activeMacro), null));
            return;
        }
        List<MacroRule.ExecutedStep> executedSteps = new ArrayList<>();
        Set<String> parents = new LinkedHashSet<>();
        for (ExecutionBuffer.Step step : stretch) {
            executedSteps.add(new MacroRule.ExecutedStep(
                    step.ranToItsEnd() ? step.commands() : step.executedCommands(),
                    step.holdingBefore(), step.holdingAfter()));
            parents.add(step.habit());
        }
        List<Command> macroCommands = macroRule.build(executedSteps);
        if (macroCommands.isEmpty()) {
            macroEvents.add(new MacroEvent(EMPTY, goal, initiation, stretchSteps, stretchUnits, null,
                    null));
            return;
        }
        if (slot != null) {
            admitToSlot(slot, goal, initiation, stretchSteps, stretchUnits, macroCommands,
                    new ArrayList<>(parents), stretch.get(0).episode());
            return;
        }
        Idea sameHabit = habitWithCommands(macroCommands, initiation);
        if (sameHabit != null) {
            macroEvents.add(new MacroEvent(EXISTS, goal, initiation, stretchSteps, stretchUnits,
                    HabitIdeas.id(sameHabit), null));
            return;
        }
        if (activeMacro == null && activeMacroByInitiation.size() >= cfg.maxActiveMacros) {
            macroEvents.add(new MacroEvent(REFUSED, goal, initiation, stretchSteps, stretchUnits, null,
                    null));
            return;
        }
        int number = macrosBuiltByGoal.merge(goal, 1, Integer::sum);
        Idea macro = HabitIdeas.createMacro(HabitIdeas.MACRO_ID_PREFIX + goal + "_" + number,
                new ArrayList<>(parents), macroCommands, initiation, stretchSteps, stretchUnits);
        if (activeMacro != null) {
            HabitIdeas.retire(activeMacro);
        }
        add(macro);
        activeMacroByInitiation.put(initiation, macro);
        if (challengerOn()) {
            slotsByInitiation.put(initiation, new ChallengerSlot(HabitIdeas.id(macro)));
        }
        macroEvents.add(new MacroEvent(activeMacro == null ? CREATED : REPLACED, goal, initiation,
                stretchSteps, stretchUnits, HabitIdeas.id(macro),
                activeMacro == null ? null : HabitIdeas.id(activeMacro)));
    }


    // --- the challenger's slot (vault spec MAC-02) ------------------------------------------------

    /**
     * D5, D6: a macro new to a starting point with a current macro. Equal to the current one, the
     * challenger or a remembered loser, or to a primitive: nothing new. Equal to the waiting one: it
     * waits from now on. Otherwise it takes the slot if open, or the waiting place, the newest
     * replacing the one there.
     */
    private void admitToSlot(ChallengerSlot slot, String goal, String initiation, int stretchSteps,
                             double stretchUnits, List<Command> macroCommands, List<String> parents,
                             int episode) {
        Idea samePrimitive = primitiveWithCommands(macroCommands);
        String sameMacroId = samePrimitive != null ? HabitIdeas.id(samePrimitive)
                : sameCommands(slot.currentMacroId, macroCommands) ? slot.currentMacroId
                : sameCommands(slot.challengerMacroId, macroCommands) ? slot.challengerMacroId
                : null;
        if (sameMacroId != null) {
            macroEvents.add(new MacroEvent(EXISTS, goal, initiation, stretchSteps, stretchUnits,
                    sameMacroId, null));
            return;
        }
        ChallengerSlot.Loser sameLoser = slot.loserWithCommands(macroCommands);
        if (sameLoser != null) {
            JsonObject detail = new JsonObject();
            detail.addProperty("loser", true);
            macroEvents.add(new MacroEvent(EXISTS, goal, initiation, stretchSteps, stretchUnits,
                    sameLoser.macroId, null, detail));
            return;
        }
        ChallengerSlot.WaitingMacro arrival = new ChallengerSlot.WaitingMacro(macroCommands, parents,
                stretchSteps, stretchUnits, episode);
        if (slot.waiting != null && slot.waiting.commands().equals(macroCommands)) {
            JsonObject detail = new JsonObject();
            detail.addProperty("refreshed", true);
            detail.addProperty("waitingSince", slot.waiting.episode());
            slot.waiting = arrival;
            macroEvents.add(new MacroEvent(QUEUED, goal, initiation, stretchSteps, stretchUnits, null,
                    null, detail));
            return;
        }
        if (slot.slotOpen()) {
            Idea challenger = createChallenger(slot, goal, initiation, arrival);
            macroEvents.add(new MacroEvent(CHALLENGER, goal, initiation, stretchSteps, stretchUnits,
                    HabitIdeas.id(challenger), null));
            return;
        }
        JsonObject detail = new JsonObject();
        detail.addProperty("refreshed", false);
        if (slot.waiting != null) {
            detail.addProperty("replacedWaitingFrom", slot.waiting.episode());
        }
        detail.addProperty("slot", slot.challengerMacroId != null ? "duel" : "cooldown");
        slot.waiting = arrival;
        macroEvents.add(new MacroEvent(QUEUED, goal, initiation, stretchSteps, stretchUnits, null,
                null, detail));
    }

    private boolean sameCommands(String macroId, List<Command> commands) {
        return macroId != null && HabitIdeas.commands(habitsById.get(macroId)).equals(commands);
    }

    private Idea primitiveWithCommands(List<Command> commands) {
        for (Idea habit : habitsById.values()) {
            if (!HabitIdeas.isMacro(habit) && HabitIdeas.commands(habit).equals(commands)) {
                return habit;
            }
        }
        return null;
    }

    private Idea createChallenger(ChallengerSlot slot, String goal, String initiation,
                                  ChallengerSlot.WaitingMacro macroToBuild) {
        int number = macrosBuiltByGoal.merge(goal, 1, Integer::sum);
        Idea challenger = HabitIdeas.createMacro(HabitIdeas.MACRO_ID_PREFIX + goal + "_" + number,
                macroToBuild.parents(), macroToBuild.commands(), initiation,
                macroToBuild.stretchSteps(), macroToBuild.stretchUnits());
        add(challenger);
        slot.challengerMacroId = HabitIdeas.id(challenger);
        slot.challengerOutcomes.clear();
        slot.currentOutcomesDuringDuel.clear();
        return challenger;
    }

    /**
     * Follow the uses of every slot's current macro and challenger, and the visits to each starting
     * point. A use is one execution, from its first step until a step of another plan; it completed
     * the stage when a Task goal mark of the macro's goal comes right after one of its steps, as
     * macro_report counts "goal met". A visit is an episode with a decision (a plan's first step) in
     * the starting point (D7).
     */
    private void followSlots(ExecutionBuffer.Entry entry) {
        if (!awaitingNextStage.isEmpty()) {
            followNextStage(entry);
        }
        if (entry instanceof ExecutionBuffer.Step step) {
            if (openUse != null && (step.instance() != openUse.instance
                    || step.episode() != openUse.episode)) {
                closeUse(step.episode());
            }
            if (openUse != null) {
                openUse.lastEntryWasMine = true;
            }
            if (step.stepIndex() == 0) {
                visit(step.context(), step.episode());
            }
            if (openUse == null) {
                ChallengerSlot slot = slotsByInitiation.get(step.context());
                if (slot != null && (step.habit().equals(slot.currentMacroId)
                        || step.habit().equals(slot.challengerMacroId))) {
                    openUse = new MacroUse(step.context(), step.habit(), step.instance(),
                            step.episode());
                }
            }
        } else if (entry instanceof ExecutionBuffer.GoalMark goalMark && openUse != null) {
            if (Goal.TASK.equals(goalMark.source()) && openUse.lastEntryWasMine
                    && goalMark.episode() == openUse.episode
                    && goalMark.goal().equals(goalOf(openUse.initiation))) {
                openUse.completed = true;
                closeUse(goalMark.episode());
            } else {
                openUse.lastEntryWasMine = false;
            }
        }
    }

    private static String goalOf(String initiation) {
        return initiation.substring(0, initiation.indexOf('|'));
    }

    private void closeUse(int episode) {
        MacroUse use = openUse;
        openUse = null;
        if (!cfg.duelNextStage) {
            record(use, use.completed, null, episode);
        } else if (use.completed && nextStageOf(goalOf(use.initiation)) != null) {
            awaitingNextStage.add(use);                 // E2: decided by the end of its episode
        } else {
            record(use, use.completed, false, episode);
        }
    }

    /**
     * Amendment 1, E2: a Task mark of the next stage in the episode of a waiting use means it was met,
     * by whatever plan; any entry of another episode means that episode ended without it.
     */
    private void followNextStage(ExecutionBuffer.Entry entry) {
        int episode = entry instanceof ExecutionBuffer.Step step ? step.episode()
                : ((ExecutionBuffer.GoalMark) entry).episode();
        String metGoal = entry instanceof ExecutionBuffer.GoalMark goalMark
                && Goal.TASK.equals(goalMark.source()) ? goalMark.goal() : null;
        List<MacroUse> resolved = new ArrayList<>();
        List<Boolean> met = new ArrayList<>();
        for (MacroUse use : awaitingNextStage) {
            if (use.episode != episode) {
                resolved.add(use);
                met.add(false);
            } else if (metGoal != null && metGoal.equals(nextStageOf(goalOf(use.initiation)))) {
                resolved.add(use);
                met.add(true);
            }
        }
        awaitingNextStage.removeAll(resolved);
        for (int i = 0; i < resolved.size(); i++) {
            record(resolved.get(i), true, met.get(i), episode);
        }
    }

    /** The stage after {@code goal} in the task (E4: after transport, release, the task's end). */
    private static String nextStageOf(String goal) {
        int index = TaskStages.index(goal);
        return index + 1 < TaskStages.STAGES.length ? TaskStages.STAGES[index + 1] : null;
    }

    /** One use counted for its slot; the challenger's tenth decides the duel (D9). */
    private void record(MacroUse use, boolean completed, Boolean nextStage, int episode) {
        ChallengerSlot slot = slotsByInitiation.get(use.initiation);
        if (slot == null) {
            return;
        }
        if (use.macroId.equals(slot.currentMacroId)) {
            slot.recordCurrentUse(completed, nextStage);
        } else if (use.macroId.equals(slot.challengerMacroId)) {
            slot.recordChallengerUse(completed, nextStage);
            if (slot.challengerOutcomes.size() >= ChallengerSlot.USES_PER_DUEL) {
                duel(slot, use.initiation, episode);
            }
        }
    }

    /**
     * One visit to a starting point (D7, D10): its losers age by one visit and a faded one is
     * forgotten; the cooldown counts down; an open slot takes the waiting macro.
     */
    private void visit(String initiation, int episode) {
        ChallengerSlot slot = slotsByInitiation.get(initiation);
        if (slot == null || slot.lastVisitedEpisode == episode) {
            return;
        }
        slot.lastVisitedEpisode = episode;
        for (java.util.Iterator<ChallengerSlot.Loser> losers = slot.losers.iterator();
             losers.hasNext(); ) {
            ChallengerSlot.Loser loser = losers.next();
            loser.visitsSinceLoss++;
            if (loserForgetting.weightAfter(loser.visitsSinceLoss)
                    < ChallengerSlot.LOSER_FORGOTTEN_BELOW) {
                losers.remove();
                JsonObject detail = new JsonObject();
                detail.addProperty("reason", "faded");
                detail.addProperty("visitsSinceLoss", loser.visitsSinceLoss);
                macroEvents.add(new MacroEvent(FORGOTTEN, goalOf(initiation), initiation, 0, 0.0,
                        loser.macroId, null, detail));
            }
        }
        if (slot.cooldownVisitsLeft > 0) {
            slot.cooldownVisitsLeft--;
        }
        if (slot.slotOpen() && slot.waiting != null) {
            ChallengerSlot.WaitingMacro waiting = slot.waiting;
            slot.waiting = null;
            Idea challenger = createChallenger(slot, goalOf(initiation), initiation, waiting);
            JsonObject detail = new JsonObject();
            detail.addProperty("fromWaiting", true);
            detail.addProperty("waitingSince", waiting.episode());
            macroEvents.add(new MacroEvent(CHALLENGER, goalOf(initiation), initiation,
                    waiting.stretchSteps(), waiting.stretchUnits(), HabitIdeas.id(challenger), null,
                    detail));
        }
    }

    /**
     * D9: the challenger's tenth use decides. The share of uses that completed the stage first; a tie
     * (within one in ten) goes to the credit without Curiosity, read as the Behavior Generator reads
     * it here -- each drive's level times the credit for that drive, summed over Task, Safety, Effort
     * and Tension. The loser is retired and remembered; the cooldown starts (D10).
     */
    private void duel(ChallengerSlot slot, String initiation, int episode) {
        Idea challenger = habitsById.get(slot.challengerMacroId);
        Idea current = habitsById.get(slot.currentMacroId);
        List<Boolean> challengerUses = new ArrayList<>(slot.challengerOutcomes);
        List<Boolean> currentUses = slot.currentSample();
        List<Boolean> challengerNext = cfg.duelNextStage ? new ArrayList<>(slot.challengerNextStage) : null;
        List<Boolean> currentNext = cfg.duelNextStage ? slot.currentNextStageSample() : null;
        double[] driveLevels = driveLevels();
        double[] challengerCredit = creditHere(challenger, initiation, episode);
        double[] currentCredit = creditHere(current, initiation, episode);
        double challengerScore = scoreWithoutCuriosity(challengerCredit, driveLevels);
        double currentScore = scoreWithoutCuriosity(currentCredit, driveLevels);
        ChallengerSlot.DuelOutcome outcome = ChallengerSlot.decide(challengerUses, currentUses,
                challengerNext, currentNext, challengerScore, currentScore);
        Idea winner = outcome.challengerWins() ? challenger : current;
        Idea loser = outcome.challengerWins() ? current : challenger;
        HabitIdeas.retire(loser);
        if (outcome.challengerWins()) {
            activeMacroByInitiation.put(initiation, challenger);
        }
        ChallengerSlot.Loser pushedOut = slot.settle(outcome, HabitIdeas.commands(loser));

        JsonObject detail = new JsonObject();
        detail.addProperty("challenger", HabitIdeas.id(challenger));
        detail.addProperty("current", HabitIdeas.id(current));
        detail.addProperty("decidedBy", outcome.decidedBy());
        detail.addProperty("challengerCompleted", outcome.challengerCompletions());
        detail.addProperty("challengerUses", outcome.challengerUses());
        detail.addProperty("currentCompleted", outcome.currentCompletions());
        detail.addProperty("currentUses", outcome.currentUses());
        if (cfg.duelNextStage) {
            detail.addProperty("challengerNextStage", outcome.challengerNextStage());
            detail.addProperty("currentNextStage", outcome.currentNextStage());
            detail.addProperty("currentNextStageUses", currentNext.size());
        }
        detail.add("challengerCredit", byDrive(challengerCredit));
        detail.add("currentCredit", byDrive(currentCredit));
        detail.add("driveLevels", byDrive(driveLevels));
        detail.addProperty("challengerScore", challengerScore);
        detail.addProperty("currentScore", currentScore);
        macroEvents.add(new MacroEvent(DUEL, goalOf(initiation), initiation, 0, 0.0,
                HabitIdeas.id(winner), HabitIdeas.id(loser), detail));
        if (pushedOut != null) {
            JsonObject capDetail = new JsonObject();
            capDetail.addProperty("reason", "cap");
            capDetail.addProperty("visitsSinceLoss", pushedOut.visitsSinceLoss);
            macroEvents.add(new MacroEvent(FORGOTTEN, goalOf(initiation), initiation, 0, 0.0,
                    pushedOut.macroId, null, capDetail));
        }
    }

    private double[] driveLevels() {
        Drives drives = driveMO == null ? null : Drives.of(driveMO);
        if (drives != null) {
            return drives.levels();
        }
        double[] equalLevels = new double[Drives.N];
        java.util.Arrays.fill(equalLevels, 1.0);
        return equalLevels;
    }

    private double[] creditHere(Idea macro, String initiation, int episode) {
        CreditSnapshot credit = HabitIdeas.credit(macro);
        return credit.valueAt(initiation, cfg.creditRead, cfg.contextPriorWeight,
                cfg.borrowedWeightCapped, episode);
    }

    public static double scoreWithoutCuriosity(double[] creditByDrive, double[] driveLevels) {
        double score = 0.0;
        for (int drive = 0; drive < Drives.N; drive++) {
            if (drive != Drives.CURIOSITY) {
                score += driveLevels[drive] * creditByDrive[drive];
            }
        }
        return score;
    }

    private static JsonObject byDrive(double[] values) {
        JsonObject json = new JsonObject();
        for (int drive = 0; drive < Drives.N && drive < values.length; drive++) {
            json.addProperty(Drives.NAMES[drive], values[drive]);
        }
        return json;
    }

    /** MAC-02: the slots, for tests and reports. */
    public Map<String, ChallengerSlot> slots() {
        return Collections.unmodifiableMap(slotsByInitiation);
    }

    /**
     * Whether the stretch is one whole execution of {@code macro}: every step its, of the same
     * execution, from the first to the last in order (emenda 1, E3). The last may have been cut by
     * the goal; a run that stopped before its last step is not whole, and goes on to the length test.
     */
    private boolean isOneWholeExecutionOf(Idea macro) {
        String macroId = HabitIdeas.id(macro);
        long execution = stretch.get(0).instance();
        for (int position = 0; position < stretch.size(); position++) {
            ExecutionBuffer.Step step = stretch.get(position);
            if (!macroId.equals(step.habit()) || step.instance() != execution
                    || step.stepIndex() != position) {
                return false;
            }
        }
        return stretch.size() == stretch.get(0).nSteps();
    }

    /**
     * A habit with exactly these commands that would stand in for the macro in {@code initiation}:
     * a primitive (chosen anywhere), or a macro of that same initiation, retired or not (emenda 1,
     * E5). A macro of another initiation is never chosen here, so it does not count. Null if none.
     */
    private Idea habitWithCommands(List<Command> commands, String initiation) {
        for (Idea habit : habitsById.values()) {
            if (HabitIdeas.isMacro(habit) && !initiation.equals(HabitIdeas.initiation(habit))) {
                continue;
            }
            if (HabitIdeas.commands(habit).equals(commands)) {
                return habit;
            }
        }
        return null;
    }

    /**
     * What outlives an episode, for a checkpoint: the habits it built, in the order they joined the
     * pool, their numbering, and how far it has read the ExecutionBuffer. The stretch does not: it
     * starts over with every episode.
     */
    public JsonObject state() {
        JsonArray built = new JsonArray();
        List<Idea> habits = new ArrayList<>(habitsById.values());
        for (Idea habit : habits.subList(primitiveCount, habits.size())) {
            JsonObject habitJson = new JsonObject();
            habitJson.addProperty("id", HabitIdeas.id(habit));
            habitJson.addProperty("origin", HabitIdeas.origin(habit));
            JsonArray parents = new JsonArray();
            HabitIdeas.parents(habit).forEach(parents::add);
            habitJson.add("parents", parents);
            habitJson.add("commands", HabitIdeas.toJson(HabitIdeas.commands(habit)));
            habitJson.addProperty("initiation", HabitIdeas.initiation(habit));
            habitJson.addProperty("stretchSteps", HabitIdeas.stretchSteps(habit));
            habitJson.addProperty("stretchUnits", HabitIdeas.stretchUnits(habit));
            habitJson.addProperty("retired", HabitIdeas.isRetired(habit));
            built.add(habitJson);
        }
        JsonObject numbering = new JsonObject();
        macrosBuiltByGoal.forEach(numbering::addProperty);
        JsonObject stateJson = new JsonObject();
        stateJson.add("built", built);
        stateJson.add("macrosBuiltByGoal", numbering);
        stateJson.addProperty("readSeq", nextUnreadSeq);
        if (challengerOn()) {
            JsonObject slotsJson = new JsonObject();
            slotsByInitiation.forEach((initiation, slot) -> slotsJson.add(initiation, slot.toJson()));
            stateJson.add("challengerSlots", slotsJson);
            if (openUse != null) {
                JsonObject useJson = new JsonObject();
                useJson.addProperty("initiation", openUse.initiation);
                useJson.addProperty("macro", openUse.macroId);
                useJson.addProperty("instance", openUse.instance);
                useJson.addProperty("episode", openUse.episode);
                useJson.addProperty("completed", openUse.completed);
                useJson.addProperty("lastEntryWasMine", openUse.lastEntryWasMine);
                stateJson.add("openUse", useJson);
            }
            if (!awaitingNextStage.isEmpty()) {
                JsonArray awaitingJson = new JsonArray();
                for (MacroUse use : awaitingNextStage) {
                    JsonObject useJson = new JsonObject();
                    useJson.addProperty("initiation", use.initiation);
                    useJson.addProperty("macro", use.macroId);
                    useJson.addProperty("instance", use.instance);
                    useJson.addProperty("episode", use.episode);
                    awaitingJson.add(useJson);
                }
                stateJson.add("awaitingNextStage", awaitingJson);
            }
        }
        return stateJson;
    }

    /** Put back the habits a checkpoint holds, into a learner seeded and not yet run. */
    public void restore(JsonObject stateJson) {
        if (habitsById.size() != primitiveCount) {
            throw new IllegalStateException("restore a HabitLearner before it builds anything");
        }
        for (JsonElement element : stateJson.getAsJsonArray("built")) {
            JsonObject habitJson = element.getAsJsonObject();
            if (!HabitIdeas.MACRO.equals(habitJson.get("origin").getAsString())) {
                throw new IllegalArgumentException("a checkpoint holds a habit of origin "
                        + habitJson.get("origin") + ", which this agent does not build");
            }
            List<Command> commands = new ArrayList<>();
            for (JsonElement command : habitJson.getAsJsonArray("commands")) {
                commands.add(Command.fromJson(command.getAsJsonObject()));
            }
            List<String> parents = new ArrayList<>();
            habitJson.getAsJsonArray("parents").forEach(parent -> parents.add(parent.getAsString()));
            Idea macro = HabitIdeas.createMacro(habitJson.get("id").getAsString(), parents, commands,
                    habitJson.get("initiation").getAsString(),
                    habitJson.get("stretchSteps").getAsInt(),
                    habitJson.has("stretchUnits") ? habitJson.get("stretchUnits").getAsDouble()
                            : habitJson.get("stretchSteps").getAsInt());
            if (habitJson.get("retired").getAsBoolean()) {
                HabitIdeas.retire(macro);
            } else {
                activeMacroByInitiation.put(HabitIdeas.initiation(macro), macro);
            }
            add(macro);
        }
        macrosBuiltByGoal.clear();
        stateJson.getAsJsonObject("macrosBuiltByGoal").entrySet()
                .forEach(entry -> macrosBuiltByGoal.put(entry.getKey(), entry.getValue().getAsInt()));
        nextUnreadSeq = stateJson.get("readSeq").getAsLong();
        if (stateJson.has("challengerSlots")) {
            for (Map.Entry<String, JsonElement> slotEntry
                    : stateJson.getAsJsonObject("challengerSlots").entrySet()) {
                ChallengerSlot slot = ChallengerSlot.fromJson(slotEntry.getValue().getAsJsonObject());
                slotsByInitiation.put(slotEntry.getKey(), slot);
                activeMacroByInitiation.put(slotEntry.getKey(), habitsById.get(slot.currentMacroId));
            }
        }
        if (stateJson.has("openUse")) {
            JsonObject useJson = stateJson.getAsJsonObject("openUse");
            openUse = new MacroUse(useJson.get("initiation").getAsString(),
                    useJson.get("macro").getAsString(), useJson.get("instance").getAsLong(),
                    useJson.get("episode").getAsInt());
            openUse.completed = useJson.get("completed").getAsBoolean();
            openUse.lastEntryWasMine = useJson.get("lastEntryWasMine").getAsBoolean();
        }
        if (stateJson.has("awaitingNextStage")) {
            for (JsonElement element : stateJson.getAsJsonArray("awaitingNextStage")) {
                JsonObject useJson = element.getAsJsonObject();
                MacroUse use = new MacroUse(useJson.get("initiation").getAsString(),
                        useJson.get("macro").getAsString(), useJson.get("instance").getAsLong(),
                        useJson.get("episode").getAsInt());
                use.completed = true;
                awaitingNextStage.add(use);
            }
        }
    }
}
