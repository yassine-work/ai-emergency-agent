"""Objectives of the agent, expressed as a weighted cost model (Block 1 -> Blocks 4/5).

The statement lists the objectives: prioritise critical patients, satisfy
resource requirements, reduce waiting time, avoid conflicting assignments and use
resources efficiently. Each objective is mapped to a term of the cost function
used by Search (and to a constraint when it must never be violated):

=================================  =============================================
Objective                          Encoding
=================================  =============================================
Avoid conflicting assignments      hard constraint (a resource is used once)
Prioritise critical patients       ``priority_weight[risk]`` multiplies every
                                   penalty of a patient (Critical >> Low)
Satisfy resource requirements      ``unmet_need_penalty`` per unmet need
Reduce waiting time                ``waiting_cost`` per tick already waited,
                                   charged when the patient keeps an unmet need
Degrade gracefully under shortage  an ICU need may be met by an ER bed + monitor
                                   (``icu_substitute_with_monitor_cost``) or an ER
                                   bed alone (``icu_substitute_bed_only_cost``),
                                   both cheaper than leaving it unmet
Use resources efficiently          ``specialty_mismatch_cost`` (wrong specialist),
                                   ``overqualification_cost`` (specialist used for
                                   a non-specialist need), ``usage_cost`` x
                                   scarcity per resource used
Continuity of care                 ``reassignment_cost`` x priority weight of the
                                   patient who loses an already assigned resource
=================================  =============================================

All patient-related penalties are multiplied by the patient's priority weight,
so the ordering ``unmet (10) > bed-only substitute (8) > substitute with monitor
(5) > specialty mismatch (2)`` holds within a priority level and critical
patients dominate lower levels.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from emergency_agent.contracts import ResourceKind, RiskLevel


def _default_priority_weights() -> dict[RiskLevel, float]:
    # Geometric progression of ratio 10, strictly larger than the maximum number
    # of needs of one patient (4): a single unmet need of a level outweighs *all*
    # needs of a patient of the level below (lexicographic triage). An earlier
    # ratio of 3 violated this (4 High needs x 9 = 36 > one Critical need x 27)
    # and made the optimum sacrifice a critical patient - found by the benchmark.
    return {RiskLevel.LOW: 1.0, RiskLevel.MEDIUM: 10.0, RiskLevel.HIGH: 100.0, RiskLevel.CRITICAL: 1000.0}


def _default_scarcity() -> dict[ResourceKind, float]:
    # Relative scarcity/value of a resource kind, used for over-provisioning cost.
    return {
        ResourceKind.ICU_BED: 5.0,
        ResourceKind.MONITOR: 2.0,
        ResourceKind.DOCTOR: 1.5,
        ResourceKind.ER_BED: 1.0,
        ResourceKind.NURSE: 0.5,
        ResourceKind.EXAM_ROOM: 0.5,
    }


@dataclass(frozen=True)
class Objectives:
    """Weights of the agent's objectives (single source for Search and Planning)."""

    priority_weight: dict[RiskLevel, float] = field(default_factory=_default_priority_weights)
    unmet_need_penalty: float = 10.0
    waiting_cost: float = 1.0
    specialty_mismatch_cost: float = 2.0
    icu_substitute_with_monitor_cost: float = 5.0
    icu_substitute_bed_only_cost: float = 8.0
    overqualification_cost: float = 0.5
    usage_cost: float = 0.05
    reassignment_cost: float = 4.0
    resource_scarcity: dict[ResourceKind, float] = field(default_factory=_default_scarcity)

    def weight(self, risk: RiskLevel) -> float:
        """Priority multiplier of a patient with the given risk level."""
        return self.priority_weight[risk]


DEFAULT_OBJECTIVES = Objectives()
