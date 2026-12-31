import pytest

from plugins.social_influence.model import Policy, influence


def votes(*values):
    return [
        dict(sender_id=str(i), claim_id="x", stance=s) for i, s in enumerate(values)
    ]


def test_analytic_and_order():
    m = votes(1, 1, 1, 1, -1)
    result = influence(m, belief=-0.4)
    assert result["belief"] == pytest.approx(-0.184)
    assert result == influence(m[::-1] + m, belief=-0.4)


@pytest.mark.parametrize("values", [(1, -1), (0, 0), (0.1, 0.1, -1), (1, 1, -1, -1, 0)])
def test_no_majority_or_disagreement(values):
    assert influence(votes(*values), belief=0.8)["step"] == 0


def test_mirror_and_limits():
    for j in range(11):
        m = [1] * j + [-1] * (10 - j)
        x = influence(votes(*m), belief=0.2)
        y = influence(votes(*[-s for s in m]), belief=-0.2)
        assert x["belief"] == pytest.approx(-y["belief"])
        assert -1 <= x["belief"] <= 1


def test_modulation():
    m = votes(1, 1, 1, 1, -1)
    assert influence(m, policy=Policy(threshold=0.9))["step"] == 0
    assert influence(m, policy=Policy(confidence=1))["step"] == 0
    assert influence(m, policy=Policy(sensitivity=0))["step"] == 0
    assert influence(m, valence=-1, arousal=1)["step"] > influence(m)["step"]
    assert influence(
        m, policy=Policy(emotion_gain=0), valence=-1, arousal=1
    ) == influence(m)


def test_optional_weights():
    m = votes(1, -1)
    assert influence(m, trust={"0": 0, "1": 0})["step"] == 0
    assert influence(m, trust={"1": 0.1})["step"] > 0
    assert influence([{**v, "trust": 0, "timestamp": 12} for v in m]) == influence(m)


@pytest.mark.parametrize(
    "bad",
    [
        [],
        [{}],
        votes(1) + votes(-1),
        votes(1.1),
        votes(True),
        votes(float("nan")),
        votes(float("inf")),
        votes(1) + [dict(sender_id="a", claim_id="y", stance=1)],
    ],
)
def test_invalid(bad):
    with pytest.raises(ValueError):
        influence(bad)
