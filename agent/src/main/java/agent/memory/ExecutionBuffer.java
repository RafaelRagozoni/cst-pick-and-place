package agent.memory;

import agent.habit.Command;
import agent.habit.HabitIdeas;
import agent.sim.StepCompletion;

import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.List;

/**
 * The content of ExecutionBuffer (cap4 4.3.3): every executed habit step, and a mark at every goal
 * completion. Written only by the PlanTracker; Credit Assignment reads the steps, the HabitLearner
 * reads the stretch between Task goal marks to build macros (vault spec MAC-01).
 *
 * <p>Entries carry a sequence number so a reader can take what is new since it last looked. The
 * buffer is bounded; a reader that falls further behind than {@code capacity} entries loses the
 * oldest ones, which {@link #since} reports by throwing rather than by returning a gap.
 */
public final class ExecutionBuffer {

    public sealed interface Entry permits Step, GoalMark {
        long seq();
    }

    /**
     * One habit step, from the cycle its commands were first sent ({@code startCycle}) to the cycle
     * whose observation ended it ({@code endCycle}). {@code outcome} is StepCompletion's (done,
     * stalled, timeout) or why it was cut short: preempted (another habit took over), closed (the
     * goal was met mid-step), interrupted (the episode ended).
     *
     * <p>{@code commands} are the step's records as commanded; {@code executedCommands} the same
     * records with each MOVE's angle replaced by the angle its joint actually turned, which is what a
     * step cut short did (vault spec MAC-01: a macro built from it repeats that, not the whole
     * command). For a step that ended done they agree within StepCompletion.ANGLE_TOL.
     *
     * <p>{@code holdingBefore} and {@code holdingAfter}: whether the hand held the cube when the
     * step started and when it ended, as observed. The sum rule keeps a gripper command only where
     * they differ (vault spec MAC-01, emenda 1, E1). The context cannot tell: every step of a macro
     * carries the context its plan was chosen in.
     *
     * <p>{@code endContext}: the context the next choice is made in -- the goal then and the state
     * bin of the observation that ended the step -- or null when that observation ended the episode.
     * Credit adds its value (vault spec VAL-01, V1); after the last step of an episode nothing is
     * added (D11).
     */
    public record Step(long seq, String habit, long instance, int stepIndex, int nSteps,
                       List<Command> commands, List<Command> executedCommands, long startCycle,
                       long endCycle, String outcome, String goal, long goalId, String context,
                       int episode, boolean holdingBefore, boolean holdingAfter, String endContext)
            implements Entry {

        /**
         * Whether the step ran until its commands were done, so a macro may repeat them as commanded
         * (MAC-01 D8). A stalled step is not: its joint stopped short of the angle, and a macro
         * repeats what it turned (emenda 1, E6). Cut short and timed out ones are not either.
         */
        public boolean ranToItsEnd() {
            return StepCompletion.DONE.equals(outcome);
        }

        /**
         * The step's duration in units (vault spec MAC-01, emenda 1, E2 and E4): the decisions the
         * agent without macros would spend on it. A primitive's step is one. A macro's step is the
         * ticks its joints turn -- the largest turn at its speed, in ticks, at least one -- plus one
         * per gripper command, whatever the gripper's own time: closing is the grasp itself, as a
         * primitive grab is one decision. From the turns executed, so a step cut short counts what
         * it ran.
         */
        public double units() {
            if (!HabitIdeas.isMacroId(habit)) {
                return 1.0;
            }
            double turningTicks = 0.0;
            boolean turns = false;
            int gripperCommands = 0;
            for (Command command : executedCommands) {
                if (command.isMove() && command.speed() != 0.0) {
                    turns = true;
                    turningTicks = Math.max(turningTicks, Math.abs(command.angle())
                            / Math.abs(command.speed()) / StepCompletion.TICK_SECONDS);
                } else if (command.isGrab()) {
                    gripperCommands++;
                }
            }
            double units = (turns ? Math.max(1.0, Math.ceil(turningTicks)) : 0.0) + gripperCommands;
            return units > 0.0 ? units : 1.0;
        }
    }

    /** The goal {@code goal} (id {@code goalId}) was achieved on {@code cycle}. */
    public record GoalMark(long seq, String goal, long goalId, String source, long cycle,
                           int episode) implements Entry {
    }

    private final int capacity;
    private final ArrayDeque<Entry> entries = new ArrayDeque<>();
    private long nextSeq;

    public ExecutionBuffer(int capacity) {
        this.capacity = capacity;
    }

    public Step addStep(String habit, long instance, int stepIndex, int nSteps, List<Command> commands,
                        List<Command> executedCommands, long startCycle, long endCycle,
                        String outcome, String goal, long goalId, String context, int episode,
                        boolean holdingBefore, boolean holdingAfter, String endContext) {
        Step s = new Step(nextSeq++, habit, instance, stepIndex, nSteps, List.copyOf(commands),
                List.copyOf(executedCommands), startCycle, endCycle, outcome, goal, goalId, context,
                episode, holdingBefore, holdingAfter, endContext);
        push(s);
        return s;
    }

    /** A step whose end context is not known: what tests that build a buffer by hand need. */
    public Step addStep(String habit, long instance, int stepIndex, int nSteps, List<Command> commands,
                        List<Command> executedCommands, long startCycle, long endCycle,
                        String outcome, String goal, long goalId, String context, int episode,
                        boolean holdingBefore, boolean holdingAfter) {
        return addStep(habit, instance, stepIndex, nSteps, commands, executedCommands, startCycle,
                endCycle, outcome, goal, goalId, context, episode, holdingBefore, holdingAfter, null);
    }

    /** A step during which the hand held nothing: what tests that build a buffer by hand need. */
    public Step addStep(String habit, long instance, int stepIndex, int nSteps, List<Command> commands,
                        List<Command> executedCommands, long startCycle, long endCycle,
                        String outcome, String goal, long goalId, String context, int episode) {
        return addStep(habit, instance, stepIndex, nSteps, commands, executedCommands, startCycle,
                endCycle, outcome, goal, goalId, context, episode, false, false);
    }

    /** A step that turned exactly what it commanded: what tests that build a buffer by hand need. */
    public Step addStep(String habit, long instance, int stepIndex, int nSteps, List<Command> commands,
                        long startCycle, long endCycle, String outcome, String goal, long goalId,
                        String context, int episode) {
        return addStep(habit, instance, stepIndex, nSteps, commands, commands, startCycle, endCycle,
                outcome, goal, goalId, context, episode);
    }

    public GoalMark addGoalMark(String goal, long goalId, String source, long cycle, int episode) {
        GoalMark g = new GoalMark(nextSeq++, goal, goalId, source, cycle, episode);
        push(g);
        return g;
    }

    private void push(Entry e) {
        entries.addLast(e);
        while (entries.size() > capacity) {
            entries.removeFirst();
        }
    }

    /** Sequence number the next entry will get; a reader that has seen everything holds this. */
    public long nextSeq() {
        return nextSeq;
    }

    /**
     * Continue the numbering of a run resumed from a checkpoint. The entries themselves are not
     * kept: in WP2 nothing reads one after its episode (Credit Assignment reads each once).
     */
    public void resumeAt(long seq) {
        if (!entries.isEmpty()) {
            throw new IllegalStateException("resume an ExecutionBuffer before anything is added");
        }
        nextSeq = seq;
    }

    /** Entries with seq >= {@code seq}, oldest first. */
    public List<Entry> since(long seq) {
        if (!entries.isEmpty() && seq < entries.peekFirst().seq()) {
            throw new IllegalStateException("reader fell behind the ExecutionBuffer: wanted " + seq
                    + ", oldest kept is " + entries.peekFirst().seq());
        }
        List<Entry> out = new ArrayList<>();
        for (Entry e : entries) {
            if (e.seq() >= seq) {
                out.add(e);
            }
        }
        return out;
    }
}
