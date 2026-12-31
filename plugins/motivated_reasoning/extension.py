"""Optional in-loop engines. Create one bundle per Kernel."""

import math
from dataclasses import dataclass

from cogmem.affect.sde import AffectSDE
from cogmem.core.contracts import CoreComponents
from cogmem.kernel import PluginManifest, PluginRegistry, StateDelta
from cogmem.schema.beliefs import BeliefUpdater

from .plugin import MotivatedReasoningPlugin, register

NS = "mr_dissonance"
ENGINE = PluginManifest(
    name=NS, version="0.2.0", state_namespace=NS, hooks=("pre_belief", "post_turn")
)


class EventMidpoint(AffectSDE):
    """Use predicted mean arousal within the event for the A -> V term only."""

    def step(self, z, *, dt_days=1.0, appraisal=None, recall=None, noise=None):
        self._dt = dt_days
        try:
            return super().step(
                z, dt_days=dt_days, appraisal=appraisal, recall=recall, noise=noise
            )
        finally:
            del self._dt

    def drift(self, z, *, appraisal=None, recall=None):
        drift = super().drift(z, appraisal=appraisal, recall=recall)
        if appraisal is not None and self.cfg.beta_va:
            dt = getattr(self, "_dt", self.cfg.event_dt_days)
            predicted = min(1.0, max(0.0, z.arousal + dt * drift[1]))
            drift[0] -= self.cfg.beta_va * (predicted - z.arousal) / 2
        return drift


@dataclass
class DissonanceEngine(BeliefUpdater):
    """One pending external update per turn. Internal reflections use the host updater."""

    cfg: object
    policy: MotivatedReasoningPlugin
    pending: object = None
    audit: object = None

    def pre_belief(self, ctx):
        self.audit = None
        self.pending = ctx
        return None

    def update(self, personality, evidence, *, uncertainty, now=None, graph=None):
        ctx, self.pending = self.pending, None
        # The host handles graph updates once, using the original evidence.
        p, out = super().update(
            personality, evidence, uncertainty=uncertainty, now=now, graph=graph
        )
        if ctx is None or self.policy.beta == 0:
            return p, out
        prior = ctx.plugin_state.get(NS, {}).get("axes", {})
        audit = {}
        beliefs = dict(p.beliefs)
        updates, reflections = [], []
        for u in out.updates:
            axis = u.axis
            b = personality.beliefs[axis]
            e = evidence[axis]
            raw = abs(e - b.value)
            # Tension is a latent proxy, distinct from the host's uncertainty.
            tension = min(1.0, raw) * b.confidence if raw > u.threshold else 0.0
            carry = prior.get(axis, {}).get("remaining", 0.0) * 0.5
            load = carry + tension
            opposite = max(0.0, -b.value * e)
            defense = max(0.0, -ctx.state.valence) * ctx.state.arousal
            switch = self.policy.accumulate and tension > 0 and load >= 1
            weight = (
                1.0
                if switch
                else math.exp(
                    -self.policy.beta
                    * opposite
                    * b.confidence
                    * (1 + self.policy.emotion_gain * defense)
                )
            )
            if weight < 1:
                # Scale movement, keeping raw evidence, threshold and confidence inputs intact.
                cfg = self.cfg.model_copy(update={"eta": self.cfg.eta * weight})
                candidate, single = BeliefUpdater(cfg).update(
                    personality, {axis: e}, uncertainty=uncertainty, now=now
                )
                beliefs[axis] = candidate.beliefs[axis]
                result = single.updates[0]
                reflections.extend(single.reflections)
            else:
                result = u
                reflections.extend(r for r in out.reflections if r.axis == axis)
            updates.append(result)
            resolved = result.mode == "accommodate"
            audit[axis] = dict(
                tension=tension,
                load=load,
                remaining=0.0 if resolved else load,
                weight=weight,
                defense=defense,
                mode=result.mode,
                strategy="reconsider"
                if switch
                else "discount"
                if weight < 1
                else "ordinary",
            )
        self.audit = audit
        out = out.model_copy(
            update=dict(
                updates=updates,
                reflections=reflections,
                max_alpha=max((u.alpha for u in updates), default=0.0),
                meta={**out.meta, NS: audit},
            )
        )
        return p.model_copy(update={"beliefs": beliefs}), out

    def post_turn(self, ctx):
        self.pending = None
        audit, self.audit = self.audit, None
        if not audit:
            return None
        axes = ctx.plugin_state.get(NS, {}).get("axes", {})
        return StateDelta(plugin_state={NS: {"axes": {**axes, **audit}}})


def bundle(cfg, seed=7, *, midpoint=True, reasoning=True, **params):
    """Unpack into Kernel(personality, **bundle(cfg, seed)); don't reuse across agents."""
    registry = PluginRegistry()
    params.setdefault("accumulate", reasoning)
    register(registry, **params)
    belief = None
    if reasoning:
        belief = DissonanceEngine(cfg.schema_cfg, MotivatedReasoningPlugin(**params))
        registry.register(ENGINE, belief)
    affect = EventMidpoint(cfg.affect, seed=seed) if midpoint else None
    return dict(
        app_config=cfg,
        seed=seed,
        plugin_registry=registry,
        components=CoreComponents(affect=affect, belief=belief),
    )
