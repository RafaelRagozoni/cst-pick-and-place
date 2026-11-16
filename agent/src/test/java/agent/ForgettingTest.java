package agent;

import agent.credit.CreditSnapshot;
import agent.credit.CreditTable;
import agent.credit.Forgetting;
import agent.motivation.Drives;
import agent.selection.Selector.Candidate;
import agent.selection.Selectors;
import br.unicamp.cst.representation.idea.Idea;
import org.junit.jupiter.api.Test;

import java.util.List;
import java.util.Random;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

/** Vault spec ENV-01: the memory of a habit left unused fades, and the borrowed weight with it. */
class ForgettingTest {

    /** D1 as decided: 0.999, dropping 0.001 every 10 episodes without use. */
    private static final Forgetting GRADIENT = new Forgetting(0.999, 0.001, 10);
    /** A context in release with the cube held: it borrows (CRE-01). */
    private static final String RELEASE_HOLDING = "release|e4,3,20c4,4,20h1k1d0";
    private static final double[] DRIVE_LEVELS = {0.26, 0.22, 0.0, 0.0, 0.0};   // C4 s1, episode 203

    private static double[] credit(double curiosity, double task) {
        double[] change = new double[Drives.N];
        change[Drives.CURIOSITY] = curiosity;
        change[Drives.TASK] = task;
        return change;
    }

    // --- the rule ----------------------------------------------------------------------------------
    @Test
    void whatIsLeftMatchesTheSpecTable() {
        assertEquals(0.99, GRADIENT.weightAfter(10), 0.005);
        assertEquals(0.86, GRADIENT.weightAfter(50), 0.005);
        assertEquals(0.58, GRADIENT.weightAfter(100), 0.005);
        assertEquals(0.12, GRADIENT.weightAfter(200), 0.005);
        assertEquals(0.01, GRADIENT.weightAfter(300), 0.005);
        assertEquals(1.0, GRADIENT.weightAfter(0));
        Forgetting constant = Forgetting.byName("0.995,0,1");
        assertEquals(Math.pow(0.995, 200), constant.weightAfter(200), 1e-12);
    }

    @Test
    void offLeavesEverythingAndTheFactorNeverTurnsNegative() {
        assertTrue(Forgetting.NONE.isOff());
        assertEquals(1.0, Forgetting.NONE.weightAfter(100000));
        assertSame(Forgetting.NONE, Forgetting.byName("none"));
        Forgetting steep = new Forgetting(0.5, 0.2, 1);       // factors 0.5, 0.3, 0.1, then 0
        assertEquals(0.5 * 0.3 * 0.1, steep.weightAfter(3), 1e-15);
        assertEquals(0.0, steep.weightAfter(4));
        assertEquals(0.0, steep.weightAfter(50));
        assertThrows(IllegalArgumentException.class, () -> Forgetting.byName("0.999,0.001"));
        assertThrows(IllegalArgumentException.class, () -> new Forgetting(1.2, 0.0, 1));
        assertThrows(IllegalArgumentException.class, () -> new Forgetting(0.999, 0.001, 0));
    }

    // --- the credit table --------------------------------------------------------------------------
    @Test
    void anUnusedHabitShrinksTowardZeroAndAUsedOneDoesNot() {
        CreditTable table = new CreditTable(GRADIENT);
        table.setCurrentEpisode(0);
        table.add("grab_open", "transport|s1", credit(0.0, -0.78), 1.0, true);
        for (int episode = 0; episode <= 200; episode++) {
            table.setCurrentEpisode(episode);
            table.add("move_j1_neg", "transport|s1", credit(0.0, 0.005), 1.0, true);
        }
        CreditSnapshot open = table.snapshot("grab_open");
        CreditSnapshot move = table.snapshot("move_j1_neg");
        double left = GRADIENT.weightAfter(200);
        assertEquals(-0.78 * left, open.valueAt("transport|s1", CreditSnapshot.Read.MEAN, 2.0, false,
                200)[Drives.TASK], 1e-12);
        assertEquals(left, open.executionsHereAt("transport|s1", 200), 1e-12);
        assertEquals(1, open.count("transport|s1"), "executions ever do not fade");
        assertEquals(0.005, move.valueAt("transport|s1", CreditSnapshot.Read.MEAN, 2.0, false,
                200)[Drives.TASK], 1e-12, "used every episode: its mean stays");
        assertTrue(move.executionsHereAt("transport|s1", 200) > 150,
                "used every episode: its executions lose 0.1% per episode, not their weight");
    }

    @Test
    void aRetryMeetsTheOldRecordWeighingWhatIsLeft() {
        CreditTable table = new CreditTable(GRADIENT);
        table.setCurrentEpisode(0);
        table.add("grab_open", "transport|s1", credit(0.0, -0.78), 1.0, true);
        table.setCurrentEpisode(200);
        table.add("grab_open", "transport|s1", credit(0.0, 0.22), 1.0, true);
        double left = GRADIENT.weightAfter(200);
        double expected = (-0.78 * left + 0.22) / (left + 1.0);         // +0.11 in the spec
        assertEquals(expected, table.snapshot("grab_open").valueAt("transport|s1",
                CreditSnapshot.Read.MEAN, 2.0, false, 200)[Drives.TASK], 1e-12);
        assertEquals(0.11, expected, 0.005);
    }

    @Test
    void theBorrowedWeightIsCappedByWhatTheLenderKnows() {
        CreditTable table = new CreditTable();                            // no forgetting: D2 alone
        table.add("grab_open", RELEASE_HOLDING, credit(0.0, -0.78), 1.0, true);
        CreditSnapshot once = table.snapshot("grab_open");
        String anotherBin = "release|e3,4,25c4,4,25h1k1d0";
        assertEquals(2.0, once.priorCountAt(anotherBin, 2.0, false, 0), "the fixed weight");
        assertEquals(1.0, once.priorCountAt(anotherBin, 2.0, true, 0), "one execution lends one");
        table.add("grab_open", RELEASE_HOLDING, credit(0.0, -0.78), 1.0, true);
        table.add("grab_open", RELEASE_HOLDING, credit(0.0, -0.78), 1.0, true);
        assertEquals(2.0, table.snapshot("grab_open").priorCountAt(anotherBin, 2.0, true, 0), "the cap");

        CreditTable fading = new CreditTable(GRADIENT);
        fading.setCurrentEpisode(0);
        fading.add("grab_open", RELEASE_HOLDING, credit(0.0, -0.78), 1.0, true);
        assertEquals(GRADIENT.weightAfter(200), fading.snapshot("grab_open").priorCountAt(anotherBin,
                2.0, true, 200), 1e-12, "a lender that has forgotten lends what it still knows");
    }

    @Test
    void switchedOffItReadsExactlyAsBefore() {
        CreditTable table = new CreditTable();
        Random random = new Random(7);
        String[] contexts = {RELEASE_HOLDING, "release|e3,4,25c4,4,25h1k1d0", "reach|e1,1,1c4,4,20h0k0d0"};
        for (int i = 0; i < 300; i++) {
            table.setCurrentEpisode(i / 10);
            table.add("h", contexts[random.nextInt(contexts.length)],
                    credit(random.nextGaussian(), random.nextGaussian()), random.nextDouble(),
                    random.nextInt(3) == 0);
        }
        CreditSnapshot snapshot = table.snapshot("h");
        for (String context : new String[]{contexts[0], contexts[1], contexts[2], "release|unseenh1k0d0"}) {
            for (double priorWeight : new double[]{0.0, 2.0}) {
                double[] before = snapshot.value(context, CreditSnapshot.Read.MEAN, priorWeight);
                double[] now = snapshot.valueAt(context, CreditSnapshot.Read.MEAN, priorWeight, false, 500);
                for (int d = 0; d < Drives.N; d++) {
                    assertEquals(before[d], now[d], 0.0);
                }
                assertEquals(snapshot.priorCount(context, priorWeight),
                        snapshot.priorCountAt(context, priorWeight, false, 500), 0.0);
            }
            assertEquals(snapshot.count(context), snapshot.executionsHereAt(context, 500), 0.0);
        }
    }

    // --- the case that motivated the spec (R5) -----------------------------------------------------
    /**
     * The decision the spec was built on: release with the cube held, grab_open borrowing one early
     * failure (-0.048 curiosity, -0.759 task, C4 seed 1) and a move worth ~0 run every episode. UCB
     * c = 0.1 with the open's spread 0.0055. Forgetting and the capped weight bring the open back
     * before 300 episodes without use; neither, and it is still not chosen after 1000 -- the failure
     * that would pass silently (R5).
     */
    @Test
    void inReleaseTheOpenComesBackOnlyWithForgettingAndTheCap() {
        int withBoth = firstEpisodeTheOpenIsChosen(GRADIENT, true, 1000);
        assertTrue(withBoth > 100 && withBoth < 300, "with forgetting and the cap: episode " + withBoth);
        assertEquals(-1, firstEpisodeTheOpenIsChosen(Forgetting.NONE, false, 1000), "today: never");
        int withoutCap = firstEpisodeTheOpenIsChosen(GRADIENT, false, 1000);
        assertTrue(withoutCap > withBoth, "the cap brings it back sooner: " + withoutCap);
        System.out.printf("the open is chosen again after %d episodes without use (forgetting and cap),"
                + " %d (forgetting alone), never within 1000 (neither)%n", withBoth, withoutCap);
    }

    private static int firstEpisodeTheOpenIsChosen(Forgetting forgetting, boolean capped, int episodes) {
        CreditTable table = new CreditTable(forgetting);
        String failedBin = "release|e4,4,22c4,5,21h1k1d0";
        table.setCurrentEpisode(0);
        table.add("grab_open", failedBin, credit(-0.048, -0.759), 1.0, true);
        double spread = 0.0055;
        for (int episode = 1; episode <= episodes; episode++) {
            table.setCurrentEpisode(episode);
            table.add("move_j1_neg", RELEASE_HOLDING, credit(0.0, 0.0), 1.0, true);
            Candidate open = candidate("grab_open", table.snapshot("grab_open"), spread, capped, episode);
            Candidate move = candidate("move_j1_neg", table.snapshot("move_j1_neg"), spread, capped,
                    episode);
            if (Selectors.ucb(0.1).select(List.of(open, move), null, new Random(1)) == open) {
                return episode;
            }
        }
        return -1;
    }

    private static Candidate candidate(String name, CreditSnapshot credit, double spread, boolean capped,
                                       int episode) {
        double[] value = credit.valueAt(RELEASE_HOLDING, CreditSnapshot.Read.MEAN, 2.0, capped, episode);
        double score = 0.0;
        for (int d = 0; d < Drives.N; d++) {
            score += DRIVE_LEVELS[d] * value[d];
        }
        return new Candidate(new Idea(name), score, credit.executionsHereAt(RELEASE_HOLDING, episode),
                credit.priorCountAt(RELEASE_HOLDING, 2.0, capped, episode), spread);
    }

}
