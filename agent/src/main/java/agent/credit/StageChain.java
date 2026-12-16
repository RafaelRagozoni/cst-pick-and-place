package agent.credit;

import agent.task.TaskStages;

import java.util.ArrayList;
import java.util.List;

/**
 * The chain of stage attempts of one episode, and what each attempt is paid when the episode ends
 * (vault spec COR-01, "crédito pela corrente de etapas, da família do bucket brigade").
 *
 * <p>An attempt is the stretch the agent stays in one stage, until it leaves it moving on or going
 * back (D4). Its set is every execution the Task chose in it (D2), in order, with the context it was
 * chosen in and its units; executions of the Safety ("recover") and of the Curiosity ("explore") stay
 * out (D12). When the episode ends, the chain that stayed standing is paid: the last attempt of each
 * stage that no later attempt of an earlier stage undid. Each stage concluded in that chain pays the
 * sets of the stages before it, never its own (D8): the conclusion of stage k gives the set of stage
 * j &lt; k the stage step d times f^(k - j) (D6, D10, D11), in the Task's part of the credit. A set's
 * value is split by units (D9): each execution gets the value times its units over the set's units,
 * so every habit in the set gains the same on its mean, which is per unit.
 *
 * <p>A visit to a stage of at most {@code briefVisitTicks} ticks between two stretches of one same
 * stage does not count (amendment 1 to D4, 16/12): the three become one attempt. The agent's stage
 * flickers at a stage's border -- the hand 5 cm from the cube, the cube at the pad's edge -- and each
 * flicker would start a new attempt, leaving the chain's payment to the last sliver: in the smoke run
 * of 16/12, seed 2's paid reach sets had a median of 1 unit, and in seed 3's first success the
 * transport set, 300 ticks of work, was paid nothing because of one tick in release.
 *
 * <p>This is what happened in the episode, paid at its end, also when it failed: equivalent to paying
 * each conclusion when it happens and taking it back when the stage is undone, with no farming and
 * no rule like "only the first conclusion" (D4). The per-cycle credit and the eligibility trace stay
 * as they are (D1, D13).
 */
public final class StageChain {

    /** What one execution of the chain receives: Task credit, under the context it was chosen in. */
    public record Payment(String habit, String context, double taskCredit) {
    }

    /**
     * What one stage's set received in an episode, for the agent's per-episode line: its value, its
     * units and its steps (a macro's execution is several steps).
     */
    public record StagePaid(int stage, double value, double units, int steps) {
    }

    private record Member(String habit, String context, double units) {
    }

    private static final class Attempt {
        final int stage;
        final long startCycle;
        final List<Member> members = new ArrayList<>();

        Attempt(int stage, long startCycle) {
            this.stage = stage;
            this.startCycle = startCycle;
        }
    }

    /** An attempt as paid: one recorded attempt, or brief visits merged with what surrounds them. */
    private static final class Stretch {
        final int stage;
        final long startCycle;
        /** The cycle the next stretch starts at; Long.MAX_VALUE for the last one. */
        long endCycle;
        final List<Member> members = new ArrayList<>();

        Stretch(int stage, long startCycle, long endCycle) {
            this.stage = stage;
            this.startCycle = startCycle;
            this.endCycle = endCycle;
        }
    }

    private final List<Attempt> attempts = new ArrayList<>();

    /** A new episode: no attempt yet. */
    public void clear() {
        attempts.clear();
    }

    /**
     * The stage the agent is in at {@code cycle} (its goal's stage, which goes on under the Safety's
     * and the Curiosity's goals too). A stage other than the last one recorded starts an attempt.
     */
    public void stageAt(long cycle, int stage) {
        if (attempts.isEmpty() || attempts.get(attempts.size() - 1).stage != stage) {
            attempts.add(new Attempt(stage, cycle));
        }
    }

    /**
     * One step the Task chose in {@code stage}, started at {@code startCycle}: it joins the set of
     * the attempt of that stage under way when it started. A step with no such attempt (none was
     * recorded) joins nothing.
     */
    public void taskStepRan(int stage, long startCycle, String habit, String context, double units) {
        for (int i = attempts.size() - 1; i >= 0; i--) {
            Attempt attempt = attempts.get(i);
            if (attempt.startCycle <= startCycle && attempt.stage == stage) {
                attempt.members.add(new Member(habit, context, units));
                return;
            }
        }
    }

    /** Whether the goal of a step is one of the Task's stages, so it may join a set (D12). */
    public static boolean isTaskStage(String goal) {
        return TaskStages.index(goal) < TaskStages.DONE;
    }

    /**
     * The value of the set of stage {@code stage} when the chain reaches {@code finalStage}: the
     * stages concluded after it, {@code stage + 1} to {@code finalStage - 1}, each paying the stage
     * step times passFraction to the power of its distance (COR-01, D8 and D10).
     */
    public static double setValue(int stage, int finalStage, double stageStep, double passFraction) {
        double value = 0.0;
        for (int concluded = stage + 1; concluded < finalStage; concluded++) {
            value += stageStep * Math.pow(passFraction, concluded - stage);
        }
        return value;
    }

    /**
     * The attempts as paid: a visit of at most {@code briefVisitTicks} ticks between two stretches of
     * one same stage is merged with them, with its steps (amendment 1 to D4). Merging as the list is
     * built also merges a flicker that repeats: reach, a tick of grasp, reach, a tick of grasp, reach
     * is one reach.
     */
    private List<Stretch> withBriefVisitsMerged(int briefVisitTicks) {
        List<Stretch> stretches = new ArrayList<>();
        for (int i = 0; i < attempts.size(); i++) {
            Attempt attempt = attempts.get(i);
            long endCycle = i + 1 < attempts.size() ? attempts.get(i + 1).startCycle : Long.MAX_VALUE;
            Stretch stretch = new Stretch(attempt.stage, attempt.startCycle, endCycle);
            stretch.members.addAll(attempt.members);
            stretches.add(stretch);
            while (stretches.size() >= 3) {
                Stretch after = stretches.get(stretches.size() - 1);
                Stretch visit = stretches.get(stretches.size() - 2);
                Stretch before = stretches.get(stretches.size() - 3);
                if (after.stage != before.stage || visit.endCycle - visit.startCycle > briefVisitTicks) {
                    break;
                }
                before.members.addAll(visit.members);
                before.members.addAll(after.members);
                before.endCycle = after.endCycle;
                stretches.remove(stretches.size() - 1);
                stretches.remove(stretches.size() - 1);
            }
        }
        return stretches;
    }

    /**
     * The stretches of the chain that stayed standing, by stage (null where none): a stretch stands
     * when every later one is of a later stage. Scanning back from the last, that is one whose stage
     * is below every stage seen after it.
     */
    private static Stretch[] standing(List<Stretch> stretches) {
        Stretch[] standing = new Stretch[TaskStages.DONE + 1];
        int lowestStageAfter = Integer.MAX_VALUE;
        for (int i = stretches.size() - 1; i >= 0; i--) {
            Stretch stretch = stretches.get(i);
            if (stretch.stage < lowestStageAfter) {
                standing[stretch.stage] = stretch;
                lowestStageAfter = stretch.stage;
            }
        }
        return standing;
    }

    /** The stage the episode ended in: the last attempt's (DONE after a success). */
    public int finalStage() {
        return attempts.isEmpty() ? 0 : attempts.get(attempts.size() - 1).stage;
    }

    /**
     * What each execution of the standing chain receives at the episode's end (D4 with its amendment
     * 1, D8, D9).
     */
    public List<Payment> payments(double stageStep, double passFraction, int briefVisitTicks) {
        List<Payment> payments = new ArrayList<>();
        for (Stretch stretch : standing(withBriefVisitsMerged(briefVisitTicks))) {
            if (stretch == null) {
                continue;
            }
            double value = setValue(stretch.stage, finalStage(), stageStep, passFraction);
            double setUnits = unitsOf(stretch.members);
            if (value <= 0.0 || setUnits <= 0.0) {
                continue;
            }
            for (Member member : stretch.members) {
                if (member.units > 0.0) {
                    payments.add(new Payment(member.habit, member.context,
                            value * member.units / setUnits));
                }
            }
        }
        return payments;
    }

    /** Per stage, what its standing set received, for the agent's per-episode line. */
    public List<StagePaid> paidByStage(double stageStep, double passFraction, int briefVisitTicks) {
        List<StagePaid> paid = new ArrayList<>();
        for (Stretch stretch : standing(withBriefVisitsMerged(briefVisitTicks))) {
            if (stretch == null) {
                continue;
            }
            double value = setValue(stretch.stage, finalStage(), stageStep, passFraction);
            if (value > 0.0) {
                paid.add(new StagePaid(stretch.stage, value, unitsOf(stretch.members),
                        stretch.members.size()));
            }
        }
        return paid;
    }

    private static double unitsOf(List<Member> members) {
        double units = 0.0;
        for (Member member : members) {
            units += member.units;
        }
        return units;
    }
}
