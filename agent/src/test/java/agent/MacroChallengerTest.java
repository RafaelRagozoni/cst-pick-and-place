package agent;

import agent.codelets.HabitLearnerCodelet;
import agent.habit.ChallengerSlot;
import agent.habit.Command;
import agent.habit.HabitIdeas;
import agent.memory.ExecutionBuffer;
import agent.memory.Goal;
import agent.motivation.Drives;
import br.unicamp.cst.core.entities.MemoryContainer;
import br.unicamp.cst.core.entities.MemoryObject;
import br.unicamp.cst.core.entities.Mind;
import br.unicamp.cst.representation.idea.Idea;
import org.junit.jupiter.api.Test;

import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * The challenger's slot (vault spec MAC-02) on a HabitLearner fed by hand: one starting point,
 * "grasp|home", whose current macro and challenger are one-step sum macros.
 */
class MacroChallengerTest {

    private static final String START = "grasp|home";
    private static final double DEGREE = Math.toRadians(1.0);

    private final Mind mind = new Mind();
    private final MemoryObject executionMO =
            mind.createMemoryObject("ExecutionBuffer", new ExecutionBuffer(10000));
    private final MemoryObject creditMO = mind.createMemoryObject("CreditMO");
    private long cycle;
    private int episode;

    private static Command turn(int joint, double degrees) {
        return new Command(Command.MOVE, joint, degrees * DEGREE, 0.4, 20.0, 0);
    }

    private ExecutionBuffer buffer() {
        return (ExecutionBuffer) executionMO.getI();
    }

    private HabitLearnerCodelet learner() {
        return learner(configOn());
    }

    private HabitLearnerCodelet learner(Config config) {
        HabitLearnerCodelet learner = new HabitLearnerCodelet(config, mind);
        learner.addInput(creditMO);
        learner.addInput(executionMO);
        learner.addOutput(mind.createMemoryContainer("HabitPoolMC"));
        learner.seed(List.of(
                HabitIdeas.create("move_j0_pos", HabitIdeas.PRIMITIVE, List.of(), List.of(turn(0, 1))),
                HabitIdeas.create("move_j1_pos", HabitIdeas.PRIMITIVE, List.of(), List.of(turn(1, 1))),
                HabitIdeas.create("move_j2_pos", HabitIdeas.PRIMITIVE, List.of(), List.of(turn(2, 1)))));
        return learner;
    }

    /** A stretch of {@code turns} primitive steps of {@code primitive}, ended by the Task goal. */
    private List<HabitLearnerCodelet.MacroEvent> stretchOf(HabitLearnerCodelet learner, String primitive,
                                                          int joint, int turns) {
        episode++;
        for (int i = 0; i < turns; i++) {
            buffer().addStep(primitive, cycle, 0, 1, List.of(turn(joint, 1)), cycle, cycle + 1, "done",
                    "grasp", 1, START, episode);
            cycle++;
        }
        buffer().addGoalMark("grasp", 1, Goal.TASK, cycle, episode);
        learner.notifyCodelet();
        return new ArrayList<>(learner.macroEvents());
    }

    /** One use of {@code macroId}, alone in its episode; the stage is met when {@code completed}. */
    private List<HabitLearnerCodelet.MacroEvent> use(HabitLearnerCodelet learner, String macroId,
                                                    boolean completed) {
        episode++;
        Idea macro = learner.habits().get(macroId);
        buffer().addStep(macroId, cycle, 0, 1, HabitIdeas.commands(macro), cycle, cycle + 5, "done",
                "grasp", 1, START, episode);
        cycle += 5;
        if (completed) {
            buffer().addGoalMark("grasp", 1, Goal.TASK, cycle, episode);
        }
        learner.notifyCodelet();
        return new ArrayList<>(learner.macroEvents());
    }

    /**
     * One use of {@code macroId} that completes the stage, alone in its episode; the next stage
     * (transport) is met later in the same episode when {@code nextStage}, after another plan's step.
     */
    private List<HabitLearnerCodelet.MacroEvent> useThenNext(HabitLearnerCodelet learner, String macroId,
                                                            boolean nextStage) {
        List<HabitLearnerCodelet.MacroEvent> events = new ArrayList<>(use(learner, macroId, true));
        buffer().addStep("move_j2_pos", cycle, 0, 1, List.of(turn(2, 1)), cycle, cycle + 1, "done",
                "transport", 1, "transport|cube", episode);
        cycle++;
        if (nextStage) {
            buffer().addGoalMark("transport", 2, Goal.TASK, cycle, episode);
        }
        learner.notifyCodelet();
        events.addAll(learner.macroEvents());
        return events;
    }

    private static HabitLearnerCodelet.MacroEvent only(List<HabitLearnerCodelet.MacroEvent> events,
                                                       String kind) {
        HabitLearnerCodelet.MacroEvent found = null;
        for (HabitLearnerCodelet.MacroEvent event : events) {
            if (event.kind().equals(kind)) {
                assertNull(found, "one " + kind + " in " + events);
                found = event;
            }
        }
        assertNotNull(found, "no " + kind + " in " + events);
        return found;
    }

    @Test
    void theS2CaseAChallengerThatCompletes8Of10BeatsACurrentThatCompletes0() {
        HabitLearnerCodelet learner = learner();
        String current = only(stretchOf(learner, "move_j0_pos", 0, 3), HabitLearnerCodelet.CREATED)
                .macro();
        String challenger = only(stretchOf(learner, "move_j1_pos", 1, 2), HabitLearnerCodelet.CHALLENGER)
                .macro();
        ChallengerSlot slot = learner.slots().get(START);
        assertEquals(current, slot.currentMacroId);
        assertEquals(challenger, slot.challengerMacroId);

        List<HabitLearnerCodelet.MacroEvent> lastEvents = List.of();
        for (int i = 0; i < 10; i++) {
            use(learner, current, false);                       // "só gira": never grasps
            lastEvents = use(learner, challenger, i >= 2);      // "gira, depois fecha": 8 of 10
        }
        HabitLearnerCodelet.MacroEvent duel = only(lastEvents, HabitLearnerCodelet.DUEL);
        assertEquals(challenger, duel.macro(), "the challenger wins");
        assertEquals(current, duel.retired());
        assertEquals("stage", duel.detail().get("decidedBy").getAsString());
        assertEquals(8, duel.detail().get("challengerCompleted").getAsInt());
        assertEquals(0, duel.detail().get("currentCompleted").getAsInt());
        assertTrue(HabitIdeas.isRetired(learner.habits().get(current)));
        assertFalse(HabitIdeas.isRetired(learner.habits().get(challenger)));
        assertEquals(challenger, slot.currentMacroId);
        assertNull(slot.challengerMacroId);
        assertEquals(1, slot.losers.size());
        assertEquals(ChallengerSlot.COOLDOWN_VISITS, slot.cooldownVisitsLeft);
    }

    @Test
    void anEqualMacroIsDroppedAndOneThatArrivesWithTheSlotTakenWaitsTheNewestWinning() {
        HabitLearnerCodelet learner = learner();
        String current = only(stretchOf(learner, "move_j0_pos", 0, 3), HabitLearnerCodelet.CREATED)
                .macro();
        String challenger = only(stretchOf(learner, "move_j1_pos", 1, 2), HabitLearnerCodelet.CHALLENGER)
                .macro();
        assertEquals(current, only(stretchOf(learner, "move_j0_pos", 0, 3), HabitLearnerCodelet.EXISTS)
                .macro(), "equal to the current one");
        assertEquals(challenger, only(stretchOf(learner, "move_j1_pos", 1, 2),
                HabitLearnerCodelet.EXISTS).macro(), "equal to the challenger");

        HabitLearnerCodelet.MacroEvent waits = only(stretchOf(learner, "move_j2_pos", 2, 2),
                HabitLearnerCodelet.QUEUED);
        assertFalse(waits.detail().get("refreshed").getAsBoolean());
        int firstWait = episode;
        HabitLearnerCodelet.MacroEvent refreshed = only(stretchOf(learner, "move_j2_pos", 2, 2),
                HabitLearnerCodelet.QUEUED);
        assertTrue(refreshed.detail().get("refreshed").getAsBoolean(), "the same one: only its date");
        assertEquals(firstWait, refreshed.detail().get("waitingSince").getAsInt());
        HabitLearnerCodelet.MacroEvent newer = only(stretchOf(learner, "move_j2_pos", 2, 4),
                HabitLearnerCodelet.QUEUED);
        assertEquals(episode - 1, newer.detail().get("replacedWaitingFrom").getAsInt(),
                "the newest replaces the one waiting");
        assertEquals(List.of(turn(2, 4)), learner.slots().get(START).waiting.commands());
        assertEquals(5, learner.habits().size(), "three primitives, the current one, the challenger");
    }

    @Test
    void aLoserIsNotTakenBackAndTheWaitingOneEntersAfterTheCooldown() {
        HabitLearnerCodelet learner = learner();
        String current = only(stretchOf(learner, "move_j0_pos", 0, 3), HabitLearnerCodelet.CREATED)
                .macro();
        String challenger = only(stretchOf(learner, "move_j1_pos", 1, 2), HabitLearnerCodelet.CHALLENGER)
                .macro();
        for (int i = 0; i < 10; i++) {
            use(learner, challenger, false);                    // closed by the next plan's step
            use(learner, current, true);
        }
        assertEquals(challenger, learner.slots().get(START).losers.get(0).macroId);
        HabitLearnerCodelet.MacroEvent again = only(stretchOf(learner, "move_j1_pos", 1, 2),
                HabitLearnerCodelet.EXISTS);
        assertEquals(challenger, again.macro(), "the loser, remembered");
        assertTrue(again.detail().get("loser").getAsBoolean());

        only(stretchOf(learner, "move_j2_pos", 2, 2), HabitLearnerCodelet.QUEUED);   // cooldown
        List<HabitLearnerCodelet.MacroEvent> events = List.of();
        int visits = 0;
        while (learner.slots().get(START).waiting != null) {
            events = use(learner, current, true);
            visits++;
            assertTrue(visits <= ChallengerSlot.COOLDOWN_VISITS, "enters once the cooldown ends");
        }
        assertTrue(only(events, HabitLearnerCodelet.CHALLENGER).detail().get("fromWaiting")
                .getAsBoolean());
    }

    @Test
    void theLoserListKeepsAtMost20TheOldestLeaving() {
        ChallengerSlot slot = new ChallengerSlot("macro_grasp_1");
        ChallengerSlot.Loser pushedOut = null;
        for (int duel = 0; duel <= ChallengerSlot.MAX_LOSERS; duel++) {
            slot.challengerMacroId = "macro_grasp_" + (duel + 2);
            ChallengerSlot.DuelOutcome currentKeeps = new ChallengerSlot.DuelOutcome(false, "stage", 0,
                    10, 10, 10, -1, -1);
            pushedOut = slot.settle(currentKeeps, List.of(turn(1, duel + 1)));
            if (duel < ChallengerSlot.MAX_LOSERS) {
                assertNull(pushedOut);
            }
        }
        assertEquals(ChallengerSlot.MAX_LOSERS, slot.losers.size());
        assertNotNull(pushedOut);
        assertEquals("macro_grasp_2", pushedOut.macroId, "the oldest leaves");
    }

    @Test
    void aTieWithinOneInTenGoesToTheCreditWithoutCuriosity() {
        List<Boolean> nineOfTen = new ArrayList<>(Collections.nCopies(9, true));
        nineOfTen.add(false);
        List<Boolean> eightOfTen = new ArrayList<>(Collections.nCopies(8, true));
        eightOfTen.addAll(List.of(false, false));

        double[] levels = {1.0, 1.0, 1.0, 1.0, 1.0};
        double[] curiousChallenger = new double[Drives.N];
        curiousChallenger[Drives.CURIOSITY] = 100.0;                 // new, so very curious
        curiousChallenger[Drives.TASK] = 0.1;
        double[] solidCurrent = new double[Drives.N];
        solidCurrent[Drives.TASK] = 0.3;
        double challengerScore = HabitLearnerCodelet.scoreWithoutCuriosity(curiousChallenger, levels);
        double currentScore = HabitLearnerCodelet.scoreWithoutCuriosity(solidCurrent, levels);

        ChallengerSlot.DuelOutcome tie = ChallengerSlot.decide(eightOfTen, nineOfTen, challengerScore,
                currentScore);
        assertEquals("credit", tie.decidedBy());
        assertFalse(tie.challengerWins(), "Curiosity does not count: the current one's Task wins");
        ChallengerSlot.DuelOutcome tieTheOtherWay = ChallengerSlot.decide(eightOfTen, nineOfTen,
                currentScore, challengerScore);
        assertTrue(tieTheOtherWay.challengerWins());

        List<Boolean> sevenOfTen = new ArrayList<>(Collections.nCopies(7, true));
        sevenOfTen.addAll(List.of(false, false, false));
        ChallengerSlot.DuelOutcome clear = ChallengerSlot.decide(sevenOfTen, nineOfTen, 1000.0, 0.0);
        assertEquals("stage", clear.decidedBy(), "two in ten apart: the stage decides");
        assertFalse(clear.challengerWins());
    }

    @Test
    void theSlotsSurviveACheckpoint() {
        HabitLearnerCodelet learner = learner();
        String current = only(stretchOf(learner, "move_j0_pos", 0, 3), HabitLearnerCodelet.CREATED)
                .macro();
        String challenger = only(stretchOf(learner, "move_j1_pos", 1, 2), HabitLearnerCodelet.CHALLENGER)
                .macro();
        for (int i = 0; i < 10; i++) {
            use(learner, current, true);
            use(learner, challenger, i < 3);
        }
        stretchOf(learner, "move_j2_pos", 2, 2);                          // waits through the cooldown
        use(learner, current, false);

        Mind otherMind = new Mind();
        HabitLearnerCodelet restored = new HabitLearnerCodelet(configOn(), otherMind);
        restored.addInput(otherMind.createMemoryObject("CreditMO"));
        restored.addInput(otherMind.createMemoryObject("ExecutionBuffer", new ExecutionBuffer(10)));
        restored.addOutput(otherMind.createMemoryContainer("HabitPoolMC"));
        restored.seed(List.of(
                HabitIdeas.create("move_j0_pos", HabitIdeas.PRIMITIVE, List.of(), List.of(turn(0, 1))),
                HabitIdeas.create("move_j1_pos", HabitIdeas.PRIMITIVE, List.of(), List.of(turn(1, 1))),
                HabitIdeas.create("move_j2_pos", HabitIdeas.PRIMITIVE, List.of(), List.of(turn(2, 1)))));
        restored.restore(learner.state());
        assertEquals(learner.state(), restored.state());
        ChallengerSlot slot = restored.slots().get(START);
        assertEquals(current, slot.currentMacroId);
        assertNotNull(slot.waiting);
        assertEquals(1, slot.losers.size());
    }

    @Test
    void withTheNextStageATieOnTheStageGoesToWhoAlsoTransports() {
        Config config = configOn();
        config.duelNextStage = true;
        HabitLearnerCodelet learner = learner(config);
        String current = only(stretchOf(learner, "move_j0_pos", 0, 3), HabitLearnerCodelet.CREATED)
                .macro();
        String challenger = only(stretchOf(learner, "move_j1_pos", 1, 2), HabitLearnerCodelet.CHALLENGER)
                .macro();
        List<HabitLearnerCodelet.MacroEvent> events = new ArrayList<>();
        for (int i = 0; i < 10; i++) {
            events.addAll(useThenNext(learner, current, i < 2));        // grasps 10/10, transports 2
            events.addAll(useThenNext(learner, challenger, i >= 2));    // grasps 10/10, transports 8
        }
        HabitLearnerCodelet.MacroEvent duel = only(events, HabitLearnerCodelet.DUEL);
        assertEquals("next-stage", duel.detail().get("decidedBy").getAsString());
        assertEquals(challenger, duel.macro(), "the one that leads to the transport wins");
        assertEquals(10, duel.detail().get("challengerCompleted").getAsInt());
        assertEquals(10, duel.detail().get("currentCompleted").getAsInt());
        assertEquals(8, duel.detail().get("challengerNextStage").getAsInt());
        assertEquals(2, duel.detail().get("currentNextStage").getAsInt());
    }

    @Test
    void aUseWaitsForTheNextStageUntilItsEpisodeEndsAndSurvivesACheckpoint() {
        Config config = configOn();
        config.duelNextStage = true;
        HabitLearnerCodelet learner = learner(config);
        only(stretchOf(learner, "move_j0_pos", 0, 3), HabitLearnerCodelet.CREATED);
        String challenger = only(stretchOf(learner, "move_j1_pos", 1, 2), HabitLearnerCodelet.CHALLENGER)
                .macro();
        use(learner, challenger, true);                                  // waits: no transport yet
        ChallengerSlot slot = learner.slots().get(START);
        assertEquals(0, slot.challengerOutcomes.size(), "not counted while it waits");

        Mind otherMind = new Mind();
        HabitLearnerCodelet restored = new HabitLearnerCodelet(config, otherMind);
        restored.addInput(otherMind.createMemoryObject("CreditMO"));
        restored.addInput(otherMind.createMemoryObject("ExecutionBuffer", new ExecutionBuffer(10)));
        restored.addOutput(otherMind.createMemoryContainer("HabitPoolMC"));
        restored.seed(List.of(
                HabitIdeas.create("move_j0_pos", HabitIdeas.PRIMITIVE, List.of(), List.of(turn(0, 1))),
                HabitIdeas.create("move_j1_pos", HabitIdeas.PRIMITIVE, List.of(), List.of(turn(1, 1))),
                HabitIdeas.create("move_j2_pos", HabitIdeas.PRIMITIVE, List.of(), List.of(turn(2, 1)))));
        restored.restore(learner.state());
        assertEquals(learner.state(), restored.state(), "the waiting use is in the checkpoint");

        use(learner, challenger, false);                                 // the next episode starts
        assertEquals(List.of(true), slot.challengerOutcomes);
        assertEquals(List.of(false), slot.challengerNextStage, "its episode ended without the transport");
        use(learner, challenger, false);                                 // closes the one that failed
        assertEquals(List.of(true, false), slot.challengerOutcomes);
        assertEquals(List.of(false, false), slot.challengerNextStage, "no grasp: no next stage either");
    }

    private static Config configOn() {
        Config config = new Config().withMacroRule("sum");
        config.macroChallenger = true;
        return config;
    }
}
