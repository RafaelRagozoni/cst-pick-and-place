package agent.credit;

import agent.Checkpoint;
import agent.motivation.Drives;
import com.google.gson.JsonArray;
import com.google.gson.JsonElement;
import com.google.gson.JsonObject;

import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.Map;
import java.util.Set;

/**
 * Accumulated per-drive credit, the content of CreditMO (cap4 4.3.4). Written only by Credit
 * Assignment; the HabitLearner reads the habits marked dirty and copies their snapshots into the
 * HabitPool.
 *
 * <p>Credit is never collapsed here: every cell keeps one sum per drive (late fusion). Collapsing
 * into one score happens only in the Behavior Generator, weighted by the drive levels of the moment.
 */
public final class CreditTable {

    /**
     * Credit under one key: the sum per drive, the executions ({@code count}, what UCB's bonus
     * weighs) and the units they took ({@code units}, what the per-execution mean divides by; vault
     * spec MAC-01, emenda 1, E2). A primitive's execution is one unit, so for it the two agree; a
     * macro's is the ticks its joints turned plus one per gripper command (ExecutionBuffer.Step#units),
     * so its mean is credit per unit, comparable with a primitive's.
     */
    static final class Cell {
        final double[] sum = new double[Drives.N];
        /** Executions ever, never faded: whether the habit ran here at all, and the run log's count. */
        long count;
        double units;
        /**
         * Executions with each old one weighing what is left of it (vault spec ENV-01): what UCB's
         * count and the borrowed weight read while forgetting is on. Equal to {@code count} while it
         * is off, and then never saved.
         */
        double agedCount;
        /** The episode this cell's memory was last brought up to date in; -1 while forgetting is off. */
        int lastUseEpisode = -1;

        Cell copy() {
            Cell c = new Cell();
            System.arraycopy(sum, 0, c.sum, 0, sum.length);
            c.count = count;
            c.units = units;
            c.agedCount = agedCount;
            c.lastUseEpisode = lastUseEpisode;
            return c;
        }

        /**
         * {@code units} only where it differs from {@code count}, and ENV-01's two fields only while
         * forgetting is on: a run without macros and without forgetting saves as before.
         */
        JsonObject state() {
            JsonObject s = new JsonObject();
            s.add("sum", Checkpoint.array(sum));
            s.addProperty("count", count);
            if (units != count) {
                s.addProperty("units", units);
            }
            if (agedCount != count) {
                s.addProperty("agedCount", agedCount);
            }
            if (lastUseEpisode >= 0) {
                s.addProperty("lastUseEpisode", lastUseEpisode);
            }
            return s;
        }

        static Cell of(JsonObject s) {
            Cell c = new Cell();
            System.arraycopy(Checkpoint.doubles(s.get("sum")), 0, c.sum, 0, Drives.N);
            c.count = s.get("count").getAsLong();
            c.units = s.has("units") ? s.get("units").getAsDouble() : c.count;
            c.agedCount = s.has("agedCount") ? s.get("agedCount").getAsDouble() : c.count;
            c.lastUseEpisode = s.has("lastUseEpisode") ? s.get("lastUseEpisode").getAsInt() : -1;
            return c;
        }

        /**
         * Bring the memory up to {@code episode} (vault spec ENV-01): after a episodes without use,
         * the sum, units and aged executions weigh W(a), so what arrives now weighs 1 beside them.
         * Executions ever ({@code count}) do not fade. Nothing happens while forgetting is off.
         */
        void bringUpTo(int episode, Forgetting forgetting) {
            if (forgetting.isOff()) {
                return;
            }
            if (lastUseEpisode >= 0 && lastUseEpisode < episode) {
                double weightLeft = forgetting.weightAfter(episode - lastUseEpisode);
                for (int d = 0; d < Drives.N; d++) {
                    sum[d] *= weightLeft;
                }
                units *= weightLeft;
                agedCount *= weightLeft;
            }
            lastUseEpisode = Math.max(lastUseEpisode, episode);
        }

        /** What is left of this cell's memory at {@code episode}: W(episodes since its last use). */
        double weightLeftAt(int episode, Forgetting forgetting) {
            if (forgetting.isOff() || lastUseEpisode < 0) {
                return 1.0;
            }
            return forgetting.weightAfter(episode - lastUseEpisode);
        }

        /** What a mean divides by: the units, or the executions where none were recorded. */
        double denominator() {
            return units > 0.0 ? units : count;
        }
    }

    /**
     * The credit of each finished execution of one habit, as running statistics (Welford): how much
     * one execution's credit varies, which is what UCB and Thompson need to know how far to trust a
     * mean. An execution's credit keeps arriving through its trace after it ends, so it is one sample
     * only once it is complete: when the habit runs again (its trace restarts) or the episode ends.
     */
    static final class Samples {
        long n;
        final double[] mean = new double[Drives.N];
        /** Sum of outer products of deviations from the mean: covariance * (n - 1). */
        final double[][] scatter = new double[Drives.N][Drives.N];

        void add(double[] x) {
            n++;
            double[] before = new double[Drives.N];
            for (int d = 0; d < Drives.N; d++) {
                before[d] = x[d] - mean[d];
                mean[d] += before[d] / n;
            }
            for (int i = 0; i < Drives.N; i++) {
                for (int j = 0; j < Drives.N; j++) {
                    scatter[i][j] += before[i] * (x[j] - mean[j]);
                }
            }
        }

        double[][] scatterCopy() {
            double[][] c = new double[Drives.N][];
            for (int i = 0; i < Drives.N; i++) {
                c[i] = scatter[i].clone();
            }
            return c;
        }
    }

    private static final class Row {
        final Cell total = new Cell();
        final Map<String, Cell> byContext = new HashMap<>();
        /** The same credit under each middle context (#middleContext), what a context borrows. */
        final Map<String, Cell> byMiddle = new HashMap<>();
        final Samples samples = new Samples();
        /** Credit of the execution still receiving it, or null. */
        double[] open;
        /** Units of that execution so far: its sample is credit per unit. */
        double openUnits;
    }

    private final Map<String, Row> rows = new LinkedHashMap<>();
    /**
     * The value of each context (vault spec VAL-01, V1): the mean of what followed the steps chosen
     * there until their episode ended, whatever the habit (D12). Kept as credit cells, so it ages with
     * forgetting like the credit does and adds no rate to tune (D9). Empty while the context value is
     * off.
     */
    private final Map<String, Cell> contextValues = new LinkedHashMap<>();
    private final Set<String> dirty = new LinkedHashSet<>();
    private long version;
    /** How an unused habit's memory fades (vault spec ENV-01); NONE, the agent before it. */
    private final Forgetting forgetting;
    /** The episode credit arrives in now, which a cell's memory is brought up to (ENV-01). */
    private int currentEpisode;

    /** A table whose memory never fades: the agent before ENV-01. */
    public CreditTable() {
        this(Forgetting.NONE);
    }

    public CreditTable(Forgetting forgetting) {
        this.forgetting = forgetting;
    }

    /** The episode the credit that follows belongs to (CreditAssignmentCodelet, every cycle). */
    public void setCurrentEpisode(int episode) {
        currentEpisode = episode;
    }

    /** The context key credit is recorded under: goal g and state bin s. */
    public static String context(String goal, String stateKey) {
        return goal + "|" + stateKey;
    }

    /**
     * The coarser context a context borrows from (vault spec CRE-01): the same goal, and whether the
     * hand holds the cube -- Characterization.key's "h" flag, read back from the key, so nothing new
     * travels from the Behavior Generator to here. With the Task holding the goal, the goal is the
     * stage, so "transport, holding" sets opening on the way apart from "release, holding". A
     * context with no such flag (hand-made in a test) is its own middle.
     */
    public static String middleContext(String context) {
        int bar = context.indexOf('|');
        if (bar < 0) {
            return context;
        }
        int holdingFlag = context.indexOf('h', bar + 1);
        if (holdingFlag < 0 || holdingFlag + 1 >= context.length()) {
            return context;
        }
        return context.substring(0, bar) + "|h" + context.charAt(holdingFlag + 1);
    }

    /**
     * Whether the hand holds the cube in this context: its middle context ends in "h1". Only such a
     * context borrows (vault spec CRE-01, amended 2026-10-28). Letting go of the cube drops it
     * wherever the arm is, so a habit's record with the cube held elsewhere tells about it here.
     * Without the cube, which move helps depends on where the arm is, and UCB's draw among the habits
     * not yet run in the bin is what explored: borrowing there too, the draws ended and 7 of 9 P1
     * seeds never reached a first success. A context with no "h" flag holds nothing.
     */
    public static boolean holdsTheCube(String context) {
        return middleContext(context).endsWith("|h1");
    }

    /**
     * Credit {@code weight * delta} to the habit under {@code context}. {@code execution} marks the
     * start of one execution of the habit, which UCB counts; it is one unit, as a primitive's is.
     */
    public void add(String habit, String context, double[] delta, double weight, boolean execution) {
        add(habit, context, delta, weight, execution, execution ? 1.0 : 0.0);
    }

    /**
     * As {@link #add(String, String, double[], double, boolean)}, adding {@code units} to what the
     * mean divides by: a macro's own steps bring their units as they arrive (vault spec MAC-01,
     * emenda 1, E2); credit reaching a habit through its trace brings none.
     */
    public void add(String habit, String context, double[] delta, double weight, boolean execution,
                    double units) {
        Row r = rows.computeIfAbsent(habit, h -> new Row());
        Cell c = r.byContext.computeIfAbsent(context, k -> new Cell());
        Cell middle = r.byMiddle.computeIfAbsent(middleContext(context), k -> new Cell());
        r.total.bringUpTo(currentEpisode, forgetting);
        c.bringUpTo(currentEpisode, forgetting);
        middle.bringUpTo(currentEpisode, forgetting);
        for (int d = 0; d < Drives.N; d++) {
            r.total.sum[d] += weight * delta[d];
            c.sum[d] += weight * delta[d];
            middle.sum[d] += weight * delta[d];
        }
        if (execution) {
            r.total.count++;
            c.count++;
            middle.count++;
            r.total.agedCount++;
            c.agedCount++;
            middle.agedCount++;
            close(r);
            r.open = new double[Drives.N];
            r.openUnits = 0.0;
        }
        if (units > 0.0) {
            r.total.units += units;
            c.units += units;
            middle.units += units;
            if (r.open != null) {
                r.openUnits += units;
            }
        }
        if (r.open != null) {
            for (int d = 0; d < Drives.N; d++) {
                r.open[d] += weight * delta[d];
            }
        }
        dirty.add(habit);
        version++;
    }

    /**
     * The value of {@code context} per drive (vault spec VAL-01): the mean of the samples recorded
     * there, zero where none was. Forgetting scales a cell's sum and units alike, so the mean reads
     * the same whatever episode it is read in.
     */
    public double[] contextValue(String context) {
        double[] value = new double[Drives.N];
        Cell cell = contextValues.get(context);
        if (cell == null || cell.denominator() <= 0.0) {
            return value;
        }
        for (int d = 0; d < Drives.N; d++) {
            value[d] = cell.sum[d] / cell.denominator();
        }
        return value;
    }

    /** What followed one step joins the value of the context it was chosen in (VAL-01, D12). */
    public void addContextValueSample(String context, double[] target) {
        Cell cell = contextValues.computeIfAbsent(context, k -> new Cell());
        cell.bringUpTo(currentEpisode, forgetting);
        for (int d = 0; d < Drives.N; d++) {
            cell.sum[d] += target[d];
        }
        cell.count++;
        cell.agedCount++;
        cell.units += 1.0;
    }

    /** The contexts that have a value, for tests and the run log. */
    public Set<String> valuedContexts() {
        return contextValues.keySet();
    }

    /** The episode ended: no more credit reaches any execution in it, so each one is a sample. */
    public void closeExecutions() {
        for (Map.Entry<String, Row> e : rows.entrySet()) {
            if (e.getValue().open != null) {
                close(e.getValue());
                dirty.add(e.getKey());
                version++;
            }
        }
    }

    /** One finished execution becomes one sample: its credit per unit (one unit for a primitive). */
    private static void close(Row r) {
        if (r.open != null) {
            double[] sample = r.open;
            if (r.openUnits > 0.0 && r.openUnits != 1.0) {
                sample = new double[Drives.N];
                for (int d = 0; d < Drives.N; d++) {
                    sample[d] = r.open[d] / r.openUnits;
                }
            }
            r.samples.add(sample);
            r.open = null;
            r.openUnits = 0.0;
        }
    }

    public CreditSnapshot snapshot(String habit) {
        Row r = rows.get(habit);
        if (r == null) {
            return CreditSnapshot.EMPTY;
        }
        return new CreditSnapshot(r.total.copy(), copy(r.byContext), copy(r.byMiddle), r.samples.n,
                r.samples.mean.clone(), r.samples.scatterCopy(), forgetting);
    }

    private static Map<String, Cell> copy(Map<String, Cell> cells) {
        Map<String, Cell> out = new HashMap<>(cells.size() * 2);
        for (Map.Entry<String, Cell> e : cells.entrySet()) {
            out.put(e.getKey(), e.getValue().copy());
        }
        return out;
    }

    /** Habits whose credit changed since the last call; clears the set. */
    public Set<String> drainDirty() {
        Set<String> out = new LinkedHashSet<>(dirty);
        dirty.clear();
        return out;
    }

    public long version() {
        return version;
    }

    public Set<String> habits() {
        return rows.keySet();
    }

    /** Everything, for a checkpoint. Only between episodes: an open execution is mid-credit. */
    public JsonObject state() {
        JsonObject out = new JsonObject();
        for (Map.Entry<String, Row> e : rows.entrySet()) {
            Row r = e.getValue();
            if (r.open != null) {
                throw new IllegalStateException(e.getKey() + " has an execution still receiving "
                        + "credit: checkpoint between episodes");
            }
            JsonObject contexts = new JsonObject();
            for (Map.Entry<String, Cell> c : r.byContext.entrySet()) {
                contexts.add(c.getKey(), c.getValue().state());
            }
            // Saved, not summed again from the contexts on restore: a sum in another order is
            // another double, and the resumed run would part from the one that never stopped.
            JsonObject middles = new JsonObject();
            for (Map.Entry<String, Cell> c : r.byMiddle.entrySet()) {
                middles.add(c.getKey(), c.getValue().state());
            }
            JsonArray scatter = new JsonArray();
            for (double[] row : r.samples.scatter) {
                scatter.add(Checkpoint.array(row));
            }
            JsonObject samples = new JsonObject();
            samples.addProperty("n", r.samples.n);
            samples.add("mean", Checkpoint.array(r.samples.mean));
            samples.add("scatter", scatter);
            JsonObject row = new JsonObject();
            row.add("total", r.total.state());
            row.add("contexts", contexts);
            row.add("middles", middles);
            row.add("samples", samples);
            out.add(e.getKey(), row);
        }
        JsonObject s = new JsonObject();
        s.addProperty("version", version);
        s.add("rows", out);
        if (!contextValues.isEmpty()) {
            // Only with the context value on (VAL-01): a run without it saves what it saved.
            JsonObject values = new JsonObject();
            for (Map.Entry<String, Cell> c : contextValues.entrySet()) {
                values.add(c.getKey(), c.getValue().state());
            }
            s.add("values", values);
        }
        return s;
    }

    public void restore(JsonObject s) {
        rows.clear();
        dirty.clear();
        contextValues.clear();
        if (s.has("values")) {
            for (Map.Entry<String, JsonElement> c : s.getAsJsonObject("values").entrySet()) {
                contextValues.put(c.getKey(), Cell.of(c.getValue().getAsJsonObject()));
            }
        }
        for (Map.Entry<String, JsonElement> e : s.getAsJsonObject("rows").entrySet()) {
            JsonObject row = e.getValue().getAsJsonObject();
            Row r = new Row();
            Cell total = Cell.of(row.getAsJsonObject("total"));
            System.arraycopy(total.sum, 0, r.total.sum, 0, Drives.N);
            r.total.count = total.count;
            r.total.units = total.units;
            r.total.agedCount = total.agedCount;
            r.total.lastUseEpisode = total.lastUseEpisode;
            for (Map.Entry<String, JsonElement> c : row.getAsJsonObject("contexts").entrySet()) {
                r.byContext.put(c.getKey(), Cell.of(c.getValue().getAsJsonObject()));
            }
            for (Map.Entry<String, JsonElement> c : row.getAsJsonObject("middles").entrySet()) {
                r.byMiddle.put(c.getKey(), Cell.of(c.getValue().getAsJsonObject()));
            }
            JsonObject samples = row.getAsJsonObject("samples");
            r.samples.n = samples.get("n").getAsLong();
            System.arraycopy(Checkpoint.doubles(samples.get("mean")), 0, r.samples.mean, 0, Drives.N);
            JsonArray scatter = samples.getAsJsonArray("scatter");
            for (int i = 0; i < Drives.N; i++) {
                System.arraycopy(Checkpoint.doubles(scatter.get(i)), 0, r.samples.scatter[i], 0,
                        Drives.N);
            }
            rows.put(e.getKey(), r);
        }
        version = s.get("version").getAsLong();
    }
}
