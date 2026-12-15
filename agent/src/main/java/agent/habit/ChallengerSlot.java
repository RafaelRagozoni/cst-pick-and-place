package agent.habit;

import com.google.gson.JsonArray;
import com.google.gson.JsonElement;
import com.google.gson.JsonObject;

import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Deque;
import java.util.List;

/**
 * What one starting point (a macro's initiation) holds under vault spec MAC-02, "a vaga de
 * desafiante": the current macro, at most one challenger, at most one waiting macro ("próximo") and
 * the losers it still remembers. The HabitLearner owns one per starting point that has a current
 * macro and does the pool's side (creating, retiring); this class keeps the state, the duel's
 * arithmetic and the checkpoint form, so they can be tested alone.
 */
public final class ChallengerSlot {

    /** D9: the challenger's uses before the duel is decided. */
    public static final int USES_PER_DUEL = 10;
    /** D9: a difference of at most 1 completion in 10 is a tie, decided by credit. */
    public static final double TIE_MARGIN = 1.0 / USES_PER_DUEL;
    /** D10: visits to the starting point after a duel before the slot opens again. */
    public static final int COOLDOWN_VISITS = 20;
    /** D8: losers remembered at once; past it the oldest is forgotten. */
    public static final int MAX_LOSERS = 20;
    /** D10: a loser is forgotten once what is left of its memory falls below this. */
    public static final double LOSER_FORGOTTEN_BELOW = 0.1;

    /** A macro born while the slot was taken: its commands wait, not in the pool, never run (D5). */
    public record WaitingMacro(List<Command> commands, List<String> parents, int stretchSteps,
                               double stretchUnits, int episode) {
    }

    /** A macro that lost a duel, with the visits to its starting point since it lost (D4, D7). */
    public static final class Loser {
        public final String macroId;
        public final List<Command> commands;
        public int visitsSinceLoss;

        public Loser(String macroId, List<Command> commands, int visitsSinceLoss) {
            this.macroId = macroId;
            this.commands = List.copyOf(commands);
            this.visitsSinceLoss = visitsSinceLoss;
        }
    }

    /** Who won a duel and why: "stage" (more completions) or "credit" (a tie broken by credit). */
    public record DuelOutcome(boolean challengerWins, String decidedBy, int challengerCompletions,
                              int challengerUses, int currentCompletions, int currentUses) {
    }

    public String currentMacroId;
    public String challengerMacroId;
    public WaitingMacro waiting;
    public final List<Loser> losers = new ArrayList<>();
    public int cooldownVisitsLeft;
    /** The last episode counted as a visit here (a decision made in this starting point). */
    public int lastVisitedEpisode = -1;
    /** Whether each of the challenger's uses completed the stage, oldest first. */
    public final List<Boolean> challengerOutcomes = new ArrayList<>();
    /** The current macro's uses while a challenger holds the slot. */
    public final List<Boolean> currentOutcomesDuringDuel = new ArrayList<>();
    /** The current macro's last uses outside a duel, at most USES_PER_DUEL, oldest first. */
    public final Deque<Boolean> currentRecentOutcomes = new ArrayDeque<>();

    public ChallengerSlot(String currentMacroId) {
        this.currentMacroId = currentMacroId;
    }

    /** Whether a new macro may become the challenger now (D2, D3). */
    public boolean slotOpen() {
        return challengerMacroId == null && cooldownVisitsLeft == 0;
    }

    /** One use of the current macro, wherever it falls (during a duel or not). */
    public void recordCurrentUse(boolean completed) {
        if (challengerMacroId != null) {
            currentOutcomesDuringDuel.add(completed);
        } else {
            pushRecent(completed);
        }
    }

    private void pushRecent(boolean completed) {
        currentRecentOutcomes.addLast(completed);
        while (currentRecentOutcomes.size() > USES_PER_DUEL) {
            currentRecentOutcomes.removeFirst();
        }
    }

    /**
     * The current macro's sample for the duel (D9): its uses during the duel, completed with its
     * latest uses before it up to USES_PER_DUEL when the duel gave it fewer.
     */
    public List<Boolean> currentSample() {
        List<Boolean> sample = new ArrayList<>(currentOutcomesDuringDuel);
        List<Boolean> before = new ArrayList<>(currentRecentOutcomes);
        for (int i = before.size() - 1; i >= 0 && sample.size() < USES_PER_DUEL; i--) {
            sample.add(0, before.get(i));
        }
        return sample;
    }

    /**
     * D9: the share of uses that completed the stage decides; within TIE_MARGIN, or when the current
     * macro has no use to compare, the credit without Curiosity decides, the current macro keeping
     * the slot on an exact tie.
     */
    public static DuelOutcome decide(List<Boolean> challengerUses, List<Boolean> currentUses,
                                     double challengerCredit, double currentCredit) {
        int challengerCompleted = completions(challengerUses);
        int currentCompleted = completions(currentUses);
        if (!currentUses.isEmpty() && !challengerUses.isEmpty()) {
            double challengerRate = (double) challengerCompleted / challengerUses.size();
            double currentRate = (double) currentCompleted / currentUses.size();
            if (Math.abs(challengerRate - currentRate) > TIE_MARGIN + 1e-9) {
                return new DuelOutcome(challengerRate > currentRate, "stage", challengerCompleted,
                        challengerUses.size(), currentCompleted, currentUses.size());
            }
        }
        return new DuelOutcome(challengerCredit > currentCredit, "credit", challengerCompleted,
                challengerUses.size(), currentCompleted, currentUses.size());
    }

    private static int completions(List<Boolean> uses) {
        int completed = 0;
        for (boolean use : uses) {
            if (use) {
                completed++;
            }
        }
        return completed;
    }

    /**
     * After a duel: the winner is the current macro, the loser joins the losers (the oldest goes
     * when there are more than MAX_LOSERS; returned so it can be logged), the cooldown starts.
     */
    public Loser settle(DuelOutcome outcome, List<Command> loserCommands) {
        String loserId = outcome.challengerWins() ? currentMacroId : challengerMacroId;
        List<Boolean> winnerOutcomes = outcome.challengerWins() ? new ArrayList<>(challengerOutcomes)
                : currentSampleAndDuel();
        if (outcome.challengerWins()) {
            currentMacroId = challengerMacroId;
        }
        challengerMacroId = null;
        challengerOutcomes.clear();
        currentOutcomesDuringDuel.clear();
        currentRecentOutcomes.clear();
        winnerOutcomes.forEach(this::pushRecent);
        cooldownVisitsLeft = COOLDOWN_VISITS;
        losers.add(new Loser(loserId, loserCommands, 0));
        return losers.size() > MAX_LOSERS ? losers.remove(0) : null;
    }

    private List<Boolean> currentSampleAndDuel() {
        List<Boolean> all = new ArrayList<>(currentRecentOutcomes);
        all.addAll(currentOutcomesDuringDuel);
        return all;
    }

    public Loser loserWithCommands(List<Command> commands) {
        for (Loser loser : losers) {
            if (loser.commands.equals(commands)) {
                return loser;
            }
        }
        return null;
    }

    // --- checkpoint -------------------------------------------------------------------------------

    public JsonObject toJson() {
        JsonObject slotJson = new JsonObject();
        slotJson.addProperty("current", currentMacroId);
        slotJson.addProperty("challenger", challengerMacroId);
        if (waiting != null) {
            JsonObject waitingJson = new JsonObject();
            waitingJson.add("commands", HabitIdeas.toJson(waiting.commands()));
            JsonArray parents = new JsonArray();
            waiting.parents().forEach(parents::add);
            waitingJson.add("parents", parents);
            waitingJson.addProperty("stretchSteps", waiting.stretchSteps());
            waitingJson.addProperty("stretchUnits", waiting.stretchUnits());
            waitingJson.addProperty("episode", waiting.episode());
            slotJson.add("waiting", waitingJson);
        }
        JsonArray losersJson = new JsonArray();
        for (Loser loser : losers) {
            JsonObject loserJson = new JsonObject();
            loserJson.addProperty("id", loser.macroId);
            loserJson.add("commands", HabitIdeas.toJson(loser.commands));
            loserJson.addProperty("visitsSinceLoss", loser.visitsSinceLoss);
            losersJson.add(loserJson);
        }
        slotJson.add("losers", losersJson);
        slotJson.addProperty("cooldownVisitsLeft", cooldownVisitsLeft);
        slotJson.addProperty("lastVisitedEpisode", lastVisitedEpisode);
        slotJson.add("challengerOutcomes", booleans(challengerOutcomes));
        slotJson.add("currentOutcomesDuringDuel", booleans(currentOutcomesDuringDuel));
        slotJson.add("currentRecentOutcomes", booleans(currentRecentOutcomes));
        return slotJson;
    }

    public static ChallengerSlot fromJson(JsonObject slotJson) {
        ChallengerSlot slot = new ChallengerSlot(slotJson.get("current").getAsString());
        JsonElement challenger = slotJson.get("challenger");
        slot.challengerMacroId = challenger == null || challenger.isJsonNull() ? null
                : challenger.getAsString();
        if (slotJson.has("waiting")) {
            JsonObject waitingJson = slotJson.getAsJsonObject("waiting");
            List<String> parents = new ArrayList<>();
            waitingJson.getAsJsonArray("parents").forEach(parent -> parents.add(parent.getAsString()));
            slot.waiting = new WaitingMacro(commands(waitingJson.getAsJsonArray("commands")), parents,
                    waitingJson.get("stretchSteps").getAsInt(),
                    waitingJson.get("stretchUnits").getAsDouble(),
                    waitingJson.get("episode").getAsInt());
        }
        for (JsonElement element : slotJson.getAsJsonArray("losers")) {
            JsonObject loserJson = element.getAsJsonObject();
            slot.losers.add(new Loser(loserJson.get("id").getAsString(),
                    commands(loserJson.getAsJsonArray("commands")),
                    loserJson.get("visitsSinceLoss").getAsInt()));
        }
        slot.cooldownVisitsLeft = slotJson.get("cooldownVisitsLeft").getAsInt();
        slot.lastVisitedEpisode = slotJson.get("lastVisitedEpisode").getAsInt();
        slotJson.getAsJsonArray("challengerOutcomes")
                .forEach(use -> slot.challengerOutcomes.add(use.getAsBoolean()));
        slotJson.getAsJsonArray("currentOutcomesDuringDuel")
                .forEach(use -> slot.currentOutcomesDuringDuel.add(use.getAsBoolean()));
        slotJson.getAsJsonArray("currentRecentOutcomes")
                .forEach(use -> slot.currentRecentOutcomes.add(use.getAsBoolean()));
        return slot;
    }

    private static JsonArray booleans(Iterable<Boolean> values) {
        JsonArray array = new JsonArray();
        values.forEach(array::add);
        return array;
    }

    private static List<Command> commands(JsonArray commandsJson) {
        List<Command> commands = new ArrayList<>();
        for (JsonElement command : commandsJson) {
            commands.add(Command.fromJson(command.getAsJsonObject()));
        }
        return commands;
    }
}
