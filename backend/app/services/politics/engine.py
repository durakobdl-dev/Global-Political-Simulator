"""Politics engine — deterministic elections, governments, confidence.

Election noise is seeded per (country, party, day): same inputs always give
the same results. Parliamentary coalition partners must sit within
ideological distance 1 of the head party (spectrum below), otherwise a
minority government forms — and can fall on a confidence vote.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.models.politics import Election, Government, Party

# Ideology spectrum, left -> right. Unknown ideologies default to center (3).
_SPECTRUM = {
    "communist": 0,
    "socialist": 1,
    "socialdemocratic": 1,
    "green": 2,
    "buddhist": 3,
    "centrist": 3,
    "liberal": 3,
    "conservative": 4,
    "nationalist": 5,
}


def _position(ideology) -> int:
    return _SPECTRUM.get(str(ideology or "").lower(), 3)


def _system(country) -> str:
    raw = (getattr(country, "government_type", None)
           or getattr(country, "political_system", None)
           or "parliamentary")
    return "presidential" if "presid" in str(raw).lower() else "parliamentary"


def _noise(country_id: str, party_id: int, day: int) -> float:
    """Seeded ±2pt vote noise for one party."""
    digest = hashlib.sha256(f"election:{country_id}:{party_id}:{day}".encode()).digest()
    return (int.from_bytes(digest[:4], "big") / (2**32) - 0.5) * 0.04


@dataclass
class ConfidenceResult:
    resigned: bool
    snap_election_scheduled: bool
    coalition_share: float = 0.0
    opposition_share: float = 0.0


def _parties(session: Session, country_id: str):
    return (session.query(Party)
            .filter_by(country_id=country_id)
            .order_by(Party.id)
            .all())


def run_election(session: Session, country, day: int = 0):
    """Run an election: share = support + seeded noise (+incumbent swing).

    Shares are normalized to sum to 1.0. Winner = max share, tie broken by
    lowest party id. Party.support is NOT mutated (re-runs stay identical).
    Returns the persisted Election, or None when the country has no parties.
    """
    parties = _parties(session, country.id)
    if not parties:
        return None

    approval = country.approval or 50.0
    popularity = getattr(country, "popularity", None)
    leader_pop = popularity if popularity is not None else approval
    incumbent_id = sorted(parties, key=lambda p: (-(p.support or 0.0), p.id))[0].id

    raw = {}
    for p in parties:
        score = (p.support or 0.0) + _noise(country.id, p.id, day)
        if p.id == incumbent_id:
            score += (leader_pop - 50.0) / 100.0 * 0.04  # ±2pt popularity swing
        raw[p.id] = max(0.0, score)

    total = sum(raw.values())
    if total <= 0:
        return None
    shares = {pid: v / total for pid, v in raw.items()}
    winner_id = sorted(shares, key=lambda pid: (-shares[pid], pid))[0]

    election = Election(
        country_id=country.id,
        day=day,
        results={p.name: shares[p.id] for p in parties},
        winner_party_id=winner_id,
    )
    session.add(election)
    session.flush()
    return election


def form_government(session: Session, country, election):
    """Form a government from an election result.

    Presidential: winner alone. Parliamentary: winner, plus ideologically
    adjacent partners (distance <= 1 from head, strongest first) until the
    coalition share exceeds 50% — or a minority government if none qualify.
    """
    if election is None:
        return None
    winner = session.get(Party, election.winner_party_id)
    if winner is None:
        return None

    system = _system(country)
    results = election.results or {}

    def share(p) -> float:
        if p.name in results:
            return float(results[p.name])
        return p.support or 0.0

    coalition = [winner.id]
    total_share = share(winner)
    if system == "parliamentary" and total_share <= 0.5:
        head_pos = _position(winner.ideology)
        candidates = [p for p in _parties(session, country.id) if p.id != winner.id]
        candidates.sort(key=lambda p: (-share(p), p.id))
        for p in candidates:
            if total_share > 0.5:
                break
            if abs(_position(p.ideology) - head_pos) <= 1:
                coalition.append(p.id)
                total_share += share(p)

    gov = Government(
        country_id=country.id,
        type=system,
        head_party_id=winner.id,
        coalition_party_ids=coalition,
        formed_day=election.day or 0,
    )
    session.add(gov)
    session.flush()
    return gov


def confidence_vote(session: Session, country, gov) -> ConfidenceResult:
    """Opposition (1 - coalition support) > 50% => government resigns.

    A fall schedules a snap election. Deterministic: no randomness needed,
    the threshold is hard.
    """
    parties = {p.id: p for p in _parties(session, country.id)}
    coalition_share = sum(
        (parties[pid].support or 0.0)
        for pid in (gov.coalition_party_ids or [])
        if pid in parties
    )
    opposition = 1.0 - coalition_share
    resigned = opposition > 0.5
    if resigned:
        gov.resigned = True
        session.flush()
    return ConfidenceResult(
        resigned=resigned,
        snap_election_scheduled=resigned,
        coalition_share=coalition_share,
        opposition_share=opposition,
    )
