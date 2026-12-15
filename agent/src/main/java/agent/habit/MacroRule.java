package agent.habit;

import java.util.List;

/**
 * How the steps that led to a goal become a macro (cap4 4.4.2, sequence fusion; vault spec MAC-01).
 * cap4 leaves open which executed steps enter the macro: this is that choice, one line of
 * {@link agent.Config} ({@code macroRule}) or {@code --macro} on the command line, so the rules of
 * the WP3 table can be tried one at a time without touching the HabitLearner.
 */
@FunctionalInterface
public interface MacroRule {

    /**
     * One executed step of the stretch: its commands (the HabitLearner gives a step that did not run
     * to its end as far as it ran, Step#executedCommands) and whether the hand held the cube when the
     * step started and when it ended.
     */
    record ExecutedStep(List<Command> commands, boolean holdingBefore, boolean holdingAfter) {

        /** A step during which the hand held nothing. */
        public static ExecutedStep of(List<Command> commands) {
            return new ExecutedStep(commands, false, false);
        }

        /** Whether the cube was grasped or let go during the step. */
        public boolean holdingChanged() {
            return holdingBefore != holdingAfter;
        }
    }

    /**
     * @param executedSteps the stretch's steps, in the order they ran
     * @return the macro's commands, steps numbered from 0; empty for no macro
     */
    List<Command> build(List<ExecutedStep> executedSteps);

    /** The rules by name; "none" has none. */
    static MacroRule byName(String name) {
        switch (name) {
            case "copy":
                return new CopyRule();
            case "sum":
                return new SumRule();
            default:
                throw new IllegalArgumentException("unknown macro rule '" + name
                        + "' (none, copy, sum)");
        }
    }
}
