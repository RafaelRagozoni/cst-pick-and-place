package agent;

import agent.credit.CreditSnapshot;
import agent.credit.CreditTable;
import agent.habit.Command;
import agent.habit.HabitIdeas;
import agent.memory.ExecutionBuffer;
import agent.motivation.Characterization;
import agent.motivation.CuriosityYield;
import agent.motivation.Drives;
import agent.motivation.NoveltyArchive;
import agent.motivation.Yields;
import agent.selection.Selector;
import agent.selection.Selector.Candidate;
import agent.selection.Selectors;
import agent.sim.Observation;
import agent.task.TaskStages;
import br.unicamp.cst.representation.idea.Idea;
import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import org.junit.jupiter.api.Test;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Random;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

/** The plain data structures under the codelets. */
class UnitsTest {

    // --- habits ------------------------------------------------------------------
    @Test
    void habitIdeaKeepsCommandOrderPastTenRecords() {
        List<Command> cmds = new ArrayList<>();
        for (int i = 0; i < 12; i++) {
            cmds.add(new Command(Command.MOVE, i % 6, 0.01 * (i + 1), 0.4, 20.0, i));
        }
        Idea h = HabitIdeas.create("h1", HabitIdeas.MACRO, List.of("a", "b"), cmds);
        assertEquals(cmds, HabitIdeas.commands(h));
        assertEquals(12, HabitIdeas.steps(h).size());
        assertEquals("macro", HabitIdeas.origin(h));
    }

    @Test
    void stepsGroupParallelRecords() {
        List<Command> cmds = List.of(
                new Command(Command.MOVE, 0, 0.1, 0.4, 20, 1),
                new Command(Command.MOVE, 1, 0.1, 0.4, 20, 0),
                new Command(Command.MOVE, 2, 0.1, 0.4, 20, 1));
        List<List<Command>> steps = HabitIdeas.steps(HabitIdeas.create("p", "parallel", List.of(), cmds));
        assertEquals(2, steps.size());
        assertEquals(1, steps.get(0).size());
        assertEquals(2, steps.get(1).size());
        assertEquals(1, steps.get(0).get(0).joint());
    }

    @Test
    void recordIdsMatchActionsPy() {
        assertEquals("move_j3_neg", new Command(Command.MOVE, 3, -0.01, 0.4, 20, 0).recordId());
        assertEquals("grab_open", new Command(Command.GRAB, -1, 0, 0, -20, 0).recordId());
        assertEquals("grab_close", new Command(Command.GRAB, -1, 0, 0, 20, 0).recordId());
    }

    // --- novelty ------------------------------------------------------------------
    @Test
    void noveltyFallsWithRevisitsAndRecoversWithTime() {
        NoveltyArchive a = new NoveltyArchive(3, 1.0, 100, 0.99);
        assertEquals(NoveltyArchive.EMPTY_SPARSENESS, a.sparseness(new double[]{0, 0}));
        double[] far = {10, 10};
        a.visit(new double[]{0, 0}, "origin", 0);
        double first = a.visit(far, "far", 1);
        double second = a.visit(far, "far", 2);
        assertTrue(second < first, "a revisited bin pays less");
        double later = a.visit(far, "far", 2000);
        assertTrue(later > second, "a bin left alone pays again");
        assertEquals(1.0, a.count("never", 5) + 1.0);
    }

    // --- Curiosity yields (vault spec CUR-01) ------------------------------------------
    /** An observation at {@code cycle}; the yields read only whether it starts an episode. */
    private static Observation obs(long cycle, boolean episodeStart) {
        return new Observation(Observation.toIdea(Traj.copy(0), cycle, 0, episodeStart, false));
    }

    private static final double[] B = new double[9];

    @Test
    void yieldsByNameAndNoneIsCuriosityAsBefore() {
        CuriosityYield none = Yields.byName("none");
        assertEquals(1.0, none.recordCycleAndGetYield(obs(0, true), "A", B, null));
        assertEquals(1.0, none.recordCycleAndGetYield(obs(1, false), "B", B, "h"));
        for (String bad : new String[]{"count:0.5", "count:", "lp:x", "lp:Infinity", "none:5", "rnd"}) {
            assertThrows(IllegalArgumentException.class, () -> Yields.byName(bad), bad);
        }
        assertThrows(IllegalArgumentException.class, () -> new Config().withCuriosity("counts"));
        assertEquals("lp:500", new Config().withCuriosity("lp:500").curiosityYield);
    }

    /**
     * count pays 1 / sqrt(entries into the bin): crossing a bin takes ~25 cycles, so counting cycles
     * would make a bin never seen before look familiar on its first crossing. Entries never decay.
     */
    @Test
    void countPaysEntriesIntoABinNotCyclesSpentInIt() {
        CuriosityYield c = Yields.byName("count:1");     // W = 1: y is this cycle's signal itself
        assertEquals(1.0, c.recordCycleAndGetYield(obs(0, true), "A", B, null));
        assertEquals(1.0, c.recordCycleAndGetYield(obs(1, false), "A", B, "h"), "staying is not entering");
        assertEquals(1.0, c.recordCycleAndGetYield(obs(2, false), "B", B, "h"));
        assertEquals(1 / Math.sqrt(2), c.recordCycleAndGetYield(obs(3, false), "A", B, "h"), 1e-12);
        c.recordCycleAndGetYield(obs(4, false), "B", B, "h");
        assertEquals(1 / Math.sqrt(3), c.recordCycleAndGetYield(obs(5, false), "A", B, "h"), 1e-12);
        assertEquals(0.5, c.recordCycleAndGetYield(obs(6, true), "A", B, null), 1e-12, "a reset into A enters it");
        for (long t = 7; t < 20007; t++) {
            c.recordCycleAndGetYield(obs(t, false), "C", B, "h");
        }
        assertEquals(1 / Math.sqrt(5), c.recordCycleAndGetYield(obs(20007, false), "A", B, "h"), 1e-12,
                "20000 cycles away: still remembered");

        CuriosityYield m = Yields.byName("count:4");
        double y = m.recordCycleAndGetYield(obs(0, true), "A", B, null);
        assertEquals(1.0, y, "starts at 1: nothing is known");
        for (int t = 1; t <= 6; t++) {                      // A entered 4 times in all
            y = m.recordCycleAndGetYield(obs(t, false), t % 2 == 0 ? "A" : "B", B, "h");
        }
        double before = y;
        y = m.recordCycleAndGetYield(obs(7, false), "A", B, "h");          // x = 1/sqrt(4) while it stays
        assertEquals(before + (0.5 - before) / 4, y, 1e-12, "a running mean over W = 4 cycles");
        for (int t = 8; t < 200; t++) {
            y = m.recordCycleAndGetYield(obs(t, false), "A", B, "h");
        }
        assertEquals(0.5, y, 1e-9);
    }

    /** lp, W = 1, from bin S with habit h: the y of each of n cycles moving b by step(t). */
    private static double[] lpRun(CuriosityYield lp, int n, java.util.function.IntFunction<double[]> step) {
        double[] b = new double[9];
        lp.recordCycleAndGetYield(obs(0, true), "S", b.clone(), null);
        double[] ys = new double[n + 1];
        for (int t = 1; t <= n; t++) {
            double[] d = step.apply(t);
            for (int i = 0; i < 9; i++) {
                b[i] += d[i];
            }
            ys[t] = lp.recordCycleAndGetYield(obs(t, false), "S", b.clone(), "h");
        }
        return ys;
    }

    /**
     * lp is high while a bin's effects are being learned and 0 once the error stops falling --
     * whether because the effect is learned or because it cannot be (noise: the "noisy TV" that
     * prediction-error curiosity gets stuck on).
     */
    @Test
    void learningProgressFallsWhenLearnedAndStaysLowOnNoise() {
        int k = Yields.LP_HISTORY;
        double[] same = {0.04, 0, 0, 0, 0, 0, 0, 0, 0};
        double[] ys = lpRun(Yields.byName("lp:1"), 3 * k, t -> same);
        for (int t = 1; t < 2 * k; t++) {
            assertEquals(1.0, ys[t], "fewer than 2K errors: not judged yet, worth going to");
        }
        assertEquals(0.04 / (0.04 / k + Yields.LP_FLOOR) / k, ys[2 * k], 1e-9, "the first miss, gone");
        for (int t = 2 * k + 1; t <= 3 * k; t++) {
            assertEquals(0.0, ys[t], 1e-9, "learned: errors are rounding noise, under the floor");
        }

        Random rng = new Random(1);
        double[] noisy = lpRun(Yields.byName("lp:1"), 2000, t -> {
            double[] d = new double[9];
            for (int i = 0; i < 9; i++) {
                d[i] = rng.nextGaussian();
            }
            return d;
        });
        double mean = 0;
        for (int t = 1001; t <= 2000; t++) {
            mean += noisy[t] / 1000;
        }
        assertTrue(mean < 0.1, "pure noise is no progress: " + mean);

        double[] other = {0, 0.04, 0, 0, 0, 0, 0, 0, 0};
        double[] changed = lpRun(Yields.byName("lp:1"), 200, t -> t <= 100 ? same : other);
        assertEquals(0.0, changed[100], 1e-9);
        double after = 0;
        for (int t = 101 + 2 * k; t <= 200; t++) {
            after += changed[t];
        }
        assertTrue(after > 0, "an effect that changed is being learned again");
    }

    @Test
    void learningProgressIgnoresResetsAndCyclesWithNoHabit() {
        CuriosityYield lp = Yields.byName("lp:1");
        double[] same = {0.04, 0, 0, 0, 0, 0, 0, 0, 0};
        double[] ys = lpRun(lp, 3 * Yields.LP_HISTORY, t -> same);
        double learned = ys[ys.length - 1];
        assertEquals(0.0, learned, 1e-9);
        double[] jump = new double[9];
        jump[2] = 50;
        assertEquals(learned, lp.recordCycleAndGetYield(obs(100, true), "S", jump.clone(), "h"), "a reset is no effect");
        jump[2] = 90;
        assertEquals(learned, lp.recordCycleAndGetYield(obs(101, false), "S", jump.clone(), null), "nor is idling");
    }

    @Test
    void archiveAdmitsOnlyNovelPointsOnceSeeded() {
        NoveltyArchive a = new NoveltyArchive(2, 1.0, 100, 1.0);
        a.visit(new double[]{0}, "a", 0);
        a.visit(new double[]{0}, "a", 1);      // seeding: the first k always enter
        a.visit(new double[]{0.1}, "b", 2);    // too close
        assertEquals(2, a.size());
        a.visit(new double[]{5}, "c", 3);
        assertEquals(3, a.size());
    }

    @Test
    void fullArchiveReplacesItsOldest() {
        NoveltyArchive a = new NoveltyArchive(1, 0.5, 2, 1.0);
        a.visit(new double[]{0}, "a", 0);
        a.visit(new double[]{10}, "b", 1);
        a.visit(new double[]{20}, "c", 2);     // replaces {0}
        assertEquals(2, a.size());
        assertEquals(10.0, a.sparseness(new double[]{0}), 1e-12);
    }

    // --- credit -------------------------------------------------------------------
    @Test
    void creditReadsPerExecutionOrSummedAndFallsBackToTotal() {
        CreditTable t = new CreditTable();
        t.add("h", "reach|s1", new double[]{1, 0, 0, 0, 0}, 1.0, true);
        t.add("h", "reach|s1", new double[]{3, 0, 0, 0, 0}, 1.0, true);
        t.add("h", "reach|s2", new double[]{0, 2, 0, 0, 0}, 0.5, false);
        CreditSnapshot s = t.snapshot("h");
        assertArrayEquals(new double[]{2, 0, 0, 0, 0}, s.value("reach|s1", CreditSnapshot.Read.MEAN));
        assertArrayEquals(new double[]{4, 0, 0, 0, 0}, s.value("reach|s1", CreditSnapshot.Read.SUM));
        assertArrayEquals(new double[]{2, 0.5, 0, 0, 0}, s.value("grasp|s9", CreditSnapshot.Read.MEAN));
        assertEquals(2, s.executions());
        assertEquals(List.of("h"), new ArrayList<>(t.drainDirty()));
        assertTrue(t.drainDirty().isEmpty());
        assertArrayEquals(new double[Drives.N], CreditSnapshot.EMPTY.value("x", CreditSnapshot.Read.MEAN));
    }

    @Test
    void snapshotsDoNotChangeWhenTheTableDoes() {
        CreditTable t = new CreditTable();
        t.add("h", "c", new double[]{1, 0, 0, 0, 0}, 1.0, true);
        CreditSnapshot s = t.snapshot("h");
        t.add("h", "c", new double[]{5, 0, 0, 0, 0}, 1.0, false);
        assertEquals(1.0, s.value("c", CreditSnapshot.Read.SUM)[0]);
    }

    // --- execution buffer ---------------------------------------------------------------
    @Test
    void executionBufferServesWhatIsNewAndRefusesGaps() {
        ExecutionBuffer b = new ExecutionBuffer(3);
        b.addGoalMark("reach", 1, "task", 5, 0);
        long seen = b.nextSeq();
        b.addStep("h", 1, 0, 1, List.of(), 5, 7, "done", "reach", 1, "c", 0);
        assertEquals(1, b.since(seen).size());
        b.addGoalMark("grasp", 2, "task", 8, 0);
        b.addGoalMark("transport", 3, "task", 9, 0);
        assertThrows(IllegalStateException.class, () -> b.since(0));
    }

    // --- selection ---------------------------------------------------------------
    @Test
    void selectorsReturnNullToKeepThePlanInExecution() {
        Candidate a = new Candidate(new Idea("a"), 0.2, 1, 0.0);
        Candidate b = new Candidate(new Idea("b"), 0.5, 1, 0.0);
        List<Candidate> pool = List.of(a, b);
        Random rng = new Random(0);
        assertSame(b, Selectors.GREEDY.select(pool, null, rng));
        assertSame(b, Selectors.GREEDY.select(pool, a, rng), "a strictly better habit preempts");
        assertNull(Selectors.GREEDY.select(pool, b, rng), "the best one running is kept");
        assertNull(Selectors.RANDOM.select(pool, a, rng), "C6 never preempts");
        assertTrue(pool.contains(Selectors.RANDOM.select(pool, null, rng)));
    }

    @Test
    void anExecutionIsOneSampleOnceItsCreditStopsArriving() {
        CreditTable t = new CreditTable();
        t.add("a", "ctx", new double[]{1, 0, 0, 0, 0}, 1.0, true);
        t.add("a", "ctx", new double[]{1, 0, 0, 0, 0}, 0.5, false);   // later credit, same execution
        assertEquals(0, t.snapshot("a").samples(), "still receiving credit: not a sample yet");
        t.add("a", "ctx", new double[]{2, 0, 0, 0, 0}, 1.0, true);    // runs again: 1.5 is closed
        assertEquals(1, t.snapshot("a").samples());
        t.closeExecutions();                                        // episode ends: 2.0 is closed
        CreditSnapshot s = t.snapshot("a");
        assertEquals(2, s.samples());
        // samples 1.5 and 2.0: sample variance 0.125, population variance 0.0625
        double[] w = {1, 0, 0, 0, 0};
        assertEquals(Math.sqrt(0.125), s.spread(0.0, w, 0.0), 1e-12, "no prior: its own");
        assertEquals(Math.sqrt((2 * 0.04 + 0.125) / 3), s.spread(0.2, w, 2.0), 1e-12,
                "two pseudo-executions of the reference, one degree of freedom of its own");
        assertEquals(0.25, CreditSnapshot.reference(List.of(s), w), 1e-12, "one habit: its own");
        assertEquals(0.0, CreditSnapshot.reference(List.of(s), new double[]{0, 1, 1, 1, 0}), 1e-12);
        CreditTable u = new CreditTable();
        u.add("b", "ctx", new double[]{3, 0, 0, 0, 0}, 1.0, true);
        u.closeExecutions();
        // a at 1.75 +- 0.25, b at 3 once: mixture variance ((1.75-2.375)^2 + (3-2.375)^2) / 2 + 0.0625 / 2
        assertEquals(Math.sqrt(0.390625 + 0.03125),
                CreditSnapshot.reference(List.of(s, u.snapshot("b")), w), 1e-12);
        assertEquals(0.5, u.snapshot("b").spread(0.5, w, 2.0), 1e-12, "run once: the reference");
        assertEquals(2, s.count("ctx"));
        assertEquals(0, s.count("elsewhere"), "no record here: never ran here, whatever ran elsewhere");
    }

    @Test
    void selectionByNameAndC6StaysRandom() {
        Candidate a = new Candidate(new Idea("a"), -0.1, 1, 0.1);
        Candidate b = new Candidate(new Idea("b"), 0.0, 50, 0.1);
        assertSame(a, Selectors.byName("ucb").select(List.of(a, b), null, new Random(0)));
        assertSame(b, Selectors.byName("ucb:0").select(List.of(a, b), null, new Random(0)),
                "c = 0 is greedy");
        assertSame(Selectors.GREEDY, Selectors.byName("greedy"));
        assertSame(Selectors.RANDOM, Selectors.byName("random"));
        assertTrue(Selectors.byName("thompson") != Selectors.byName("thompson"), "one per mind");
        for (String bad : new String[]{"UCB", "ucb:", "ucb:-1", "ucb:x", "softmax"}) {
            assertThrows(IllegalArgumentException.class, () -> Selectors.byName(bad), bad);
        }
        assertEquals("thompson", Config.forCondition("C0").withSelection("thompson").selection);
        assertEquals("random", Config.forCondition("C6").selection);
        assertThrows(IllegalArgumentException.class,
                () -> Config.forCondition("C6").withSelection("ucb"));
        assertThrows(IllegalArgumentException.class,
                () -> Config.forCondition("C0").withSelection("nope"));
    }

    @Test
    void ucbRetriesAHabitWithOneUnluckyResult() {
        Candidate unlucky = new Candidate(new Idea("a"), -0.1, 1, 0.1);
        Candidate tried = new Candidate(new Idea("b"), 0.0, 50, 0.1);
        Candidate untried = new Candidate(new Idea("c"), -5.0, 0, 0.1);
        Random rng = new Random(0);
        assertSame(tried, Selectors.GREEDY.select(List.of(unlucky, tried), null, rng));
        assertSame(unlucky, Selectors.ucb(1.0).select(List.of(unlucky, tried), null, rng));
        assertSame(untried, Selectors.ucb(1.0).select(List.of(unlucky, tried, untried), null, rng),
                "never executed comes first");
    }

    @Test
    void thompsonDrawsOncePerDecision() {
        List<Candidate> pool = new ArrayList<>();
        for (int i = 0; i < 14; i++) {
            pool.add(new Candidate(new Idea("h" + i), 0.0, 1, 1.0));
        }
        Selector ts = Selectors.thompson();
        Random rng = new Random(3);
        Candidate first = ts.select(pool, null, rng);
        for (int i = 0; i < 50; i++) {
            assertNull(ts.select(pool, first, rng), "held draws: no preemption while scores stay");
        }
        List<String> a = new ArrayList<>();
        List<String> b = new ArrayList<>();
        Selector s1 = Selectors.thompson();
        Selector s2 = Selectors.thompson();
        Random r1 = new Random(9);
        Random r2 = new Random(9);
        for (int i = 0; i < 20; i++) {
            a.add(HabitIdeas.id(s1.select(pool, null, r1).habit()));
            b.add(HabitIdeas.id(s2.select(pool, null, r2).habit()));
        }
        assertEquals(a, b, "a seed reproduces the draws");
        assertTrue(new java.util.HashSet<>(a).size() > 3, "equal scores: the choice varies");
    }

    // --- the Task level (vault spec CRE-01) ---------------------------------------------
    private static double taskLevel(Observation observation, double stageWeight) {
        int stage = TaskStages.infer(observation);
        return TaskStages.taskLevel(stage, TaskStages.targetDistance(stage, observation), 0.5,
                stageWeight);
    }

    /** At stage weight 0 the level is the Task before CRE-01, to the bit; done is 0 at any weight. */
    @Test
    void taskLevelAtStageWeightZeroIsTheDistanceAlone() {
        for (int stage = 0; stage < TaskStages.DONE; stage++) {
            for (double distance : new double[]{0.0, 0.013, 0.05, 0.3, 0.5, 0.9}) {
                assertEquals(Math.min(1.0, distance / 0.5),
                        TaskStages.taskLevel(stage, distance, 0.5, 0.0), 0.0);
                if (stage + 1 < TaskStages.DONE) {
                    assertEquals(0.2, TaskStages.taskLevel(stage, distance, 0.5, 1.0)
                            - TaskStages.taskLevel(stage + 1, distance, 0.5, 1.0), 1e-12,
                            "at weight 1 a stage is worth 1 / (4 + 1)");
                }
            }
        }
        assertEquals(0.0, TaskStages.taskLevel(TaskStages.DONE, 0.3, 0.5, 0.0));
        assertEquals(0.0, TaskStages.taskLevel(TaskStages.DONE, 0.3, 0.5, 1.0));
    }

    /**
     * On the expert trajectory, at stage weight 1, no stage advance raises the Task: entering a stage
     * costs at most its distance term, 1, and gains a stage, 1. At weight 0 the grasp does raise it --
     * from the hand at the cube to the cube far from the pad -- which is why Credit zeroes the jump
     * there.
     */
    @Test
    void onTheExpertTrajectoryNoStageAdvanceRaisesTheTask() {
        int advances = 0;
        boolean anAdvanceRaisedItAtWeightZero = false;
        for (int i = 1; i < Traj.json().size(); i++) {
            int stageBefore = TaskStages.infer(Traj.obs(i - 1));
            int stageNow = TaskStages.infer(Traj.obs(i));
            if (stageNow > stageBefore) {
                advances++;
                assertTrue(taskLevel(Traj.obs(i), 1.0) <= taskLevel(Traj.obs(i - 1), 1.0),
                        "advance to " + TaskStages.name(stageNow) + " at observation " + i);
                anAdvanceRaisedItAtWeightZero |=
                        taskLevel(Traj.obs(i), 0.0) > taskLevel(Traj.obs(i - 1), 0.0);
            }
        }
        assertTrue(advances >= 4, "reach, grasp, transport and release seen: " + advances);
        assertTrue(anAdvanceRaisedItAtWeightZero);
        assertTrue(taskLevel(Traj.obs(0), 1.0) > 0.9, "the start is nearly all the way back");
        assertEquals(0.0, taskLevel(Traj.obs(Traj.json().size() - 1), 1.0), "done");
    }

    /**
     * Letting the cube go mid-transport (expert observation 520: held 0.34 m from the pad, 0.24 m up)
     * puts the Task back a stage. At weight 1 it rises; at weight 0 it falls, to the hand-to-cube
     * distance, and the drop looked like progress -- the reason that jump was zeroed.
     */
    @Test
    void lettingTheCubeGoMidTransportRaisesTheTask() {
        Observation held = Traj.obs(520);
        assertEquals(2, TaskStages.infer(held), "transport");
        JsonObject letGo = Traj.copy(520);
        JsonObject gripper = letGo.getAsJsonObject("innerSense").getAsJsonObject("gripper");
        gripper.addProperty("isHolding", false);
        gripper.addProperty("commanded_open", true);
        Idea letGoIdea = Observation.toIdea(letGo, 521, 0, false, false);
        Observation.setCarry(letGoIdea, true, false, 0);
        Observation dropped = new Observation(letGoIdea);
        assertEquals(1, TaskStages.infer(dropped), "back to grasp: the hand is still at the cube");
        assertTrue(taskLevel(dropped, 1.0) - taskLevel(held, 1.0) > 0.05);
        assertTrue(taskLevel(dropped, 0.0) < taskLevel(held, 0.0));
    }

    // --- borrowed credit (vault spec CRE-01) --------------------------------------------
    /**
     * The middle context is read back from the state key's holding flag. If Characterization.key
     * changed its format, the middle would silently become the whole context, no context would hold
     * the cube, and borrowing would stop without a word: this pins the two together.
     */
    @Test
    void middleContextIsTheGoalAndWhetherTheHandHoldsTheCube() {
        Observation holding = Traj.obs(400);
        Observation notHolding = Traj.obs(0);
        assertTrue(holding.holding());
        String carrying = CreditTable.context("transport", Characterization.key(holding));
        String reaching = CreditTable.context("reach", Characterization.key(notHolding));
        assertEquals("transport|h1", CreditTable.middleContext(carrying));
        assertEquals("reach|h0", CreditTable.middleContext(reaching));
        assertEquals("ctx", CreditTable.middleContext("ctx"), "a hand-made context is its own");
        assertTrue(CreditTable.holdsTheCube(carrying));
        assertFalse(CreditTable.holdsTheCube(reaching));
        assertFalse(CreditTable.holdsTheCube("ctx"), "no flag: holds nothing");
    }

    /**
     * Each middle cell is the sum of the context cells under it, kept as the credit arrives; the
     * table's state carries them through a checkpoint as they are.
     */
    @Test
    void middleCellsAddUpTheirContextsAndSurviveACheckpoint() {
        Random rng = new Random(5);
        CreditTable t = new CreditTable();
        String[] goals = {"reach", "transport"};
        for (int i = 0; i < 2000; i++) {
            String context = CreditTable.context(goals[rng.nextInt(2)],
                    "e" + rng.nextInt(4) + ",0,0c0,0,0h" + rng.nextInt(2) + "k0d0");
            double[] delta = {rng.nextGaussian(), rng.nextGaussian(), 0, rng.nextGaussian(), 0};
            t.add("h" + rng.nextInt(3), context, delta, rng.nextDouble(), rng.nextBoolean());
        }
        t.closeExecutions();
        JsonObject state = t.state();
        for (Map.Entry<String, JsonElement> row : state.getAsJsonObject("rows").entrySet()) {
            JsonObject contexts = row.getValue().getAsJsonObject().getAsJsonObject("contexts");
            JsonObject middles = row.getValue().getAsJsonObject().getAsJsonObject("middles");
            Map<String, double[]> summed = new java.util.HashMap<>();
            Map<String, Long> counted = new java.util.HashMap<>();
            for (Map.Entry<String, JsonElement> cell : contexts.entrySet()) {
                String middle = CreditTable.middleContext(cell.getKey());
                double[] sum = summed.computeIfAbsent(middle, k -> new double[Drives.N]);
                JsonObject c = cell.getValue().getAsJsonObject();
                for (int d = 0; d < 4; d++) {
                    sum[d] += c.getAsJsonArray("sum").get(d).getAsDouble();
                }
                counted.merge(middle, c.get("count").getAsLong(), Long::sum);
            }
            assertEquals(summed.keySet(), middles.keySet(), row.getKey());
            for (String middle : summed.keySet()) {
                JsonObject m = middles.getAsJsonObject(middle);
                assertEquals(counted.get(middle), m.get("count").getAsLong());
                for (int d = 0; d < 4; d++) {
                    assertEquals(summed.get(middle)[d], m.getAsJsonArray("sum").get(d).getAsDouble(),
                            1e-9, row.getKey() + " " + middle);
                }
            }
        }
        CreditTable restored = new CreditTable();
        restored.restore(state);
        assertEquals(state, restored.state());
    }

    /** One habit's record: twice with the cube in the hand (0.5 and -0.1), once without (-0.6). */
    private static CreditSnapshot carriedTwiceReachedOnce() {
        CreditTable t = new CreditTable();
        t.add("h", "transport|e1c1h1k0d0", new double[]{0.5, 0, 0, 0, 0}, 1.0, true);
        t.add("h", "transport|e2c2h1k0d0", new double[]{-0.1, 0, 0, 0, 0}, 1.0, true);
        t.add("h", "transport|e9c9h0k0d0", new double[]{-0.6, 0, 0, 0, 0}, 1.0, true);
        t.closeExecutions();
        return t.snapshot("h");
    }

    /**
     * The borrowed value, with the cube in the hand: a context's mean shrunk toward the middle's by
     * n0 pseudo-executions; the middle's mean where the context has none; the total where the middle
     * has none either; and at n0 = 0, or for a habit never run, the rule before CRE-01.
     */
    @Test
    void borrowedValueShrinksTowardTheMiddleThenTheTotal() {
        CreditSnapshot s = carriedTwiceReachedOnce();
        var mean = CreditSnapshot.Read.MEAN;
        double total = (0.5 - 0.1 - 0.6) / 3;
        assertEquals((0.5 + 2 * 0.2) / (1 + 2), s.value("transport|e1c1h1k0d0", mean, 2.0)[0], 1e-12,
                "its own mean, shrunk toward transport|h1's 0.2");
        assertEquals(0.2, s.value("transport|e5c5h1k0d0", mean, 2.0)[0], 1e-12,
                "none here: the middle");
        assertEquals(total, s.value("release|e1c1h1k0d0", mean, 2.0)[0], 1e-12,
                "no middle: the total");
        assertEquals(total, s.value("transport|e5c5h1k0d0", mean, 0.0)[0], 1e-12, "n0 = 0: as before");
        assertArrayEquals(s.value("transport|e1c1h1k0d0", mean),
                s.value("transport|e1c1h1k0d0", mean, 0.0));
        assertEquals(2.0, s.priorCount("transport|e5c5h1k0d0", 2.0));
        assertEquals(0.0, s.priorCount("transport|e5c5h1k0d0", 0.0));
        assertArrayEquals(new double[Drives.N], CreditSnapshot.EMPTY.value("transport|e1c1h1k0d0", mean, 2.0));
        assertEquals(0.0, CreditSnapshot.EMPTY.priorCount("transport|e1c1h1k0d0", 2.0),
                "never run: still untried");
        assertThrows(IllegalArgumentException.class,
                () -> s.value("transport|e1c1h1k0d0", CreditSnapshot.Read.SUM, 2.0));
    }

    /**
     * Without the cube in the hand nothing is borrowed (spec CRE-01, amended 2026-10-28): the value
     * is the context's own mean, else the total, and the habit not yet run there counts as untried,
     * as before CRE-01. Borrowing there too ended UCB's draw among such habits, the agent's
     * exploration, and 7 of 9 P1 seeds never reached a first success.
     */
    @Test
    void aContextWithoutTheCubeBorrowsNothing() {
        CreditSnapshot s = carriedTwiceReachedOnce();
        var mean = CreditSnapshot.Read.MEAN;
        assertEquals((0.5 - 0.1 - 0.6) / 3, s.value("transport|e5c5h0k0d0", mean, 2.0)[0], 1e-12,
                "none here: the total, not transport|h0's -0.6");
        for (String context : List.of("transport|e9c9h0k0d0", "transport|e5c5h0k0d0", "ctx")) {
            assertArrayEquals(s.value(context, mean), s.value(context, mean, 2.0), context);
            assertEquals(0.0, s.priorCount(context, 2.0), context);
        }
    }

    /** UCB with a prior: a context never visited gives no bonus; n is executions plus priorCount. */
    @Test
    void ucbAddsThePriorCountAndGivesNoBonusInANewContext() {
        Candidate better = new Candidate(new Idea("better"), 0.2, 0, 2.0, 1.0);
        Candidate worse = new Candidate(new Idea("worse"), -0.1, 0, 2.0, 1.0);
        Candidate untried = new Candidate(new Idea("untried"), 0.0, 0, 0.0, 1.0);
        Random rng = new Random(1);
        assertSame(better, Selectors.ucb(1.0).select(List.of(worse, better), null, rng));
        assertSame(untried, Selectors.ucb(1.0).select(List.of(worse, better, untried), null, rng));
        // visited 10 times by "worse": "better", with only its prior here, gets the larger bonus
        Candidate worseHere = new Candidate(new Idea("worse"), 0.25, 10, 2.0, 1.0);
        assertSame(better, Selectors.ucb(1.0).select(List.of(worseHere, better), null, rng),
                "0.2 + sqrt(2 ln 10 / 2) beats 0.25 + sqrt(2 ln 10 / 12)");
    }

    /** Settings that mean nothing are refused when a mind starts. */
    @Test
    void aMindRefusesBorrowingWithSummedCreditAndNegativeWeights() {
        Config summed = new Config();
        summed.creditRead = CreditSnapshot.Read.SUM;
        assertThrows(IllegalArgumentException.class,
                () -> new AgentMind(summed, new FakeEnvironment(5), 1));
        summed.contextPriorWeight = 0.0;
        new AgentMind(summed, new FakeEnvironment(5), 1);
        Config negative = new Config();
        negative.taskStageWeight = -1.0;
        assertThrows(IllegalArgumentException.class, negative::validate);
        negative.taskStageWeight = 1.0;
        negative.contextPriorWeight = Double.NaN;
        assertThrows(IllegalArgumentException.class, negative::validate);
    }
}
