package agent;

import agent.codelets.CreditAssignmentCodelet;
import agent.credit.CreditSnapshot;
import agent.memory.ExecutionBuffer;
import agent.motivation.Drives;
import agent.motivation.FinishingTension;
import agent.sim.Observation;
import agent.task.TaskStages;
import br.unicamp.cst.core.entities.MemoryObject;
import br.unicamp.cst.core.entities.Mind;
import br.unicamp.cst.representation.idea.Idea;
import com.google.gson.JsonObject;
import org.junit.jupiter.api.Test;

import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

/** Vault spec TEN-01: the tension of finishing. */
class TensionTest {

    private static final String RELEASE_HOLDING = "release|e4,3,20c4,4,20h1k1d0";
    /** At release with the cube: the Task at 0.22, the tension at 0.78 (spec TEN-01, As contas). */
    private static final double TASK_OVER_THE_PAD = 0.22;
    private static final double TENSION_OVER_THE_PAD = 0.78;

    private final Mind mind = new Mind();
    private final MemoryObject sensoryMO = mind.createMemoryObject("SensoryMO");
    private final MemoryObject driveMO = mind.createMemoryObject("DriveMO");
    private final MemoryObject executionMO =
            mind.createMemoryObject("ExecutionBuffer", new ExecutionBuffer(1000));
    private final MemoryObject creditMO = mind.createMemoryObject("CreditMO");
    private final MemoryObject sensoryBufferMO = mind.createMemoryObject("SensoryBuffer");

    // --- the level (D2) ------------------------------------------------------------------------------
    /** The episode's record of the task done: kept through a bounce, zeroed by success, restarted. */
    @Test
    void theTensionKeepsTheEpisodesBestAndZeroesAtSuccess() {
        FinishingTension tension = new FinishingTension();
        assertEquals(0.06, tension.level(0.94, 0, true), 1e-12, "the episode starts");
        assertEquals(0.38, tension.level(0.62, 1, false), 1e-12, "reached the cube");
        assertEquals(0.42, tension.level(0.58, 2, false), 1e-12, "grasped it");
        assertEquals(0.78, tension.level(0.22, 3, false), 1e-12, "over the pad");
        assertEquals(0.78, tension.level(1.00, 0, false), 1e-12,
                "the cube bounced: the stage is back at reach, the tension is not");
        assertEquals(0.78, tension.level(0.62, 1, false), 1e-12, "reached again: no new record");
        assertEquals(0.0, tension.level(0.0, TaskStages.DONE, false), 0.0, "done: discharged");
        assertEquals(0.06, tension.level(0.94, 0, true), 1e-12, "a new episode, a new record");
    }

    // --- the credit (D5) -----------------------------------------------------------------------------
    private CreditAssignmentCodelet creditCodelet() {
        Config config = new Config();
        config.lambda = 0.0;                        // each step its own change: no trace
        CreditAssignmentCodelet codelet = new CreditAssignmentCodelet(config);
        codelet.addInput(executionMO);
        codelet.addInput(sensoryBufferMO);
        codelet.addInput(driveMO);
        codelet.addInput(sensoryMO);
        codelet.addOutput(creditMO);
        return codelet;
    }

    /** One cycle with these Task and tension levels (the other drives at 0) at this stage. */
    private void cycle(CreditAssignmentCodelet codelet, long cycle, double task, double tension,
                       int stage) {
        JsonObject observation = Traj.copy(0);
        sensoryMO.setI(Observation.toIdea(observation, cycle, 0, cycle == 0, false));
        double[] levels = new double[Drives.N];
        levels[Drives.TASK] = task;
        levels[Drives.TENSION] = tension;
        driveMO.setI(Drives.toIdea(cycle, levels, levels, stage, cycle == 0, 0.0));
        codelet.notifyCodelet();
    }

    private void ran(String habit, long startCycle, long endCycle, String context) {
        ((ExecutionBuffer) executionMO.getI()).addStep(habit, endCycle, 0, 1, List.of(), List.of(),
                startCycle, endCycle, "done", "release", 1, context, 0);
    }

    private static double[] summed(CreditAssignmentCodelet codelet, String habit) {
        return codelet.table().snapshot(habit).value(habit, CreditSnapshot.Read.SUM);
    }

    /**
     * Rising costs nothing, a bounce and the grasp after it move the Task but not the tension, and
     * only the habit that finishes is paid the tension it held. The Task is credited as before.
     */
    @Test
    void onlyTheDischargeIsCreditedAndADropPaysNothingThroughTheTension() {
        CreditAssignmentCodelet codelet = creditCodelet();
        cycle(codelet, 0, 0.94, 0.06, 0);
        ran("carry", 0, 1, "carry");
        cycle(codelet, 1, TASK_OVER_THE_PAD, TENSION_OVER_THE_PAD, 3);   // over the pad
        ran("openAndBounce", 1, 2, "openAndBounce");
        cycle(codelet, 2, 1.00, TENSION_OVER_THE_PAD, 0);                 // back at reach
        ran("reachAgain", 2, 3, "reachAgain");
        cycle(codelet, 3, 0.62, TENSION_OVER_THE_PAD, 1);
        ran("carryAgain", 3, 4, "carryAgain");
        cycle(codelet, 4, TASK_OVER_THE_PAD, TENSION_OVER_THE_PAD, 3);
        ran("openAndHit", 4, 5, "openAndHit");
        cycle(codelet, 5, 0.0, 0.0, TaskStages.DONE);
        cycle(codelet, 6, 0.0, 0.0, TaskStages.DONE);                     // reads the last step

        assertEquals(0.0, summed(codelet, "carry")[Drives.TENSION], 0.0, "the rise is no cost");
        assertEquals(0.72, summed(codelet, "carry")[Drives.TASK], 1e-12, "the Task pays the carry");
        assertEquals(0.0, summed(codelet, "openAndBounce")[Drives.TENSION], 0.0, "a bounce: nothing");
        assertEquals(-0.78, summed(codelet, "openAndBounce")[Drives.TASK], 1e-12, "charged as before");
        assertEquals(0.0, summed(codelet, "reachAgain")[Drives.TENSION], 0.0, "no new record");
        assertEquals(0.0, summed(codelet, "carryAgain")[Drives.TENSION], 0.0, "no new record");
        assertEquals(TENSION_OVER_THE_PAD, summed(codelet, "openAndHit")[Drives.TENSION], 1e-12,
                "the discharge pays the habit that finished");
        assertEquals(TASK_OVER_THE_PAD, summed(codelet, "openAndHit")[Drives.TASK], 1e-12);
    }

    /**
     * The case that motivated TEN-01 (R3, the silent failure): in release with the cube, an open that
     * hits 63% of the time -- seed 6 of ENV-01's forgetting arm, the lowest (code_notes entry 59) --
     * scores below zero without the tension and above it with the tension on: -0.033 and +0.35 in the
     * spec's arithmetic. Its credit comes through Credit Assignment, 100 opens, as in a run.
     */
    @Test
    void inReleaseAnOpenThatHitsSixtyThreePercentFlipsToPositiveWithTheTension() {
        CreditAssignmentCodelet codelet = creditCodelet();
        cycle(codelet, 0, 0.94, 0.06, 0);
        long now = 1;
        for (int open = 0; open < 100; open++) {
            boolean hits = open < 63;
            cycle(codelet, now, TASK_OVER_THE_PAD, TENSION_OVER_THE_PAD, 3);   // over the pad again
            ran("grab_open", now, now + 1, RELEASE_HOLDING);
            now++;
            if (hits) {
                cycle(codelet, now, 0.0, 0.0, TaskStages.DONE);
            } else {
                cycle(codelet, now, 1.0, TENSION_OVER_THE_PAD, 0);             // bounced to reach
            }
            now++;
        }
        cycle(codelet, now, TASK_OVER_THE_PAD, TENSION_OVER_THE_PAD, 3);

        double[] meanCredit = codelet.table().snapshot("grab_open")
                .value(RELEASE_HOLDING, CreditSnapshot.Read.MEAN);
        assertEquals(0.63 * 0.22 - 0.37 * 0.78, meanCredit[Drives.TASK], 1e-9);
        assertEquals(0.63 * 0.78, meanCredit[Drives.TENSION], 1e-9);

        double[] levelsWithoutTension = new double[Drives.N];
        levelsWithoutTension[Drives.TASK] = TASK_OVER_THE_PAD;
        double[] levelsWithTension = levelsWithoutTension.clone();
        levelsWithTension[Drives.TENSION] = TENSION_OVER_THE_PAD;
        double scoreWithout = 0.0;
        double scoreWith = 0.0;
        for (int drive = 0; drive < Drives.N; drive++) {        // E(h), eq. (4.1)
            scoreWithout += levelsWithoutTension[drive] * meanCredit[drive];
            scoreWith += levelsWithTension[drive] * meanCredit[drive];
        }
        assertEquals(-0.033, scoreWithout, 0.001);
        assertEquals(0.35, scoreWith, 0.001);
        assertTrue(scoreWithout < 0 && scoreWith > 0, "the open's sign flips");
    }

    // --- the switch (D9, D10) ------------------------------------------------------------------------
    @Test
    void offByDefaultAndRefusedWithoutATask() {
        assertEquals(0.0, new Config().gains[Drives.TENSION], 0.0, "off: gain 0, the agent as before");
        Config noTask = Config.forCondition("C5");
        noTask.tension = true;
        assertThrows(IllegalArgumentException.class, noTask::validate);
        Config withTask = Config.forCondition("C4");
        withTask.tension = true;
        withTask.validate();
        assertEquals(1.0, withTask.tensionGain, 0.0, "D9: the Task's gain");
    }
}
