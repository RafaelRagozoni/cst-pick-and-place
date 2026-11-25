package agent.codelets;

import agent.sim.Observation;
import agent.sim.SimLink;
import agent.task.Carry;
import br.unicamp.cst.core.entities.Memory;
import br.unicamp.cst.representation.idea.Idea;

/**
 * Sensory (cap4 4.2): reads the simulator through the bridge and writes one Idea to SensoryMO.
 * The Idea also holds what the agent remembers of the carry ({@link Carry}), forgotten when an
 * episode starts.
 *
 * <p>Output: SensoryMO.
 */
public final class SensoryCodelet extends AgentCodelet {

    private final SimLink link;
    private final Carry carry = new Carry();
    private Memory sensoryMO;

    public SensoryCodelet(SimLink link) {
        super("Sensory");
        this.link = link;
    }

    @Override
    public void accessMemoryObjects() {
        if (sensoryMO == null) {
            sensoryMO = out("SensoryMO");
        }
    }

    @Override
    public void proc() {
        Idea obs = Observation.toIdea(link.latest().getAsJsonObject("obs"), link.cycle(),
                link.episode(), link.episodeStart(), link.done());
        if (link.episodeStart()) {
            carry.reset();
        }
        carry.observe(obs);
        sensoryMO.setI(obs);
    }
}
