"""Experiment harness: flashback scenario, ablations, calibrated personas."""

from .conditions import CONDITIONS, Condition
from .dose_affect import run_dose_affect
from .dose_affect_runner import run_dose_affect_all
from .embedding_compare import run_embedding_compare
from .embedding_runner import run_embedding_compare_all
from .flashback import run_flashback, run_grid, run_scenario
from .mechanisms import run_probes
from .rehearsal import run_rehearsal
from .rehearsal_runner import run_rehearsal_all
from .robustness import run_robustness
from .robustness_runner import run_robustness_all
from .runner import run_all
from .schema_stress import run_schema_stress
from .schema_stress_runner import run_schema_stress_all
from .spacing import run_spacing
from .spacing_runner import run_spacing_all
from .weight_sensitivity import run_weight_sensitivity
from .weight_runner import run_weight_all

__all__ = [
    "CONDITIONS",
    "Condition",
    "run_all",
    "run_dose_affect",
    "run_dose_affect_all",
    "run_embedding_compare",
    "run_embedding_compare_all",
    "run_flashback",
    "run_grid",
    "run_probes",
    "run_rehearsal",
    "run_rehearsal_all",
    "run_robustness",
    "run_robustness_all",
    "run_scenario",
    "run_schema_stress",
    "run_schema_stress_all",
    "run_spacing",
    "run_spacing_all",
    "run_weight_all",
    "run_weight_sensitivity",
]
