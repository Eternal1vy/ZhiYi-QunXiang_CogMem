"""Thin adapter for CogMem alpha. No other plugin is needed."""

import json

from cogmem.kernel import PluginManifest, StateDelta

from .model import Policy, identifier, influence, normalize, number

NAME = "social_influence"
PREFIX = "si:v1:"
MANIFEST = PluginManifest(
    name=NAME, version="0.1.0", hooks=("post_turn",), state_namespace=NAME
)


def social_tag(messages):
    return PREFIX + json.dumps(
        normalize(messages), ensure_ascii=False, separators=(",", ":")
    )


def read(agent, claim_id):
    item = agent.plugin_state.get(NAME, {}).get(claim_id)
    return None if item is None else dict(item)


class SocialInfluence:
    def __init__(self, *, trust=None, **settings):
        self.policy = Policy(**settings)
        self.trust = {identifier(k): number(v, 0, 1) for k, v in (trust or {}).items()}

    def post_turn(self, ctx):
        if ctx.memory is None:
            return None
        tags = [tag for tag in ctx.memory.tags if tag.startswith(PREFIX)]
        if not tags:
            return None
        if len(tags) != 1:
            raise ValueError("One social batch per turn")
        votes = normalize(json.loads(tags[0][len(PREFIX) :]))
        key = votes[0]["claim_id"]
        claims = dict(ctx.plugin_state.get(NAME, {}))
        old = claims.get(key, {})
        item = influence(
            votes,
            policy=self.policy,
            belief=old.get("belief"),
            valence=ctx.state.valence,
            arousal=ctx.state.arousal,
            trust=self.trust,
        )
        claims[key] = dict(item, batches=old.get("batches", 0) + 1, turn=ctx.turn)
        return StateDelta(plugin_state={NAME: claims})


def register(registry, **settings):
    registry.register(MANIFEST, SocialInfluence(**settings))


def receive(agent, messages, *, text="收到一轮群体意见。", **kwargs):
    """Submit one batch, checking the hook actually ran. With no messages, skip step."""
    votes = list(messages)
    if not votes:
        return None
    if NAME not in agent.hooks.names:
        raise ValueError("Register social_influence before building Kernel")
    tag = social_tag(votes)
    key = votes[0]["claim_id"]
    errors = len(agent.hooks.errors)
    agent.step(text, tags=[tag], **kwargs)
    result = read(agent, key)
    if (
        result is None
        or result["turn"] != agent.turn_index
        or len(agent.hooks.errors) > errors
    ):
        raise RuntimeError(
            f"Check post_turn and tag retention: {agent.hooks.errors[errors:]}"
        )
    return result
