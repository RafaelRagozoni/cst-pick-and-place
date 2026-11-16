package agent.motivation;

import agent.task.TaskStages;

/**
 * The tension of finishing, vault spec TEN-01: a drive that rises with the most of the task done so
 * far in the episode and discharges only when the task is done.
 *
 * <p>Its level is 1 minus the lowest Task level since the episode started (D2): the Task measures
 * what is left, so its lowest value is the closest the agent has come to the end, and 1 minus that
 * is how much it has done at its best. The level does not fall when the stage regresses -- the cube
 * dropped, the stage back to reach -- so a drop pays nothing through it, and grasping again does not
 * raise it until it beats the episode's record. At success (stage done) it is 0: that fall, the
 * discharge, is the one Credit Assignment pays, to the habit that finished (D5).
 *
 * <p>Why it is not simply 1 minus the Task now: that mirror of the Task falls on every regression, and
 * credit is a drive's fall, so a bounce at release would pay it (+0.44 in the score against +0.66
 * for a hit) and letting the cube go late in the carry would pay more than going on (spec TEN-01,
 * alternatives).
 */
public final class FinishingTension {

    private double lowestTaskLevelThisEpisode = 1.0;

    /**
     * The tension's level for this cycle, before its gain.
     *
     * @param rawTaskLevel the Task drive's level before its gain (TaskStages#taskLevel)
     * @param stage        the inferred task stage; TaskStages.DONE once the task is done
     * @param episodeStart whether this cycle's observation starts an episode: the record restarts
     */
    public double level(double rawTaskLevel, int stage, boolean episodeStart) {
        if (episodeStart) {
            lowestTaskLevelThisEpisode = rawTaskLevel;
        } else {
            lowestTaskLevelThisEpisode = Math.min(lowestTaskLevelThisEpisode, rawTaskLevel);
        }
        return stage >= TaskStages.DONE ? 0.0 : 1.0 - lowestTaskLevelThisEpisode;
    }
}
