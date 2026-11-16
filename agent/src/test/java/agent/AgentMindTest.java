package agent;

import agent.credit.CreditSnapshot;
import agent.habit.HabitIdeas;
import agent.memory.ExecutionBuffer;
import br.unicamp.cst.representation.idea.Idea;
import com.google.gson.JsonObject;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

import java.util.ArrayList;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

/** The whole mind, closed-loop, against the kinematic stand-in for the bridge. */
class AgentMindTest {

    private static List<String> habitsRun(FakeEnvironment env) {
        List<String> out = new ArrayList<>();
        for (JsonObject a : env.annotations) {
            out.add(a.get("habit_id").getAsString());
        }
        return out;
    }

    private static FakeEnvironment run(Config cfg, int seed, int episodes, int stepLimit) {
        FakeEnvironment env = new FakeEnvironment(stepLimit);
        AgentMind m = new AgentMind(cfg, env, seed);
        for (int e = 0; e < episodes; e++) {
            m.runEpisode(seed, e);
        }
        return env;
    }

    @Test
    void oneSimulationStepPerCycleAndNoneOnTheTerminalObservation() {
        FakeEnvironment env = new FakeEnvironment(60);
        AgentMind m = new AgentMind(Config.forCondition("C0"), env, 3);
        for (int e = 0; e < 3; e++) {
            AgentMind.EpisodeResult r = m.runEpisode(3, e);
            assertEquals(60, r.steps());
        }
        assertEquals(3, env.resets);
        assertEquals(180, env.records.size());
        // reset + 60 steps per episode, each reply one cycle: 61 cycles numbered 0..182
        assertEquals(182, m.link.cycle());
    }

    @Test
    void aSeedReproducesTheRunExactly() {
        List<String> a = habitsRun(run(Config.forCondition("C0"), 11, 3, 80));
        List<String> b = habitsRun(run(Config.forCondition("C0"), 11, 3, 80));
        List<String> c = habitsRun(run(Config.forCondition("C0"), 12, 3, 80));
        assertEquals(a, b);
        assertNotEquals(a, c);
    }

    @Test
    void creditReachesThePoolAndStepsDoNotOverlap() {
        FakeEnvironment env = new FakeEnvironment(100);
        AgentMind m = new AgentMind(Config.forCondition("C0"), env, 5);
        for (int e = 0; e < 4; e++) {
            m.runEpisode(5, e);
        }
        int credited = 0;
        for (Idea h : m.learner.habits().values()) {
            if (HabitIdeas.credit(h).executions() > 0) {
                credited++;
            }
        }
        assertTrue(credited >= 3, "several habits ran and were credited, got " + credited);

        long lastEnd = -1;
        int steps = 0;
        for (ExecutionBuffer.Entry e : ((ExecutionBuffer) m.executionMO.getI()).since(0)) {
            if (e instanceof ExecutionBuffer.Step s) {
                assertTrue(s.startCycle() >= lastEnd, "step " + s + " overlaps the previous one");
                assertTrue(s.endCycle() > s.startCycle());
                lastEnd = s.endCycle();
                steps++;
            }
        }
        assertTrue(steps > 100);
        // Primitives complete in one tick here, so the arm is never left idle between habits.
        long idle = env.annotations.stream()
                .filter(a -> a.get("habit_id").getAsString().equals("idle")).count();
        assertEquals(0, idle);
    }

    @Test
    void theRandomBaselineLearnsNothing() {
        FakeEnvironment env = new FakeEnvironment(100);
        AgentMind m = new AgentMind(Config.forCondition("C6"), env, 5);
        for (int e = 0; e < 2; e++) {
            m.runEpisode(5, e);
        }
        for (Idea h : m.learner.habits().values()) {
            assertEquals(CreditSnapshot.EMPTY, HabitIdeas.credit(h));
        }
        assertTrue(habitsRun(env).stream().distinct().count() > 5);
    }

    @ParameterizedTest
    @ValueSource(strings = {"C0", "C1", "C2", "C3", "C4", "C5", "C6"})
    void everyConditionRunsClosedLoop(String condition) {
        FakeEnvironment env = run(Config.forCondition(condition), 2, 2, 50);
        assertEquals(100, env.records.size());
        JsonObject last = env.annotations.get(env.annotations.size() - 1);
        assertEquals(14, last.getAsJsonObject("repertoire").get("size").getAsInt());
        assertTrue(last.has("drives") && last.has("goal"));
    }

    /**
     * UCB and Thompson in the closed loop. The spread check is the silent failure: at spread 0 both
     * quietly rank by score alone and lock in like GREEDY, with nothing erroring.
     */
    @ParameterizedTest
    @ValueSource(strings = {"ucb", "thompson"})
    void exploringSelectorsTryEveryHabitAndReproducePerSeed(String name) {
        java.util.function.Supplier<Config> cfg = () -> Config.forCondition("C0").withSelection(name);
        FakeEnvironment env = new FakeEnvironment(150);
        AgentMind m = new AgentMind(cfg.get(), env, 4);
        for (int e = 0; e < 3; e++) {
            m.runEpisode(4, e);
        }
        assertEquals(14, new java.util.HashSet<>(habitsRun(env)).size(), "every habit tried");
        List<CreditSnapshot> credit = new ArrayList<>();
        for (Idea h : m.learner.habits().values()) {
            credit.add(HabitIdeas.credit(h));
        }
        assertTrue(CreditSnapshot.reference(credit, new double[]{1, 1, 1, 1, 0}) > 0, "spread estimated");
        JsonObject last = env.annotations.get(env.annotations.size() - 1);
        assertEquals(name, last.get("selection").getAsString(), "the log says which selector ran");
        assertTrue(last.get("spread").getAsDouble() > 0, "and the spread it used");
        assertEquals(habitsRun(env), habitsRun(run(cfg.get(), 4, 3, 150)));
    }

    /**
     * The yields closed-loop. The fake world is small, so a count or lp with a short window falls
     * within a few episodes; none stays 1, Curiosity as cap4 wrote it. The log says which ran.
     */
    @ParameterizedTest
    @ValueSource(strings = {"none", "count:200", "lp:200"})
    void curiosityYieldsRunClosedLoopAndAreLogged(String name) {
        FakeEnvironment env = run(Config.forCondition("C0").withSelection("ucb").withCuriosity(name),
                3, 4, 150);
        double low = 1.0;
        for (JsonObject a : env.annotations) {
            double y = a.get("yield").getAsDouble();
            assertTrue(y >= 0.0 && y <= 1.0, "y in [0, 1]: " + y);
            low = Math.min(low, y);
            assertEquals(name, a.get("curiosity").getAsString());
        }
        if (name.equals("none")) {
            assertEquals(1.0, low);
        } else {
            assertTrue(low < 0.9, name + " fell to " + low);
        }
    }

    /**
     * The choice of every plan, logged with each of its steps, from a fresh UCB 0.1 mind that starts
     * each episode over the cube, so it chooses both with the hand empty and with the cube held.
     */
    private static List<JsonObject> choices(double contextPriorWeight) {
        Config config = Config.forCondition("C4").withSelection("ucb:0.1").withCuriosity("lp");
        config.contextPriorWeight = contextPriorWeight;
        FakeEnvironment env = FakeEnvironment.startingOverTheCube(150);
        AgentMind mind = new AgentMind(config, env, 6);
        for (int episode = 0; episode < 4; episode++) {
            mind.runEpisode(6, episode);
        }
        List<JsonObject> out = new ArrayList<>();
        long lastPlan = -1;
        for (JsonObject a : env.annotations) {
            if (!a.has("plan")) {
                continue;
            }
            assertTrue(a.has("choice"), "a running plan without its choice: " + a);
            if (a.get("plan").getAsLong() != lastPlan) {
                lastPlan = a.get("plan").getAsLong();
                out.add(a.getAsJsonObject("choice"));
            }
        }
        return out;
    }

    /**
     * The log says what was known when each plan was chosen (CRE-01's measure of UCB's forced draw).
     * Without borrowing, a mind's first choice has all 14 habits untried, and whenever some are, UCB
     * starts one of them, a draw. Borrowing happens only with the cube in the hand (spec amended
     * 2026-10-28): a choice that borrowed (priorCount n0) was made holding it, where a habit counts as
     * tried once it ran anywhere, so it was no draw; with the hand empty the draws go on.
     */
    @Test
    void theLogSaysWhatWasKnownWhenEachPlanWasChosen() {
        List<JsonObject> before = choices(0.0);
        assertEquals(14, before.get(0).get("untried").getAsInt());
        assertEquals(14, before.get(0).get("candidates").getAsInt());
        int drawsBefore = 0;
        for (JsonObject c : before) {
            if (c.get("untried").getAsInt() > 0) {
                drawsBefore++;
                assertEquals(0, c.get("executionsHere").getAsLong(), "a draw among the untried");
                assertEquals(0.0, c.get("priorCount").getAsDouble());
            }
        }
        int drawsBorrowing = 0;
        int borrowed = 0;
        for (JsonObject c : choices(2.0)) {
            double priorCount = c.get("priorCount").getAsDouble();
            assertTrue(priorCount == 0.0 || priorCount == 2.0, "n0 or nothing: " + priorCount);
            boolean draw = c.get("untried").getAsInt() > 0;
            drawsBorrowing += draw ? 1 : 0;
            if (priorCount == 2.0) {
                borrowed++;
                assertFalse(draw, "a choice that borrowed was no draw: " + c);
            }
        }
        assertTrue(borrowed >= MIN_BORROWED_CHOICES, "choices that borrowed, holding: " + borrowed);
        assertTrue(drawsBorrowing > 14, "with the hand empty, draws beyond one per habit: "
                + drawsBorrowing + " (" + drawsBefore + " without borrowing)");
    }

    /** The run above holds the cube for this many choices at least, or it says nothing of borrowing. */
    private static final int MIN_BORROWED_CHOICES = 10;

    @Test
    void refinementRaisesEffortsGain() {
        FakeEnvironment env = new FakeEnvironment(30);
        AgentMind m = new AgentMind(Config.forCondition("C0"), env, 1);
        m.runEpisode(1, 0);
        JsonObject before = env.annotations.get(env.annotations.size() - 1);
        assertEquals(0.0, before.getAsJsonObject("drives").get("effort").getAsDouble());
        m.enterRefinement();
        m.runEpisode(1, 1);
        JsonObject after = env.annotations.get(env.annotations.size() - 1);
        assertEquals("refinement", after.get("phase").getAsString());
        assertTrue(after.getAsJsonObject("drives").get("effort").getAsDouble() > 0.0);
    }
}
