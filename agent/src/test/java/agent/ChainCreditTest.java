package agent;

import agent.codelets.CreditAssignmentCodelet;
import agent.credit.CreditSnapshot;
import agent.credit.StageChain;
import agent.memory.ExecutionBuffer;
import agent.memory.Goal;
import agent.motivation.Drives;
import agent.sim.Observation;
import agent.task.TaskStages;
import br.unicamp.cst.core.entities.MemoryObject;
import br.unicamp.cst.core.entities.Mind;
import org.junit.jupiter.api.Test;

import java.util.HashMap;
import java.util.List;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

/** Vault spec COR-01: credit through the chain of stages, paid when the episode ends. */
class ChainCreditTest {

    private static final double STAGE_STEP = 0.2;      // d (D6, D11)
    private static final double PASS_FRACTION = 0.5;   // f (D10)
    private static final int BRIEF_VISIT_TICKS = 2;   // amendment 1 to D4
    private static final int REACH = 0;
    private static final int GRASP = 1;
    private static final int TRANSPORT = 2;
    private static final int RELEASE = 3;

    // --- the values (D8, D10, D11) -------------------------------------------------------------------
    /** A success pays reach 0.175, grasp 0.15, transport 0.1, release nothing (its own set never). */
    @Test
    void aConcludedStagePaysOnlyTheStagesBeforeIt() {
        int done = TaskStages.DONE;
        assertEquals(0.175, StageChain.setValue(REACH, done, STAGE_STEP, PASS_FRACTION), 1e-12);
        assertEquals(0.15, StageChain.setValue(GRASP, done, STAGE_STEP, PASS_FRACTION), 1e-12);
        assertEquals(0.10, StageChain.setValue(TRANSPORT, done, STAGE_STEP, PASS_FRACTION), 1e-12);
        assertEquals(0.0, StageChain.setValue(RELEASE, done, STAGE_STEP, PASS_FRACTION), 0.0);
        assertEquals(0.10, StageChain.setValue(REACH, TRANSPORT, STAGE_STEP, PASS_FRACTION), 1e-12,
                "ended in transport: only the grasp was concluded after the reach");
        assertEquals(0.0, StageChain.setValue(GRASP, TRANSPORT, STAGE_STEP, PASS_FRACTION), 0.0,
                "the grasp's own conclusion does not pay it");
    }

    // --- the split (D9) ------------------------------------------------------------------------------
    /**
     * Seed 7, episode 1800 of the reference batch (a clean run, one macro per stage): each execution
     * gets its set's value times its units over the set's.
     */
    @Test
    void aSetIsSplitByUnits() {
        StageChain chain = new StageChain();
        chain.stageAt(0, REACH);
        chain.taskStepRan(REACH, 0, "macro_reach_9", "reach|a", 23);
        chain.stageAt(22, GRASP);
        chain.taskStepRan(GRASP, 22, "grab_open", "grasp|a", 1);
        chain.taskStepRan(GRASP, 23, "macro_grasp_6", "grasp|b", 2);
        chain.stageAt(46, TRANSPORT);
        chain.taskStepRan(TRANSPORT, 46, "move_j0_pos", "transport|a", 1);
        chain.taskStepRan(TRANSPORT, 47, "macro_transport_91", "transport|b", 41);
        chain.stageAt(86, RELEASE);
        chain.taskStepRan(RELEASE, 86, "grab_open", "release|a", 1);
        chain.stageAt(87, TaskStages.DONE);

        Map<String, Double> paid = byHabitAndContext(chain.payments(STAGE_STEP, PASS_FRACTION, BRIEF_VISIT_TICKS));
        assertEquals(0.175, paid.get("macro_reach_9 reach|a"), 1e-12);
        assertEquals(0.05, paid.get("grab_open grasp|a"), 1e-12, "0.15 x 1/3");
        assertEquals(0.10, paid.get("macro_grasp_6 grasp|b"), 1e-12, "0.15 x 2/3");
        assertEquals(0.1 / 42, paid.get("move_j0_pos transport|a"), 1e-12);
        assertEquals(0.1 * 41 / 42, paid.get("macro_transport_91 transport|b"), 1e-12);
        assertFalse(paid.containsKey("grab_open release|a"), "the last stage's set is never paid");
    }

    // --- the chain that stayed standing (D4) ---------------------------------------------------------
    /** Going back undoes the attempts it leaves behind: only the redone ones are paid. */
    @Test
    void anAttemptUndoneByGoingBackIsNotPaid() {
        StageChain chain = new StageChain();
        chain.stageAt(0, REACH);
        chain.taskStepRan(REACH, 0, "firstReach", "reach|a", 1);
        chain.stageAt(10, GRASP);
        chain.taskStepRan(GRASP, 10, "firstGrasp", "grasp|a", 1);
        chain.stageAt(20, REACH);                                   // the agent's stage went back
        chain.taskStepRan(REACH, 20, "secondReach", "reach|a", 1);
        chain.stageAt(30, GRASP);
        chain.taskStepRan(GRASP, 30, "secondGrasp", "grasp|a", 1);
        chain.stageAt(40, TRANSPORT);
        chain.taskStepRan(TRANSPORT, 40, "carry", "transport|a", 1);   // the episode ends here

        Map<String, Double> paid = byHabitAndContext(chain.payments(STAGE_STEP, PASS_FRACTION, BRIEF_VISIT_TICKS));
        assertPaid(Map.of("secondReach reach|a", 0.1), paid,
                "a failed episode pays its standing chain: the reach, for the grasp concluded");
    }

    /** A bounce back to reach after the release undoes the whole chain: nothing is paid. */
    @Test
    void aChainUndoneToTheStartPaysNothing() {
        StageChain chain = new StageChain();
        chain.stageAt(0, REACH);
        chain.taskStepRan(REACH, 0, "reachMove", "reach|a", 1);
        chain.stageAt(10, GRASP);
        chain.taskStepRan(GRASP, 10, "close", "grasp|a", 1);
        chain.stageAt(20, TRANSPORT);
        chain.taskStepRan(TRANSPORT, 20, "carry", "transport|a", 1);
        chain.stageAt(30, RELEASE);
        chain.taskStepRan(RELEASE, 30, "openAndBounce", "release|a", 1);
        chain.stageAt(31, REACH);
        assertTrue(chain.payments(STAGE_STEP, PASS_FRACTION, BRIEF_VISIT_TICKS).isEmpty());
        assertTrue(chain.paidByStage(STAGE_STEP, PASS_FRACTION, BRIEF_VISIT_TICKS).isEmpty());
    }

    /**
     * Stages skipped in one jump leave the old attempt of the skipped stage behind an earlier one:
     * it is not standing, and its stage's conclusion still pays the stage before it.
     */
    @Test
    void anOldAttemptBehindAnEarlierStageIsNotStanding() {
        StageChain chain = new StageChain();
        chain.stageAt(0, REACH);
        chain.stageAt(10, GRASP);
        chain.taskStepRan(GRASP, 10, "oldGrasp", "grasp|a", 1);
        chain.stageAt(20, REACH);
        chain.taskStepRan(REACH, 20, "reachAgain", "reach|a", 1);
        chain.stageAt(30, TRANSPORT);                               // reach and grasp in one cycle
        chain.stageAt(40, RELEASE);
        Map<String, Double> paid = byHabitAndContext(chain.payments(STAGE_STEP, PASS_FRACTION, BRIEF_VISIT_TICKS));
        assertPaid(Map.of("reachAgain reach|a", 0.15), paid,
                "grasp and transport concluded after it: 0.1 + 0.05; the old grasp gets nothing");
    }

    /** A step joins the attempt under way when it started, even if it is credited after a later one. */
    @Test
    void aStepJoinsTheAttemptItStartedIn() {
        StageChain chain = new StageChain();
        chain.stageAt(0, REACH);
        chain.stageAt(10, GRASP);
        chain.stageAt(20, REACH);
        chain.taskStepRan(REACH, 5, "startedInTheFirstReach", "reach|a", 1);
        chain.taskStepRan(REACH, 20, "startedInTheSecond", "reach|a", 1);
        chain.stageAt(30, GRASP);
        chain.stageAt(40, TRANSPORT);
        assertPaid(Map.of("startedInTheSecond reach|a", 0.1),
                byHabitAndContext(chain.payments(STAGE_STEP, PASS_FRACTION, BRIEF_VISIT_TICKS)), "the second attempt's");
    }

    // --- brief visits (amendment 1 to D4) ------------------------------------------------------------
    /**
     * Seed 3's first success in the smoke run of 16/12 (episode 64): transport concluded at tick 356,
     * one tick in release, back to transport until ~430. Without the amendment the standing transport
     * set was the last sliver and got nothing of its 300 ticks of work; with it, the tick in release is
     * no attempt, and its step joins the stretch.
     */
    @Test
    void aOneTickVisitDoesNotSplitTheAttempt() {
        StageChain chain = new StageChain();
        chain.stageAt(0, REACH);
        chain.taskStepRan(REACH, 0, "reachMove", "reach|a", 1);
        chain.stageAt(20, GRASP);
        chain.taskStepRan(GRASP, 20, "close", "grasp|a", 1);
        chain.stageAt(51, TRANSPORT);
        chain.taskStepRan(TRANSPORT, 51, "carry", "transport|a", 1);
        chain.stageAt(356, RELEASE);
        chain.taskStepRan(RELEASE, 356, "flicker", "release|a", 1);
        chain.stageAt(357, TRANSPORT);
        chain.taskStepRan(TRANSPORT, 358, "carryOn", "transport|a", 1);
        chain.stageAt(430, RELEASE);
        chain.taskStepRan(RELEASE, 430, "open", "release|a", 1);
        chain.stageAt(453, TaskStages.DONE);
        Map<String, Double> paid = byHabitAndContext(chain.payments(STAGE_STEP, PASS_FRACTION,
                BRIEF_VISIT_TICKS));
        assertEquals(0.1 / 3, paid.get("carry transport|a"), 1e-12, "the whole transport is paid");
        assertEquals(0.1 / 3, paid.get("carryOn transport|a"), 1e-12);
        assertEquals(0.1 / 3, paid.get("flicker release|a"), 1e-12, "the visit's step ran in it");
        Map<String, Double> withoutTheAmendment = byHabitAndContext(chain.payments(STAGE_STEP,
                PASS_FRACTION, 0));
        assertEquals(0.1, withoutTheAmendment.get("carryOn transport|a"), 1e-12, "the last sliver");
        assertFalse(withoutTheAmendment.containsKey("carry transport|a"));
    }

    /** Three ticks back is a real return with a tolerance of two: the attempt before it is undone. */
    @Test
    void aVisitLongerThanTheToleranceStillSplits() {
        StageChain chain = new StageChain();
        chain.stageAt(0, REACH);
        chain.taskStepRan(REACH, 0, "firstReach", "reach|a", 1);
        chain.stageAt(10, GRASP);
        chain.stageAt(13, REACH);
        chain.taskStepRan(REACH, 13, "secondReach", "reach|a", 1);
        chain.stageAt(30, GRASP);
        chain.stageAt(40, TRANSPORT);
        assertPaid(Map.of("secondReach reach|a", 0.1),
                byHabitAndContext(chain.payments(STAGE_STEP, PASS_FRACTION, BRIEF_VISIT_TICKS)),
                "3 ticks in grasp > 2: the first reach was undone");
    }

    /** A flicker that repeats is merged as it repeats: reach, grasp, reach, grasp, reach is one reach. */
    @Test
    void aRepeatedFlickerIsOneAttempt() {
        StageChain chain = new StageChain();
        chain.stageAt(0, REACH);
        chain.taskStepRan(REACH, 0, "macroThatCloses", "reach|a", 3);
        chain.stageAt(5, GRASP);
        chain.stageAt(6, REACH);
        chain.stageAt(8, GRASP);
        chain.stageAt(10, REACH);
        chain.taskStepRan(REACH, 10, "lastNudge", "reach|a", 1);
        chain.stageAt(20, GRASP);
        chain.stageAt(30, TRANSPORT);
        assertPaid(Map.of("macroThatCloses reach|a", 0.075, "lastNudge reach|a", 0.025),
                byHabitAndContext(chain.payments(STAGE_STEP, PASS_FRACTION, BRIEF_VISIT_TICKS)),
                "the macro gets its units' share, not the nudge alone");
    }

    // --- who is in a set (D12) -----------------------------------------------------------------------
    @Test
    void onlyTheTasksGoalsAreStages() {
        assertTrue(StageChain.isTaskStage("reach"));
        assertTrue(StageChain.isTaskStage("release"));
        assertFalse(StageChain.isTaskStage(Goal.RECOVER), "the Safety's executions stay out");
        assertFalse(StageChain.isTaskStage(Goal.EXPLORE), "the Curiosity's too");
    }

    // --- in Credit Assignment ------------------------------------------------------------------------
    private final Mind mind = new Mind();
    private final MemoryObject sensoryMO = mind.createMemoryObject("SensoryMO");
    private final MemoryObject driveMO = mind.createMemoryObject("DriveMO");
    private final MemoryObject goalMO = mind.createMemoryObject("GoalMO");
    private final MemoryObject executionMO =
            mind.createMemoryObject("ExecutionBuffer", new ExecutionBuffer(1000));
    private final MemoryObject creditMO = mind.createMemoryObject("CreditMO");

    private CreditAssignmentCodelet creditCodelet(boolean chainCredit) {
        Config config = new Config();
        config.lambda = 0.0;                        // no trace: what a habit gets is its own
        config.chainCredit = chainCredit;
        CreditAssignmentCodelet codelet = new CreditAssignmentCodelet(config);
        codelet.addInput(executionMO);
        codelet.addInput(driveMO);
        codelet.addInput(sensoryMO);
        codelet.addInput(goalMO);
        codelet.addOutput(creditMO);
        return codelet;
    }

    /**
     * One cycle at this stage of the agent's, under this goal. The Task's level stays put, so no
     * per-cycle credit moves: what a habit's Task credit holds is the chain's payment alone.
     */
    private void cycle(CreditAssignmentCodelet codelet, long cycle, int stage, String goalName,
                       boolean terminal) {
        sensoryMO.setI(Observation.toIdea(Traj.copy(0), cycle, 0, cycle == 0, terminal));
        double[] levels = new double[Drives.N];
        levels[Drives.TASK] = 0.5;
        driveMO.setI(Drives.toIdea(cycle, levels, levels, stage, cycle == 0, 0.0));
        String source = Goal.RECOVER.equals(goalName) ? Goal.SAFETY : Goal.TASK;
        goalMO.setI(Goal.toIdea(cycle, source, goalName, stage, cycle, new double[0]));
        codelet.notifyCodelet();
    }

    private void ran(String habit, long startCycle, String goal, String context) {
        ((ExecutionBuffer) executionMO.getI()).addStep(habit, startCycle, 0, 1, List.of(), List.of(),
                startCycle, startCycle + 1, "done", goal, startCycle, context, 0);
    }

    private static double taskCredit(CreditAssignmentCodelet codelet, String habit, String context,
                                     CreditSnapshot.Read read) {
        return codelet.table().snapshot(habit).value(context, read)[Drives.TASK];
    }

    /** A successful episode, a Safety step in the grasp: the chain pays, per unit, what D8–D12 say. */
    private CreditAssignmentCodelet aSuccessfulEpisode(boolean chainCredit) {
        CreditAssignmentCodelet codelet = creditCodelet(chainCredit);
        cycle(codelet, 0, REACH, "reach", false);
        ran("reachMove", 0, "reach", "reach|a");
        cycle(codelet, 1, GRASP, "grasp", false);
        ran("safetyLift", 1, Goal.RECOVER, "recover|a");
        cycle(codelet, 2, GRASP, Goal.RECOVER, false);
        ran("graspClose", 2, "grasp", "grasp|a");
        cycle(codelet, 3, TRANSPORT, "transport", false);
        ran("carry", 3, "transport", "transport|a");
        cycle(codelet, 4, RELEASE, "release", false);
        ran("open", 4, "release", "release|a");
        cycle(codelet, 5, TaskStages.DONE, "done", true);
        return codelet;
    }

    @Test
    void theEpisodesEndPaysTheChainInTheTasksPartPerUnit() {
        CreditAssignmentCodelet codelet = aSuccessfulEpisode(true);
        CreditSnapshot.Read mean = CreditSnapshot.Read.MEAN;
        assertEquals(0.175, taskCredit(codelet, "reachMove", "reach|a", mean), 1e-12,
                "the mean per unit: the payment brought no units");
        assertEquals(0.15, taskCredit(codelet, "graspClose", "grasp|a", mean), 1e-12,
                "alone in its set: the Safety's step took no part of it");
        assertEquals(0.10, taskCredit(codelet, "carry", "transport|a", mean), 1e-12);
        assertEquals(0.0, taskCredit(codelet, "open", "release|a", mean), 0.0);
        assertEquals(0.0, taskCredit(codelet, "safetyLift", "recover|a", mean), 0.0, "D12");
        assertEquals("chain reach 0.175 over 1 units in 1 steps; grasp 0.150 over 1 units in 1 steps;"
                + " transport 0.100 over 1 units in 1 steps;", codelet.lastChainPaidSummary());
    }

    /** Off, the default: the agent before it, no payment and nothing on the episode's line. */
    @Test
    void offByDefaultNothingIsPaid() {
        assertFalse(new Config().chainCredit);
        CreditAssignmentCodelet codelet = aSuccessfulEpisode(false);
        assertEquals(0.0, taskCredit(codelet, "reachMove", "reach|a", CreditSnapshot.Read.SUM), 0.0);
        assertEquals(0.0, taskCredit(codelet, "graspClose", "grasp|a", CreditSnapshot.Read.SUM), 0.0);
        assertEquals("", codelet.lastChainPaidSummary());
    }

    @Test
    void refusedWithoutATaskOrWithAValueOutOfRange() {
        Config noTask = Config.forCondition("C5");
        noTask.chainCredit = true;
        assertThrows(IllegalArgumentException.class, noTask::validate);
        Config noStep = new Config();
        noStep.chainCredit = true;
        noStep.chainCreditStageStep = 0.0;
        assertThrows(IllegalArgumentException.class, noStep::validate);
        Config tooMuch = new Config();
        tooMuch.chainCredit = true;
        tooMuch.chainCreditPassFraction = 1.5;
        assertThrows(IllegalArgumentException.class, tooMuch::validate);
        Config negativeTolerance = new Config();
        negativeTolerance.chainCredit = true;
        negativeTolerance.chainCreditBriefVisitTicks = -1;
        assertThrows(IllegalArgumentException.class, negativeTolerance::validate);
        Config fine = new Config();
        fine.chainCredit = true;
        fine.validate();
        assertEquals(2, fine.chainCreditBriefVisitTicks, "amendment 1 to D4: two ticks");
    }

    /** The same executions paid, each the same up to rounding. */
    private static void assertPaid(Map<String, Double> expected, Map<String, Double> paid,
                                   String message) {
        assertEquals(expected.keySet(), paid.keySet(), message);
        for (Map.Entry<String, Double> entry : expected.entrySet()) {
            assertEquals(entry.getValue(), paid.get(entry.getKey()), 1e-12, message);
        }
    }

    private static Map<String, Double> byHabitAndContext(List<StageChain.Payment> payments) {
        Map<String, Double> paid = new HashMap<>();
        for (StageChain.Payment payment : payments) {
            paid.merge(payment.habit() + " " + payment.context(), payment.taskCredit(), Double::sum);
        }
        return paid;
    }
}
