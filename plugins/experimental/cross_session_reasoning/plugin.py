"""Opt-in, scoped CogMem adapter. No changes to stored memories or retrieval."""

from contextvars import ContextVar
from dataclasses import dataclass

from cogmem.kernel import PluginManifest

from .context import MODES, Context, for_mode

NAME = "cross_session_reasoning"
MANIFEST = PluginManifest(name=NAME, hooks=("post_retrieval",), state_namespace=NAME)


@dataclass
class _Request:
    mode: str
    options: dict
    question: str
    context: Context | None = None
    consumed: bool = False
    failure: Exception | None = None


class ReasoningClient:
    """Give this client to a single Kernel and use ask() only for evaluation turns."""

    def __init__(self, client):
        self.client = client
        self.name = client.name
        self._active = ContextVar("cross_session_request", default=None)

    def post_retrieval(self, ctx, result):
        req = self._active.get()
        if req is not None and not req.consumed and ctx.event == req.question:
            try:
                req.context = for_mode(
                    req.mode, ctx.event, result.selected, **req.options
                )
            except Exception as exc:
                req.failure = exc
        return result

    def complete(self, *, system, user, **kwargs):
        req = self._active.get()
        if req is not None and not req.consumed:
            if req.failure:
                raise req.failure
            if req.context is None:
                raise RuntimeError(
                    "Retrieval hook not active. Check registry and kernel version."
                )
            req.consumed = True
            if req.context.text:
                marker = "\n\n对方刚刚说：" + req.question + "\n\n"
                if marker not in user:
                    raise RuntimeError(
                        "Unrecognized CogMem prompt. Use for_mode with your prompt builder."
                    )
                head, tail = user.rsplit(marker, 1)
                user = head + "\n\n" + req.context.text + marker + tail
        return self.client.complete(system=system, user=user, **kwargs)

    def complete_json(self, **kwargs):
        return self.client.complete_json(**kwargs)

    def ask(
        self,
        agent,
        question,
        *,
        mode="B",
        metadata=None,
        question_time=None,
        use_created_at=False,
        budget=650,
        **step_options,
    ):
        """Return original AgentReply and context. Pass now separately for simulation time."""
        if mode not in MODES:
            raise ValueError("mode must be B, C, D, E or F")
        if agent.llm is not self or not any(h is self for h in agent.hooks.hooks):
            raise ValueError("Pass this client's registered Kernel")
        if self._active.get() is not None:
            raise RuntimeError("Nested ask is not supported")
        if mode == "B":
            return agent.step(question, **step_options), Context("", {})
        req = _Request(
            mode,
            dict(
                metadata=metadata,
                question_time=question_time,
                use_created_at=use_created_at,
                budget=budget,
            ),
            question,
        )
        token = self._active.set(req)
        try:
            reply = agent.step(question, **step_options)
            if not req.consumed:
                raise RuntimeError("No main generation call was captured")
            return reply, req.context
        finally:
            self._active.reset(token)


def register(registry, client):
    adapter = ReasoningClient(client)
    registry.register(MANIFEST, adapter)
    return adapter
