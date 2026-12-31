"""Replay the shipped experiment unchanged except for Kernel construction and output file."""

import csv
import importlib.util
import io
import sys
from contextlib import redirect_stdout
from pathlib import Path
from statistics import mean
from tempfile import TemporaryDirectory

from cogmem.kernel import Kernel

from .extension import bundle


def replay(path, mode):
    spec = importlib.util.spec_from_file_location("optional_experiment", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    def factory(*args, **kw):
        opts = bundle(
            kw.pop("app_config"),
            kw.pop("seed"),
            midpoint=mode in ("midpoint", "full"),
            reasoning=mode in ("reasoning", "full", "discount_only"),
            accumulate=mode in ("reasoning", "full"),
        )
        return Kernel(*args, **kw, **opts)

    if mode != "original":
        module.Kernel = factory
    with TemporaryDirectory() as directory:
        module.OUT = Path(directory) / "optional.csv"
        with redirect_stdout(io.StringIO()):
            module.main()
        with module.OUT.open(encoding="utf-8") as f:
            return list(csv.DictReader(f))


def main():
    root = Path(sys.argv[1]).resolve()
    path = root / "scripts/kernel_optional_mechanisms.py"
    import cogmem

    if Path(cogmem.__file__).resolve().parent != (root / "src/cogmem").resolve():
        raise ValueError("Set PYTHONPATH to this kernel's src folder")
    rows = []
    for mode in (
        "original",
        "claim_only",
        "midpoint",
        "discount_only",
        "reasoning",
        "full",
    ):
        data = replay(path, mode)
        for exp in ("beta", "conflict"):
            pairs = {}
            for r in data:
                if r["experiment"] == exp:
                    pairs.setdefault(int(r["seed"]), {})[r["condition"]] = float(
                        r["value"]
                    )
            low, high = ("0.0", "0.28") if exp == "beta" else ("False", "True")
            samples = [
                dict(
                    mode=mode,
                    experiment=exp,
                    seed=s,
                    off=x[low],
                    on=x[high],
                    delta=x[high] - x[low],
                )
                for s, x in pairs.items()
            ]
            rows.extend(samples)
            print(
                mode,
                exp,
                *(
                    round(mean(r[k] for r in samples), 6)
                    for k in ("off", "on", "delta")
                ),
            )

    def values(mode, exp):
        return [
            r["delta"] for r in rows if r["mode"] == mode and r["experiment"] == exp
        ]

    for exp, n in (("beta", 12), ("conflict", 6)):
        orig = values("original", exp)
        full = values("full", exp)
        if len(full) != n or values("claim_only", exp) != orig:
            raise RuntimeError("Invalid controls")
        if exp == "beta":
            passed = (
                mean(full) < -0.03
                and full == values("midpoint", exp)
                and values("reasoning", exp) == orig
            )
        else:
            passed = (
                min(full) > 0
                and full == values("reasoning", exp)
                and values("midpoint", exp) == orig
            )
        print(exp, "PASS" if passed else "FAIL")
        if not passed:
            raise RuntimeError("Smoke criterion failed")
    with (
        Path(__file__).with_suffix(".csv").open("w", newline="", encoding="utf-8") as f
    ):
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    main()
