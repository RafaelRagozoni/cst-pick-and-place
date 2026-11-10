package agent.credit;

/**
 * How the memory of a habit left unused fades (vault spec ENV-01, D1): every episode a credit cell
 * (a habit under a context, its middle context or its total) goes without an execution multiplies
 * what it remembers by a factor. The factor starts at {@code startFactor} and drops by
 * {@code factorStep} every {@code stepEvery} episodes without use, so a short absence costs almost
 * nothing and a long one ends near forgetting. The floor of 0 is only a technical guard: the factor
 * never turns negative (D1, decided 2026-11-10).
 *
 * <p>What is left after {@code a} episodes without use is W(a) = f(1) * f(2) * ... * f(a), with
 * f(k) = max(0, startFactor - factorStep * floor((k - 1) / stepEvery)) and W(0) = 1. The value read
 * is the cell's mean times W(a), shrinking toward 0; its sum, executions and units weigh W(a) too,
 * so the certainty UCB sees fades, and an execution after the absence meets its old record weighing
 * W(a) and its own result weighing 1 (CreditTable#add).
 *
 * <p>What is left of a memory after so many episodes without use (D4: the numbers are the command
 * line's, --forgetting START,STEP,EVERY; off by default):
 * <pre>
 *   START, STEP, EVERY        after 100   after 200   after 300   after 500
 *   off (1, 0, any)             1           1           1           1
 *   0.999, 0.001, 5             0.35        0.02        ~0          ~0
 *   0.999, 0.001, 10            0.58        0.12        0.01        ~0
 *   0.999, 0.001, 20            0.74        0.33        0.09        0.001
 *   0.995, 0,     any           0.61        0.37        0.22        0.08    (a constant factor)
 * </pre>
 * In the decision the spec was built on (C4 seed 1, release with the cube, the open at -0.18), the
 * open would be chosen again after ~250 episodes without use with 0.999, 0.001, 10 and the borrowed
 * weight capped (D2), ~310 without the cap, ~640 with a constant 0.995.
 */
public final class Forgetting {

    /** Nothing fades: the agent before ENV-01. */
    public static final Forgetting NONE = new Forgetting(1.0, 0.0, 1);

    /** Below this, what is left is taken as nothing: the table stops there and W is 0 beyond. */
    private static final double NOTHING_LEFT = 1e-300;

    private final double startFactor;
    private final double factorStep;
    private final int stepEvery;
    /** W(a) for a = 0 .. length - 1; 0 beyond. Built once: codelets read it from their own threads. */
    private final double[] weightByEpisodesWithoutUse;

    public Forgetting(double startFactor, double factorStep, int stepEvery) {
        if (!(startFactor > 0.0 && startFactor <= 1.0)) {
            throw new IllegalArgumentException("forgetting start factor needs 0 < f <= 1, got "
                    + startFactor);
        }
        if (!(factorStep >= 0.0 && factorStep < 1.0)) {
            throw new IllegalArgumentException("forgetting factor step needs 0 <= d < 1, got "
                    + factorStep);
        }
        if (stepEvery < 1) {
            throw new IllegalArgumentException("forgetting step every needs >= 1 episode, got "
                    + stepEvery);
        }
        this.startFactor = startFactor;
        this.factorStep = factorStep;
        this.stepEvery = stepEvery;
        this.weightByEpisodesWithoutUse = isOff() ? new double[]{1.0} : table(startFactor, factorStep,
                stepEvery);
    }

    /** "START,STEP,EVERY" as on the command line, or "none". */
    public static Forgetting byName(String name) {
        if (name.equals("none")) {
            return NONE;
        }
        String[] parts = name.split(",");
        if (parts.length != 3) {
            throw new IllegalArgumentException("forgetting needs START,STEP,EVERY (e.g. 0.999,0.001,10)"
                    + " or none, got " + name);
        }
        return new Forgetting(Double.parseDouble(parts[0]), Double.parseDouble(parts[1]),
                Integer.parseInt(parts[2]));
    }

    private static double[] table(double startFactor, double factorStep, int stepEvery) {
        java.util.List<Double> weights = new java.util.ArrayList<>();
        double weight = 1.0;
        weights.add(weight);
        for (int episodeWithoutUse = 1; ; episodeWithoutUse++) {
            double factor = Math.max(0.0,
                    startFactor - factorStep * ((episodeWithoutUse - 1) / stepEvery));
            weight *= factor;
            if (weight < NOTHING_LEFT) {
                break;
            }
            weights.add(weight);
        }
        double[] out = new double[weights.size()];
        for (int i = 0; i < out.length; i++) {
            out[i] = weights.get(i);
        }
        return out;
    }

    /** Whether nothing fades: start factor 1 and no step. */
    public boolean isOff() {
        return startFactor == 1.0 && factorStep == 0.0;
    }

    /**
     * W(a): what is left of a memory after {@code episodesWithoutUse} episodes without an execution;
     * 1 at 0 and always when off, 0 once less than {@link #NOTHING_LEFT} would be left.
     */
    public double weightAfter(int episodesWithoutUse) {
        if (episodesWithoutUse <= 0 || isOff()) {
            return 1.0;
        }
        return episodesWithoutUse < weightByEpisodesWithoutUse.length
                ? weightByEpisodesWithoutUse[episodesWithoutUse] : 0.0;
    }

    @Override
    public String toString() {
        return isOff() ? "none" : startFactor + "," + factorStep + "," + stepEvery;
    }
}
