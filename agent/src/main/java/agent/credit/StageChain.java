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
     * The attempts of the chain that stayed standing, by stage (null where none): an attempt stands
     * when every later attempt is of a later stage. Scanning back from the last attempt, that is one
     * whose stage is below every stage seen after it.
     */
    private Attempt[] standingAttempts() {
        Attempt[] standing = new Attempt[TaskStages.DONE + 1];
        int lowestStageAfter = Integer.MAX_VALUE;
        for (int i = attempts.size() - 1; i >= 0; i--) {
            Attempt attempt = attempts.get(i);
            if (attempt.stage < lowestStageAfter) {
                standing[attempt.stage] = attempt;
                lowestStageAfter = attempt.stage;
            }
        }
        return standing;
    }

    /** The stage the episode ended in: the last attempt's (DONE after a success). */
    public int finalStage() {
        return attempts.isEmpty() ? 0 : attempts.get(attempts.size() - 1).stage;
    }

    /** What each execution of the standing chain receives at the episode's end (D4, D8, D9). */
    public List<Payment> payments(double stageStep, double passFraction) {
        List<Payment> payments = new ArrayList<>();
        for (Attempt attempt : standingAttempts()) {
            if (attempt == null) {
                continue;
            }
            double value = setValue(attempt.stage, finalStage(), stageStep, passFraction);
            double setUnits = unitsOf(attempt);
            if (value <= 0.0 || setUnits <= 0.0) {
                continue;
            }
            for (Member member : attempt.members) {
                if (member.units > 0.0) {
                    payments.add(new Payment(member.habit, member.context,
                            value * member.units / setUnits));
                }
            }
        }
        return payments;
    }

    /** Per stage, what its standing set received, for the agent's per-episode line. */
    public List<StagePaid> paidByStage(double stageStep, double passFraction) {
        List<StagePaid> paid = new ArrayList<>();
        for (Attempt attempt : standingAttempts()) {
            if (attempt == null) {
                continue;
            }
            double value = setValue(attempt.stage, finalStage(), stageStep, passFraction);
            if (value > 0.0) {
                paid.add(new StagePaid(attempt.stage, value, unitsOf(attempt), attempt.members.size()));
            }
        }
        return paid;
    }

    private static double unitsOf(Attempt attempt) {
        double units = 0.0;
        for (Member member : attempt.members) {
            units += member.units;
        }
        return units;
    }
}
