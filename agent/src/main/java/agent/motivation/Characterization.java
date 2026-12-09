package agent.motivation;

import agent.sim.Observation;

/**
 * The behavior characterization b of cap4 4.3.1: task space (end-effector and cube positions),
 * augmented with the salient-event dimensions -- gripper holding, contact, cube displacement.
 *
 * <p>The bins are exactly {@code metrics.characterise}'s, so the region the Curiosity drive calls
 * novel and the region metric 5 (state-space coverage) counts as visited are the same thing;
 * {@code CharacterizationParityTest} holds the two together. The same bin key is the state s under
 * which credit is recorded (cap4 4.3.4).
 *
 * <p>The continuous vector, used for novelty distances, is in bin units, so 1.0 means "one bin away"
 * on every axis. The two event flags are scaled by {@code salience} bins: an event switching on
 * counts as that many bins of movement, which is what makes first contact or first lift register as
 * a large novelty. That weight is a designed inductive bias, present in every condition (cap4 4.3.1).
 *
 * <p>With the gripper (vault spec VAL-01, G2) the bin gains the gripper's state, read from the body:
 * open (commanded open), closing (commanded closed, the fingers more than
 * {@link #CLOSED_EMPTY_WIDTH} apart, or holding the cube) or closed on nothing. In the key it is a
 * "g" field after the others, so CreditTable.middleContext still finds "h" first; in the vector,
 * one dimension that each change of state moves by {@code salience} bins, as an event does.
 */
public final class Characterization {

    public static final double POS_BIN = 0.05;
    public static final double DISP_BIN = 0.02;
    public static final int DIMS = 9;
    /**
     * Widest the fingers stay when they close on nothing (vault spec VAL-01, D6): closed empty they
     * rest at 0.45 cm, on the cube at ~5 cm, open at 10.5 cm (grasp_rule.py). A measure of the body,
     * not of the task.
     */
    public static final double CLOSED_EMPTY_WIDTH = 0.02;
    public static final char GRIPPER_OPEN = 'a';
    public static final char GRIPPER_CLOSING = 'f';
    public static final char GRIPPER_CLOSED_EMPTY = 'v';

    private Characterization() {
    }

    /** metrics.characterise as a flat int vector: eef bins (3), cube bins (3), holding, contact, disp. */
    public static int[] bins(Observation o) {
        double[] e = o.eefPos();
        double[] c = o.cubePos();
        return new int[]{
                (int) Math.floor(e[0] / POS_BIN), (int) Math.floor(e[1] / POS_BIN),
                (int) Math.floor(e[2] / POS_BIN),
                (int) Math.floor(c[0] / POS_BIN), (int) Math.floor(c[1] / POS_BIN),
                (int) Math.floor(c[2] / POS_BIN),
                o.holding() ? 1 : 0, o.contact() ? 1 : 0,
                (int) (o.cubeDisplacement() / DISP_BIN),
        };
    }

    /** The bin as a map key and as the state s. Never parses as a number (Idea would convert it). */
    public static String key(Observation o) {
        int[] b = bins(o);
        return "e" + b[0] + "," + b[1] + "," + b[2] + "c" + b[3] + "," + b[4] + "," + b[5]
                + "h" + b[6] + "k" + b[7] + "d" + b[8];
    }

    /** {@link #key(Observation)}, with the gripper's state as a last "g" field when asked (VAL-01). */
    public static String key(Observation o, boolean withGripper) {
        return withGripper ? key(o) + "g" + gripperState(o) : key(o);
    }

    /**
     * The gripper's state of vault spec VAL-01 (G2, D6): {@link #GRIPPER_OPEN} while commanded open,
     * however far the fingers still are from it; {@link #GRIPPER_CLOSING} while commanded closed with
     * the fingers more than {@link #CLOSED_EMPTY_WIDTH} apart, or holding the cube;
     * {@link #GRIPPER_CLOSED_EMPTY} once they closed on nothing. metrics.gripper_state is the twin.
     */
    public static char gripperState(Observation o) {
        if (o.gripperOpen()) {
            return GRIPPER_OPEN;
        }
        return o.holding() || o.gripperWidth() > CLOSED_EMPTY_WIDTH ? GRIPPER_CLOSING
                : GRIPPER_CLOSED_EMPTY;
    }

    /** The gripper's state as one novelty dimension: open 0, closing 1, closed on nothing 2. */
    static int gripperStateIndex(Observation o) {
        char state = gripperState(o);
        return state == GRIPPER_OPEN ? 0 : state == GRIPPER_CLOSING ? 1 : 2;
    }

    /** {@link #vector(Observation, double)}, with the gripper's state as a last dimension (VAL-01). */
    public static double[] vector(Observation o, double salience, boolean withGripper) {
        double[] base = vector(o, salience);
        if (!withGripper) {
            return base;
        }
        double[] out = java.util.Arrays.copyOf(base, base.length + 1);
        out[base.length] = salience * gripperStateIndex(o);
        return out;
    }

    /** b in bin units, for distances. */
    public static double[] vector(Observation o, double salience) {
        double[] e = o.eefPos();
        double[] c = o.cubePos();
        return new double[]{
                e[0] / POS_BIN, e[1] / POS_BIN, e[2] / POS_BIN,
                c[0] / POS_BIN, c[1] / POS_BIN, c[2] / POS_BIN,
                o.holding() ? salience : 0.0, o.contact() ? salience : 0.0,
                o.cubeDisplacement() / DISP_BIN,
        };
    }
}
