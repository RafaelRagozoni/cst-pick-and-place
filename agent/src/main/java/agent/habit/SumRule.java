package agent.habit;

import agent.sim.StepCompletion;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;

/**
 * The first rule of vault spec MAC-01: each joint's net turn between two gripper events, as one
 * parallel step.
 *
 * <p>It adds up each joint's angle over the steps (D8: the commanded angle; the HabitLearner hands
 * a step that did not run to its end as far as it ran). The gripper is kept by its effect (emenda 1,
 * E1): only a GRAB in a step during which the hand grasped or let go of the cube cuts the stretch.
 * There it closes one parallel step -- the joints whose net turn is not zero, and with them the last
 * GRAB of the segment, the state the gripper was in before the cut -- and puts the cutting GRAB as
 * the next step. Every other GRAB only updates that state: the open/close of exploration that held
 * nothing does not survive. The last segment ends the same way, with the gripper's last state.
 * (Plan justification, Fink and Yang 1992, restricted to the gripper; the cuts are the keyframes of
 * Akgun et al. 2012.)
 *
 * <p>Speeds (D9) make every joint of a parallel step finish together, the synchronous
 * point-to-point move of industrial controllers: the joint that turns most goes at the fastest speed
 * its commands had (0.4 rad/s for the primitives), the others in proportion, none below
 * {@link #MINIMUM_JOINT_SPEED}. A joint whose net turn is within StepCompletion.ANGLE_TOL is left
 * out: the step would count it finished at once.
 */
public final class SumRule implements MacroRule {

    /**
     * Slowest speed a joint of a summed step gets, rad/s. The PlanTracker takes a joint that turns
     * less than StepCompletion.STALL_ANGLE (0.01 deg) in a 50 ms tick for blocked, i.e. below
     * ~0.0035 rad/s; this is ~6 times that. A joint held to it finishes before the others, which
     * changes the path but not where it ends.
     */
    public static final double MINIMUM_JOINT_SPEED = 0.02;

    @Override
    public List<Command> build(List<ExecutedStep> executedSteps) {
        List<Command> macroCommands = new ArrayList<>();
        Map<Integer, Double> netTurnByJoint = new TreeMap<>();
        Map<Integer, Command> lastMoveByJoint = new TreeMap<>();
        double fastestSpeed = 0.0;
        Command gripperStateOfSegment = null;
        for (ExecutedStep step : executedSteps) {
            Command cuttingGrab = null;
            for (Command command : step.commands()) {
                if (command.isMove()) {
                    netTurnByJoint.merge(command.joint(), command.angle(), Double::sum);
                    lastMoveByJoint.put(command.joint(), command);
                    fastestSpeed = Math.max(fastestSpeed, Math.abs(command.speed()));
                } else if (command.isGrab()) {
                    if (step.holdingChanged()) {
                        cuttingGrab = command;
                    } else {
                        gripperStateOfSegment = command;
                    }
                }
                // HOLD turns nothing and changes nothing: it adds nothing to the sum.
            }
            if (cuttingGrab != null) {
                addSegment(macroCommands, netTurnByJoint, lastMoveByJoint, fastestSpeed,
                        gripperStateOfSegment);
                macroCommands.add(cuttingGrab.withStep(nextStepIndex(macroCommands)));
                netTurnByJoint.clear();
                lastMoveByJoint.clear();
                fastestSpeed = 0.0;
                gripperStateOfSegment = null;
            }
        }
        addSegment(macroCommands, netTurnByJoint, lastMoveByJoint, fastestSpeed, gripperStateOfSegment);
        return macroCommands;
    }

    /**
     * One parallel step: the joints whose net turn is not zero and, with them, the gripper's state
     * for the segment (null: no GRAB in it). Nothing when neither is left.
     */
    private static void addSegment(List<Command> macroCommands, Map<Integer, Double> netTurnByJoint,
                                   Map<Integer, Command> lastMoveByJoint, double fastestSpeed,
                                   Command gripperState) {
        double largestTurn = 0.0;
        for (double netTurn : netTurnByJoint.values()) {
            if (Math.abs(netTurn) > StepCompletion.ANGLE_TOL) {
                largestTurn = Math.max(largestTurn, Math.abs(netTurn));
            }
        }
        if (largestTurn == 0.0 && gripperState == null) {
            return;
        }
        int stepIndex = nextStepIndex(macroCommands);
        for (Map.Entry<Integer, Double> joint : netTurnByJoint.entrySet()) {
            double netTurn = joint.getValue();
            if (Math.abs(netTurn) <= StepCompletion.ANGLE_TOL) {
                continue;
            }
            double speed = Math.max(MINIMUM_JOINT_SPEED, fastestSpeed * Math.abs(netTurn) / largestTurn);
            macroCommands.add(lastMoveByJoint.get(joint.getKey()).withAngle(netTurn).withSpeed(speed)
                    .withStep(stepIndex));
        }
        if (gripperState != null) {
            macroCommands.add(gripperState.withStep(stepIndex));
        }
    }

    private static int nextStepIndex(List<Command> macroCommands) {
        return macroCommands.isEmpty() ? 0 : macroCommands.get(macroCommands.size() - 1).step() + 1;
    }
}
