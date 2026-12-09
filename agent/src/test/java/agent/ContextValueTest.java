package agent;

import agent.codelets.CreditAssignmentCodelet;
import agent.codelets.PlanTrackerCodelet;
import agent.credit.CreditSnapshot;
import agent.credit.CreditTable;
import agent.credit.Forgetting;
import agent.habit.Command;
import agent.habit.HabitIdeas;
import agent.memory.ExecutionBuffer;
import agent.memory.Goal;
import agent.memory.Plan;
import agent.motivation.Characterization;
import agent.motivation.Drives;
import agent.sim.Observation;
import br.unicamp.cst.core.entities.MemoryObject;
import br.unicamp.cst.core.entities.Mind;
import br.unicamp.cst.representation.idea.Idea;
import com.google.gson.JsonObject;
import org.junit.jupiter.api.Test;

import java.util.ArrayList;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * Vault spec VAL-01: the gripper's state in the context (G2) and the value of each context (V1).
 * The credit rule is driven through its memories, as CodeletsTest does, with steps built by hand.
 */
class ContextValueTest {

    private static final CreditSnapshot.Read SUM = CreditSnapshot.Read.SUM;

    private final Mind mind = new Mind();
    private final MemoryObject sensoryMO = mind.createMemoryObject("SensoryMO");
    private final MemoryObject driveMO = mind.createMemoryObject("DriveMO");
    private final MemoryObject goalMO = mind.createMemoryObject("GoalMO");
    private final MemoryObject planMO = mind.createMemoryObject("PlanMO");
    private final MemoryObject trackerMO = mind.createMemoryObject("PlanTrackerMO");
    private final MemoryObject executionMO =
            mind.createMemoryObject("ExecutionBuffer", new ExecutionBuffer(100));
    private final MemoryObject creditMO = mind.createMemoryObject("CreditMO");

    private CreditAssignmentCodelet credit(Config cfg) {
        CreditAssignmentCodelet c = new CreditAssignmentCodelet(cfg);
        c.addInput(executionMO);
        c.addInput(driveMO);
        c.addInput(sensoryMO);
        c.addOutput(creditMO);
        return c;
    }

    private static Idea at(long cycle, boolean episodeStart, boolean terminal) {
        return Observation.toIdea(Traj.copy(0), cycle, 0, episodeStart, terminal);
    }

    private static Idea at(long cycle, boolean terminal) {
        return at(cycle, cycle == 0, terminal);
    }

    /** One cycle with the Task at {@code task} and the Effort at {@code effort}; the rest 0. */
    private void cycle(CreditAssignmentCodelet c, long cycle, double task, double effort,
                       boolean episodeStart, boolean terminal) {
        sensoryMO.setI(at(cycle, episodeStart, terminal));
        double[] levels = {0, task, 0, effort, 0};
        driveMO.setI(Drives.toIdea(cycle, levels, levels, 0, episodeStart, 0.0));
        c.notifyCodelet();
    }

    private void cycle(CreditAssignmentCodelet c, long cycle, double task) {
        cycle(c, cycle, task, 0.0, false, false);
    }

    private void start(CreditAssignmentCodelet c, long cycle, double task) {
        cycle(c, cycle, task, 0.0, true, false);
    }

    private void end(CreditAssignmentCodelet c, long cycle, double task) {
        cycle(c, cycle, task, 0.0, false, true);
    }

    private ExecutionBuffer buffer() {
        return (ExecutionBuffer) executionMO.getI();
    }

    /** A primitive's step from {@code start} to {@code end}, chosen in {@code context}. */
    private void step(String habit, long start, long end, String context, String endContext) {
        buffer().addStep(habit, start, 0, 1, List.of(), List.of(), start, end, "done", "grasp", 1,
                context, 0, false, false, endContext);
    }

    private static double taskSum(CreditAssignmentCodelet c, String habit, String context) {
        return c.table().snapshot(habit).value(context, SUM)[Drives.TASK];
    }

    private static double taskValue(CreditAssignmentCodelet c, String context) {
        return c.table().contextValue(context)[Drives.TASK];
    }

    private static Config withValue(double discount) {
        Config cfg = new Config();
        cfg.lambda = 0.5;
        cfg.contextValueDiscount = discount;
        return cfg;
    }

    /** Episode of two steps: A from ctxA to ctxB (Task 1 to 0.8), then B, which ends it (to 0.7). */
    private void twoSteps(CreditAssignmentCodelet c, long base) {
        start(c, base, 1.0);
        cycle(c, base + 1, 0.9);
        step("A", base, base + 2, "ctxA", "ctxB");
        cycle(c, base + 2, 0.8);
        cycle(c, base + 3, 0.75);
        step("B", base + 2, base + 4, "ctxB", null);
        end(c, base + 4, 0.7);
    }

    /**
     * First episode: no value yet, so the credit is today's (B its 0.1, A its 0.2 plus B's 0.1 at
     * lambda^2), and at the end each context takes what followed it: A's 0.2 and B's 0.1 for ctxA,
     * B's 0.1 for ctxB (D12). Second episode: A's target adds the value of where it ended (ctxB,
     * 0.1); its TD error against ctxA's 0.3 is 0, and so is B's against 0.1, so A gets nothing
     * through the trace. B, whose step ends the episode, gets its change and nothing after (D11).
     */
    @Test
    void theTargetAddsTheValueWhereTheStepEndedAndTheTraceGetsTheTdError() {
        CreditAssignmentCodelet c = credit(withValue(1.0));
        start(c, 0, 1.0);
        cycle(c, 1, 0.9);
        step("A", 0, 2, "ctxA", "ctxB");
        cycle(c, 2, 0.8);
        assertTrue(c.table().valuedContexts().isEmpty(), "the value waits for the episode's end");
        cycle(c, 3, 0.75);
        step("B", 2, 4, "ctxB", null);
        end(c, 4, 0.7);
        assertEquals(0.2 + 0.25 * 0.1, taskSum(c, "A", "ctxA"), 1e-12);
        assertEquals(0.1, taskSum(c, "B", "ctxB"), 1e-12);
        assertEquals(0.3, taskValue(c, "ctxA"), 1e-12);
        assertEquals(0.1, taskValue(c, "ctxB"), 1e-12);

        start(c, 10, 1.0);
        cycle(c, 11, 0.9);
        step("A", 10, 12, "ctxA", "ctxB");
        cycle(c, 12, 0.8);
        double aAfterItsStep = taskSum(c, "A", "ctxA");
        assertEquals(0.225 + 0.2 + 0.1, aAfterItsStep, 1e-12);   // its change + the value of ctxB
        cycle(c, 13, 0.75);
        step("B", 12, 14, "ctxB", null);
        end(c, 14, 0.7);
        assertEquals(0.2, taskSum(c, "B", "ctxB"), 1e-12);        // nothing after the last step
        assertEquals(aAfterItsStep, taskSum(c, "A", "ctxA"), 1e-12);   // TD error 0
        assertEquals(0.3, taskValue(c, "ctxA"), 1e-12);
        assertEquals(0.1, taskValue(c, "ctxB"), 1e-12);
    }

    /** The same episodes with the value off: today's rule, the trace carrying B's change to A. */
    @Test
    void withTheValueOffTheSameStepsAreCreditedAsBefore() {
        Config cfg = new Config();
        cfg.lambda = 0.5;
        CreditAssignmentCodelet c = credit(cfg);
        twoSteps(c, 0);
        twoSteps(c, 10);
        assertEquals(2 * (0.2 + 0.25 * 0.1), taskSum(c, "A", "ctxA"), 1e-12);
        assertEquals(0.2, taskSum(c, "B", "ctxB"), 1e-12);
        assertTrue(c.table().valuedContexts().isEmpty(), "no value kept while it is off");
    }

    /**
     * The chain of the spec, one episode each: closing with the gripper open changes nothing during
     * its step; the grasp comes 16 one-cycle steps later, in "closing", past the trace's floor.
     * Without the value closing never sees it. With it, from the second episode on, closing gets the
     * value of "closing": every step there was followed by the grasp, 0.2 (D12). A value learned
     * from its own targets would be at 0.05 here (spec VAL-01, D12).
     */
    @Test
    void closingGetsTheGraspThroughTheValueOfClosing() {
        Config off = new Config();
        off.lambda = 0.5;
        assertEquals(0.0, closeCreditAfterChains(off), 1e-12);
        assertEquals(49 * 0.2 / 50, closeCreditAfterChains(withValue(1.0)), 1e-12);
    }

    private double closeCreditAfterChains(Config cfg) {
        executionMO.setI(new ExecutionBuffer(100));
        CreditAssignmentCodelet c = credit(cfg);
        int waitSteps = 16;
        for (int chain = 0; chain < 50; chain++) {
            long base = chain * 40L;
            start(c, base, 1.0);
            cycle(c, base + 1, 1.0);
            step("close", base, base + 2, "open", "closing");
            cycle(c, base + 2, 1.0);
            for (int k = 0; k < waitSteps; k++) {
                long end = base + 3 + k;
                boolean grasp = k == waitSteps - 1;
                step("wrist", end - 1, end, "closing", grasp ? null : "closing");
                if (grasp) {
                    end(c, end, 0.8);
                } else {
                    cycle(c, end, 1.0);
                }
            }
        }
        return c.table().snapshot("close").value("open", CreditSnapshot.Read.MEAN)[Drives.TASK];
    }

    /** Only the Task and the tension have a value (D5): the Effort is credited as without it. */
    @Test
    void onlyTheTaskAndTheTensionHaveAValue() {
        CreditAssignmentCodelet c = credit(withValue(1.0));
        cycle(c, 0, 1.0, 0.0, true, false);
        cycle(c, 1, 1.0, 0.5, false, false);
        step("A", 0, 2, "ctxA", "ctxA");
        cycle(c, 2, 0.9, 0.5, false, false);
        cycle(c, 3, 0.9, 1.0, false, false);
        step("A", 2, 4, "ctxA", null);
        cycle(c, 4, 0.9, 1.0, false, true);
        assertEquals(0.0, c.table().contextValue("ctxA")[Drives.EFFORT]);
        assertEquals((0.1 + 0.0) / 2, taskValue(c, "ctxA"), 1e-12);   // what followed each step
        assertEquals(-1.0, c.table().snapshot("A").value("ctxA", SUM)[Drives.EFFORT], 1e-12);
    }

    /**
     * A discount below 1 weighs what follows by discount^cycles: in the value, a later step's change
     * by the cycles of the steps before it; in a target, the value after by the step's own cycles.
     */
    @Test
    void theDiscountWeighsWhatFollowsByItsCycles() {
        CreditAssignmentCodelet c = credit(withValue(0.5));
        start(c, 0, 1.0);
        cycle(c, 1, 1.0);
        step("A", 0, 2, "ctxA", "ctxB");               // two cycles, no change
        cycle(c, 2, 1.0);
        step("B", 2, 3, "ctxB", null);
        end(c, 3, 0.8);                                // B: 0.2
        assertEquals(0.2, taskValue(c, "ctxB"), 1e-12);
        assertEquals(0.25 * 0.2, taskValue(c, "ctxA"), 1e-12);

        start(c, 20, 1.0);
        cycle(c, 21, 1.0);
        step("C", 20, 22, "ctxC", "ctxB");
        cycle(c, 22, 1.0);
        assertEquals(0.25 * 0.2, taskSum(c, "C", "ctxC"), 1e-12);
    }

    // --- where a step ended (PlanTracker) ------------------------------------------------

    private PlanTrackerCodelet tracker(Config cfg) {
        PlanTrackerCodelet t = new PlanTrackerCodelet(cfg);
        t.addInput(sensoryMO);
        t.addInput(goalMO);
        t.addInput(driveMO);
        t.addInput(planMO);
        t.addOutput(trackerMO);
        t.addOutput(executionMO);
        return t;
    }

    private static Idea twoStepHabit() {
        double deg = Math.toRadians(1.0);
        return HabitIdeas.create("two", HabitIdeas.MACRO, List.of(), List.of(
                new Command(Command.MOVE, 0, deg, 0.4, 20, 0),
                new Command(Command.MOVE, 1, -deg, 0.4, 20, 1)));
    }

    private List<ExecutionBuffer.Step> steps() {
        List<ExecutionBuffer.Step> out = new ArrayList<>();
        for (ExecutionBuffer.Entry e : buffer().since(0)) {
            if (e instanceof ExecutionBuffer.Step s) {
                out.add(s);
            }
        }
        return out;
    }

    /**
     * A step cut by the next plan ends in the context that plan is chosen in: this cycle's goal and
     * the observation's bin, with the gripper's state when it is in the context. A step cut by the
     * episode's end ends nowhere.
     */
    @Test
    void theTrackerRecordsTheContextAStepEndedIn() {
        Config cfg = new Config();
        cfg.gripperInContext = "credit";
        PlanTrackerCodelet t = tracker(cfg);
        goalMO.setI(Goal.toIdea(1, Goal.TASK, "transport", 2, 0, new double[0]));
        double[] levels = new double[Drives.N];
        driveMO.setI(Drives.toIdea(0, levels, levels, 2, false, 0.0));
        sensoryMO.setI(at(0, false));
        t.notifyCodelet();
        planMO.setI(new Plan(1, twoStepHabit(), "transport", 1, "ctx", 0.0));
        t.notifyCodelet();
        sensoryMO.setI(at(1, false));
        t.notifyCodelet();
        planMO.setI(new Plan(2, twoStepHabit(), "transport", 1, "ctx", 0.0));
        t.notifyCodelet();
        Observation ended = Observation.of(sensoryMO);
        assertEquals(CreditTable.context("transport", Characterization.key(ended, true)),
                steps().get(0).endContext());
        assertTrue(steps().get(0).endContext().matches(".*g[afv]"), steps().get(0).endContext());

        sensoryMO.setI(at(2, true));                    // the episode ends mid-step
        t.notifyCodelet();
        assertEquals(PlanTrackerCodelet.INTERRUPTED, steps().get(1).outcome());
        assertNull(steps().get(1).endContext());
    }

    // --- the gripper's state (G2) ----------------------------------------------------------

    private static Observation gripper(boolean commandedOpen, double width, boolean holding) {
        JsonObject o = Traj.copy(0);
        JsonObject g = o.getAsJsonObject("innerSense").getAsJsonObject("gripper");
        g.addProperty("commanded_open", commandedOpen);
        g.addProperty("width", width);
        g.addProperty("isHolding", holding);
        return new Observation(Observation.toIdea(o, 1, 0, false, false));
    }

    /** D6: open by the command; closing above 2 cm or holding; closed on nothing at 2 cm or less. */
    @Test
    void theGripperStateIsReadFromTheBody() {
        assertEquals('a', Characterization.gripperState(gripper(true, 0.105, false)));
        assertEquals('a', Characterization.gripperState(gripper(true, 0.004, false)));   // opening
        assertEquals('f', Characterization.gripperState(gripper(false, 0.05, false)));
        assertEquals('f', Characterization.gripperState(gripper(false, 0.021, false)));
        assertEquals('v', Characterization.gripperState(gripper(false, 0.02, false)));
        assertEquals('v', Characterization.gripperState(gripper(false, 0.0045, false)));
        assertEquals('f', Characterization.gripperState(gripper(false, 0.0045, true)));  // holding
    }

    /**
     * The key ends in the gripper's field, so the middle context -- and with it what borrows and
     * whether the cube is held -- reads as without it; the vector gains one dimension of salience
     * bins per state.
     */
    @Test
    void theGripperIsTheKeysLastFieldAndTheVectorsLastDimension() {
        Observation closedEmpty = gripper(false, 0.0045, false);
        String plain = Characterization.key(closedEmpty);
        String withGripper = Characterization.key(closedEmpty, true);
        assertEquals(plain + "gv", withGripper);
        assertEquals(plain, Characterization.key(closedEmpty, false));
        assertEquals(CreditTable.middleContext(CreditTable.context("grasp", plain)),
                CreditTable.middleContext(CreditTable.context("grasp", withGripper)));
        double[] vector = Characterization.vector(closedEmpty, 3.0, true);
        assertEquals(Characterization.DIMS + 1, vector.length);
        assertEquals(6.0, vector[Characterization.DIMS]);
        assertEquals(0.0, Characterization.vector(gripper(true, 0.1, false), 3.0, true)[Characterization.DIMS]);
        assertEquals(Characterization.DIMS, Characterization.vector(closedEmpty, 3.0, false).length);
    }

    // --- checkpoint and Config -------------------------------------------------------------

    /** The values are saved and come back; a table without them saves no "values" (format 5's). */
    @Test
    void theValuesSurviveACheckpoint() {
        CreditTable table = new CreditTable(Forgetting.byName("0.999,0.001,10"));
        table.setCurrentEpisode(3);
        table.add("A", "ctxA", new double[]{0, 0.1, 0, 0, 0}, 1.0, true);
        table.closeExecutions();
        assertFalse(table.state().has("values"));
        table.addContextValueSample("ctxA", new double[]{0, 0.3, 0, 0, 0.2});
        table.setCurrentEpisode(7);
        table.addContextValueSample("ctxA", new double[]{0, 0.1, 0, 0, 0.0});
        JsonObject saved = table.state();
        assertTrue(saved.has("values"));
        CreditTable restored = new CreditTable(Forgetting.byName("0.999,0.001,10"));
        restored.restore(saved);
        assertEquals(saved, restored.state());
        assertEquals(table.contextValue("ctxA")[Drives.TASK], restored.contextValue("ctxA")[Drives.TASK]);
        assertTrue(table.contextValue("ctxA")[Drives.TASK] < 0.2, "the older sample weighs less");
    }

    @Test
    void theConfigRefusesWhatTheValueCannotDo() {
        Config badName = new Config();
        badName.gripperInContext = "novelty";
        assertThrows(IllegalArgumentException.class, badName::validate);
        Config badDiscount = new Config();
        badDiscount.contextValueDiscount = 1.5;
        assertThrows(IllegalArgumentException.class, badDiscount::validate);
        Config withMacros = new Config();
        withMacros.contextValueDiscount = 1.0;
        withMacros.macroRule = "sum";
        assertThrows(IllegalArgumentException.class, withMacros::validate);
        Config fine = Config.forCondition("C4");
        fine.gripperInContext = "credit-and-novelty";
        fine.contextValueDiscount = 1.0;
        fine.validate();
        assertTrue(fine.gripperInCredit() && fine.gripperInNovelty() && fine.contextValueOn());
        Config off = new Config();
        assertFalse(off.gripperInCredit() || off.gripperInNovelty() || off.contextValueOn());
    }
}
