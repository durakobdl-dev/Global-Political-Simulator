"""Rule-based AI decision engine for countries.

Deterministic by design: seeded RNG via
``random.Random(f"{world_id}:{country.id}:{day}")``. The core decision
rule is pure boolean logic over bilateral relations; RNG only supplies
the reported ``noise`` term. The engine itself never mutates state —
callers apply state changes through diplomacy service functions.
"""
from __future__ import annotations

import random
from dataclasses import dataclass

_SCORE_THRESHOLD = -70.0
_POWER_RATIO_THRESHOLD = 1.3


@dataclass(eq=True)
class DecisionResult:
    """AI decision result — returned by the engine."""
    action: str  # e.g., "declare_war", "stand_by"
    payload: dict  # extra context (target country, ...)
    rule: str  # which rule triggered this decision
    noise: float  # random perturbation considered


class AIDecisionEngine:
    """Deterministic AI decision engine per country.

    Every ``decide`` call reseeds the RNG from (world_id, country, day),
    yielding identical decisions for the same state. Only the ``"war"``
    decision point is wired (Phase 11.3); unknown points stand by.

    Uses in-memory rel_map / country_map instead of session queries.
    """

    def __init__(self, country_map: dict, rel_map: dict, world_id: str) -> None:
        self._country_map = country_map
        self._rel_map = rel_map
        self._world_id = world_id

    def decide(self, country, point: str, day: int) -> DecisionResult:
        """Return a decision for ``point`` on ``day``."""
        rng = random.Random(f"{self._world_id}:{country.id}:{day}")
        noise = rng.random() * 0.1
        if point != "war":
            return DecisionResult(
                action="stand_by",
                payload={"country": country.id},
                rule="none",
                noise=noise,
            )
        target_id = self._worst_relation_target(country, rng)
        action = "stand_by"
        payload = {"country": country.id, "target": target_id}
        if target_id is not None:
            action = "declare_war" if self._war_rule_matches(country, target_id) else "stand_by"
        return DecisionResult(action=action, payload=payload, rule="war", noise=noise)

    def _war_rule_matches(self, country, target_id: str) -> bool:
        # Use in-memory rel_map for the relation lookup
        a_id, b_id = (country.id, target_id) if country.id < target_id else (target_id, country.id)
        rel = self._rel_map.get((a_id, b_id)) or self._rel_map.get((b_id, a_id))
        if rel is None:
            return False
        # Directional ratio from this country's perspective:
        # stored power_ratio = b_id/a_id, so invert when querying country is a_id.
        power = rel.power_ratio or 1.0
        ratio = power if country.id == b_id else (1.0 / power if power != 0 else 1.0)
        # Use score from relation; check war threshold
        return rel.score < _SCORE_THRESHOLD and ratio > _POWER_RATIO_THRESHOLD

    def _worst_relation_target(self, country, rng: random.Random) -> str | None:
        """Deterministic target: the worst-scored counterpart.

        The RNG draw is consumed (deterministic ordering) but only used
        for the reported ``noise`` — the target itself follows the
        boolean rule ordering with lowest-id tie-break.
        Uses in-memory rel_map from country_map dict.
        """
        _ = rng  # determinism contract: same seed -> same noise value

        # Collect all relations for this country from the in-memory map
        rels = []
        for key, rel in self._rel_map.items():
            # Check if this relation involves the country
            if key[0] == country.id or key[1] == country.id:
                rels.append(rel)
            # Also check reversed key
            rev_key = (key[1], key[0])
            if rev_key in self._rel_map:
                rels.append(self._rel_map[rev_key])

        if not rels:
            return None
        # Sort by score ascending (worst first), then by ID tie-break
        rels.sort(key=lambda r: (getattr(r, 'score', 0),
                                 r.a_id if r.b_id == country.id else r.b_id))
        worst = rels[0]
        return worst.b_id if worst.a_id == country.id else worst.a_id
