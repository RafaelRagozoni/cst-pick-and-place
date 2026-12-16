package agent;

import agent.credit.Forgetting;
import agent.sim.BridgeClient;
import com.google.gson.GsonBuilder;
import com.google.gson.JsonElement;
import com.google.gson.JsonObject;

import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.HashMap;
import java.util.Map;
import java.util.Set;

/**
 * Runs the agent against the simulation bridge, in the two phases of cap4 4.6.2.
 *
 * <pre>
 *   python3 coppelia_environment/bridge.py --log runs/C0_s1.jsonl.gz --condition C0   # CoppeliaSim open
 *   ./gradlew liveRun -PagentArgs="--condition C0 --seed 1 --emax 50 --eref 20 --selection ucb"
 *   python3 coppelia_environment/metrics.py runs/C0_s1.jsonl.gz
 * </pre>
 *
 * Phase 1 (bootstrap) runs with Effort's gain at zero until the first success, at most {@code emax}
 * episodes; Phase 2 (refinement) runs {@code eref} more with it raised. A run with no success in
 * Phase 1 has no Phase 2. Episode indices continue across phases, so the bridge's placements -- a
 * function of (seed, episode) -- are the same for every condition.
 *
 * <p>{@code --selection} (greedy, ucb, ucb:&lt;c&gt;, thompson; default greedy) picks the selection
 * mechanism; every logged step records it and the spread it used. C6 is the random baseline and
 * refuses any other. {@code --curiosity} (none, count, count:&lt;W&gt;, lp, lp:&lt;W&gt;; default none)
 * picks the Curiosity yield; every logged step records it and the yield's value.
 * {@code --task-stage-weight W} and {@code --context-prior-weight N} set the two weights of vault
 * spec CRE-01 (Config.taskStageWeight, contextPriorWeight; 0 turns each off), for the runs that
 * test one change without the other; agent.json records them either way. {@code --macro} (none, copy,
 * sum; default none) picks how a Task goal's steps become a macro (vault spec MAC-01,
 * Config.macroRule); C2, C4 and C6 refuse any but none. {@code --macro-challenger on} (off by default)
 * gives every starting point a challenger's slot, so a new macro competes with the current one
 * (vault spec MAC-02, Config.macroChallenger), and {@code --duel-next-stage on} lets the next stage
 * break a duel's tie before the credit (its amendment 1, Config.duelNextStage). {@code --chain-credit
 * on} (off by default) pays, when an episode ends, the chain of stage attempts that stayed standing,
 * each concluded stage paying the sets of the stages before it (vault spec COR-01,
 * Config.chainCredit). {@code --forgetting START,STEP,EVERY} (or
 * none, the default) makes the memory of an unused habit fade, and {@code --borrowed-weight-capped
 * true} caps the borrowed weight by what the lender knows (vault spec ENV-01, Config.forgetting and
 * borrowedWeightCapped). {@code --tension true} turns on the tension of finishing, a fifth drive
 * that pays the habit that finishes the task the part already done (vault spec TEN-01,
 * Config.tension; off by default). {@code --gripper-in-context} (none, credit, credit-and-novelty;
 * default none) puts the gripper's state -- open, closing, closed on nothing -- in the credit
 * context, and with credit-and-novelty in the Curiosity's bins too; {@code --context-value-discount
 * G} turns on the value of each context, a step's credit adding the value of where it ended, each
 * cycle discounted by G (1 for none); without it the value is off (vault spec VAL-01,
 * Config.gripperInContext and contextValueDiscount).
 *
 * <p>Checkpoints ({@link Checkpoint}): {@code --checkpoint FILE} saves the agent after every
 * episode, overwriting; {@code --keep-every N} also keeps a copy every N episodes beside it, in
 * {@code checkpoints/after-epNNNNNN.json.gz}; {@code --resume FILE} continues a run from one, with
 * the same condition, selection and seed, from the episode after it -- with a larger
 * {@code --emax}, a run that ended without success goes on looking for one.
 *
 * <p>{@code --describe FILE} writes what the run is, before its first episode: the effective Config,
 * every field and not only the ones given, and the bridge's handshake (success test, physics,
 * primitives, step limit). tools/run_live.py keeps it as agent.json beside the run's fingerprint.
 */
public final class AgentMain {

    public static void main(String[] args) {
        Map<String, String> a = parse(args);
        String host = a.getOrDefault("host", "127.0.0.1");
        int port = Integer.parseInt(a.getOrDefault("port", "5555"));
        Config cfg = Config.forCondition(a.getOrDefault("condition", "C0"));
        if (a.containsKey("selection")) {
            cfg.withSelection(a.get("selection"));
        }
        if (a.containsKey("curiosity")) {
            cfg.withCuriosity(a.get("curiosity"));
        }
        if (a.containsKey("task-stage-weight")) {
            cfg.taskStageWeight = Double.parseDouble(a.get("task-stage-weight"));
        }
        if (a.containsKey("context-prior-weight")) {
            cfg.contextPriorWeight = Double.parseDouble(a.get("context-prior-weight"));
        }
        if (a.containsKey("macro")) {
            cfg.withMacroRule(a.get("macro"));
        }
        if (a.containsKey("macro-challenger")) {
            cfg.macroChallenger = parseOnOff(a.get("macro-challenger"));
        }
        if (a.containsKey("duel-next-stage")) {
            cfg.duelNextStage = parseOnOff(a.get("duel-next-stage"));
        }
        if (a.containsKey("chain-credit")) {
            cfg.chainCredit = parseOnOff(a.get("chain-credit"));
        }
        if (a.containsKey("forgetting")) {
            Forgetting.byName(a.get("forgetting"));
            cfg.forgetting = a.get("forgetting");
        }
        if (a.containsKey("borrowed-weight-capped")) {
            cfg.borrowedWeightCapped = parseBoolean(a.get("borrowed-weight-capped"));
        }
        if (a.containsKey("tension")) {
            cfg.tension = parseBoolean(a.get("tension"));
        }
        if (a.containsKey("gripper-in-context")) {
            cfg.gripperInContext = a.get("gripper-in-context");
        }
        if (a.containsKey("context-value-discount")) {
            cfg.contextValueDiscount = Double.parseDouble(a.get("context-value-discount"));
        }
        cfg.validate();
        int seed = Integer.parseInt(a.getOrDefault("seed", "1"));
        int emax = Integer.parseInt(a.getOrDefault("emax", "50"));
        int eref = Integer.parseInt(a.getOrDefault("eref", "20"));

        Path checkpoint = a.containsKey("checkpoint") ? Path.of(a.get("checkpoint")) : null;
        int keepEvery = Integer.parseInt(a.getOrDefault("keep-every", "0"));

        int status = 0;
        try (BridgeClient bridge = new BridgeClient(host, port, 60000)) {
            JsonObject info = bridge.info();
            checkCondition(info, cfg.condition);
            if (a.containsKey("describe")) {
                write(Path.of(a.get("describe")), describe(cfg, info));
            }
            AgentMind m = new AgentMind(cfg, bridge, seed);
            System.out.printf("agent %s seed %d selection %s curiosity %s macro %s forgetting %s "
                    + "borrowed weight capped %s tension %s gripper in context %s context value "
                    + "discount %s chain credit %s: %d habits, step limit %d, log %s%n",
                    cfg.condition, seed, cfg.selection, cfg.curiosityYield, cfg.macroRule,
                    cfg.forgetting, cfg.borrowedWeightCapped, cfg.tension, cfg.gripperInContext,
                    cfg.contextValueOn() ? cfg.contextValueDiscount : "off",
                    cfg.chainCredit ? "d " + cfg.chainCreditStageStep + " f "
                            + cfg.chainCreditPassFraction : "off",
                    m.pool.getAllMemories().size(),
                    info.get("stepLimit").getAsInt(), str(info.get("log")));

            Checkpoint.Progress at = new Checkpoint.Progress(seed, 0, null);
            if (a.containsKey("resume")) {
                at = Checkpoint.restore(m, Checkpoint.read(Path.of(a.get("resume"))));
                if (at.seed() != seed) {
                    throw new IllegalArgumentException("the checkpoint is of seed " + at.seed()
                            + ", not " + seed + ": the cube placements would not continue");
                }
                System.out.printf("resumed from %s at episode %d, %s%n", a.get("resume"),
                        at.nextEpisode(), at.firstSuccess() == null ? "bootstrap"
                                : "refinement (first success at episode " + at.firstSuccess() + ")");
            }

            int episode = at.nextEpisode();
            Integer first = at.firstSuccess();
            boolean refining = first != null;
            for (; first == null && episode < emax; episode++) {
                AgentMind.EpisodeResult r = m.runEpisode(seed, episode);
                if (r.success()) {
                    first = episode;
                }
                print("bootstrap", r, save(m, seed, episode, first, checkpoint, keepEvery),
                        m.credit.lastChainPaidSummary());
            }
            if (first == null) {
                System.out.printf("no success within E_max = %d episodes: no refinement phase%n", emax);
            } else {
                if (!refining) {
                    System.out.printf("first success at episode %d; refinement for %d episodes%n",
                            first, eref);
                    m.enterRefinement();
                }
                for (; episode <= first + eref; episode++) {
                    AgentMind.EpisodeResult r = m.runEpisode(seed, episode);
                    print("refinement", r, save(m, seed, episode, first, checkpoint, keepEvery),
                            m.credit.lastChainPaidSummary());
                }
            }
            // The bridge finishes the run log only when it shuts down: a gzip left open is
            // unreadable. One bridge per run, so the run ends it -- unless asked not to.
            if (Boolean.parseBoolean(a.getOrDefault("shutdown", "true"))) {
                bridge.shutdown();
            }
        } catch (RuntimeException e) {
            e.printStackTrace();
            status = 1;
        }
        // CST codelets each own a java.util.Timer thread, which keeps the JVM alive.
        System.exit(status);
    }

    /** The run's effective Config and the bridge's handshake, as --describe writes them. */
    static JsonObject describe(Config cfg, JsonObject info) {
        JsonObject d = new JsonObject();
        d.add("config", Checkpoint.config(cfg));
        d.add("bridge", info);
        return d;
    }

    private static void write(Path file, JsonObject json) {
        try {
            Files.writeString(file, new GsonBuilder().setPrettyPrinting().serializeNulls()
                    .serializeSpecialFloatingPointValues().create().toJson(json));
        } catch (IOException e) {
            throw new UncheckedIOException("cannot write " + file, e);
        }
    }

    private static void checkCondition(JsonObject info, String condition) {
        JsonElement logged = info.get("condition");
        if (logged != null && !logged.isJsonNull() && !logged.getAsString().equals(condition)) {
            throw new IllegalStateException("the bridge logs condition " + logged.getAsString()
                    + " but the agent runs " + condition + ": the log would be mislabeled");
        }
    }

    /** Checkpoint after {@code episode}, if asked; returns the milliseconds it took (-1: none). */
    private static long save(AgentMind m, int seed, int episode, Integer first, Path checkpoint,
                             int keepEvery) {
        if (checkpoint == null) {
            return -1;
        }
        long t0 = System.nanoTime();
        Checkpoint.write(Checkpoint.of(m, new Checkpoint.Progress(seed, episode + 1, first)),
                checkpoint);
        if (keepEvery > 0 && (episode + 1) % keepEvery == 0) {
            Path kept = checkpoint.resolveSibling("checkpoints")
                    .resolve(String.format("after-ep%06d.json.gz", episode));
            try {
                Files.createDirectories(kept.getParent());
                Files.copy(checkpoint, kept, StandardCopyOption.REPLACE_EXISTING);
            } catch (IOException e) {
                throw new UncheckedIOException("cannot keep checkpoint " + kept, e);
            }
        }
        return (System.nanoTime() - t0) / 1_000_000;
    }

    /** One line per episode; {@code chainPaid} is empty unless the chain credit is on (COR-01). */
    private static void print(String phase, AgentMind.EpisodeResult r, long checkpointMs,
                              String chainPaid) {
        System.out.printf("  %-10s ep %3d  steps %4d  success %-5s  goals %s  pool %d%s%s%n", phase,
                r.episode(), r.steps(), r.success(), r.goalsMet(), r.poolSize(),
                checkpointMs < 0 ? "" : "  checkpoint " + checkpointMs + " ms",
                chainPaid.isEmpty() ? "" : "  " + chainPaid);
    }

    private static String str(JsonElement e) {
        return e == null || e.isJsonNull() ? "none" : e.getAsString();
    }

    /** Every flag main() reads. A name outside it is a typo, refused rather than ignored. */
    static final Set<String> FLAGS = Set.of("host", "port", "condition", "selection", "curiosity",
            "task-stage-weight", "context-prior-weight", "macro", "macro-challenger", "duel-next-stage", "chain-credit", "forgetting", "borrowed-weight-capped",
            "tension", "gripper-in-context", "context-value-discount", "seed", "emax", "eref",
            "checkpoint",
            "keep-every", "describe", "resume", "shutdown");

    /** "on" or "off" (vault spec MAC-02, D12), refusing anything else rather than reading it as off. */
    static boolean parseOnOff(String text) {
        if (!text.equals("on") && !text.equals("off")) {
            throw new IllegalArgumentException("expected on or off, got " + text);
        }
        return text.equals("on");
    }

    /** "true" or "false", refusing anything else rather than reading it as false. */
    static boolean parseBoolean(String text) {
        if (!text.equals("true") && !text.equals("false")) {
            throw new IllegalArgumentException("expected true or false, got " + text);
        }
        return Boolean.parseBoolean(text);
    }

    static Map<String, String> parse(String[] args) {
        Map<String, String> m = new HashMap<>();
        for (int i = 0; i < args.length; i++) {
            if (!args[i].startsWith("--") || i + 1 >= args.length) {
                throw new IllegalArgumentException("expected --name value pairs, got " + args[i]);
            }
            String name = args[i].substring(2);
            if (!FLAGS.contains(name)) {
                // Ignored, --context-prior-weigth 0 would run with the default and say nothing.
                throw new IllegalArgumentException("unknown flag --" + name + "; known: "
                        + new java.util.TreeSet<>(FLAGS));
            }
            m.put(name, args[++i]);
        }
        return m;
    }
}
