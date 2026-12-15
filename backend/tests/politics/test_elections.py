"""Tests for politics: parties, elections, government."""
import pytest
from datetime import date
from sqlalchemy.orm import Session

from app.models.country import Country
from app.models.politics import Party, Election, Government
from app.services.politics.engine import (
    run_election,
    form_government,
    confidence_vote,
)


def test_party_model_creation(db_session: Session):
    """Party can be created with required fields."""
    c = Country(id="RU", name="Russia", gdp_usd=1_000_000_000_000)
    db_session.add(c)
    db_session.flush()

    p = Party(country_id="RU", name="United Russia", ideology="conservative", support=0.6)
    db_session.add(p)
    db_session.flush()

    assert p.id is not None
    assert p.country_id == "RU"
    assert p.name == "United Russia"
    assert p.ideology == "conservative"
    assert p.support == 0.6


def test_election_model_creation(db_session: Session):
    """Election can be created with results JSON."""
    c = Country(id="US", name="USA", gdp_usd=20_000_000_000_000)
    db_session.add(c)
    db_session.flush()

    p = Party(country_id="US", name="Democrats", ideology="liberal", support=0.55)
    db_session.add(p)
    db_session.flush()

    e = Election(
        country_id="US",
        day=1000,
        results={"Democrats": 0.55, "Republicans": 0.45},
        winner_party_id=p.id,
    )
    db_session.add(e)
    db_session.flush()

    assert e.id is not None
    assert e.country_id == "US"
    assert e.day == 1000
    assert e.results == {"Democrats": 0.55, "Republicans": 0.45}
    assert e.winner_party_id == p.id


def test_run_election_dominant_party_wins(db_session: Session):
    """Dominant party (60% support) wins election deterministically."""
    c = Country(id="RU", name="Russia", gdp_usd=1_000_000_000_000)
    c.approval = 60
    c.popularity = 70
    db_session.add(c)

    p1 = Party(country_id="RU", name="United Russia", ideology="conservative", support=0.60)
    p2 = Party(country_id="RU", name="CPRF", ideology="communist", support=0.20)
    p3 = Party(country_id="RU", name="LDPR", ideology="nationalist", support=0.15)
    p4 = Party(country_id="RU", name="SR", ideology="socialist", support=0.05)
    db_session.add_all([p1, p2, p3, p4])
    db_session.flush()

    # Run election on day 365
    election = run_election(db_session, c, day=365)

    assert election is not None
    assert election.country_id == "RU"
    assert election.day == 365
    assert election.winner_party_id == p1.id
    assert sum(election.results.values()) == pytest.approx(1.0, rel=1e-6)


def test_run_election_deterministic(db_session: Session):
    """Same inputs produce identical election results."""
    c = Country(id="CN", name="China", gdp_usd=15_000_000_000_000)
    c.approval = 65
    c.popularity = 75
    db_session.add(c)

    p1 = Party(country_id="CN", name="Party A", ideology="liberal", support=0.50)
    p2 = Party(country_id="CN", name="Party B", ideology="conservative", support=0.30)
    p3 = Party(country_id="CN", name="Party C", ideology="socialist", support=0.20)
    db_session.add_all([p1, p2, p3])
    db_session.flush()

    e1 = run_election(db_session, c, day=730)
    e2 = run_election(db_session, c, day=730)

    assert e1.winner_party_id == e2.winner_party_id
    assert e1.results == e2.results


def test_form_government_presidential(db_session: Session):
    """Presidential system: winner becomes head directly."""
    c = Country(id="US", name="USA", gdp_usd=20_000_000_000_000)
    c.political_system = "presidential"
    db_session.add(c)

    p1 = Party(country_id="US", name="Democrats", ideology="liberal", support=0.55)
    p2 = Party(country_id="US", name="Republicans", ideology="conservative", support=0.45)
    db_session.add_all([p1, p2])
    db_session.flush()

    e = Election(country_id="US", day=365, results={"Democrats": 0.55, "Republicans": 0.45}, winner_party_id=p1.id)
    db_session.add(e)
    db_session.flush()

    gov = form_government(db_session, c, e)

    assert gov is not None
    assert gov.country_id == "US"
    assert gov.head_party_id == p1.id
    assert gov.type == "presidential"
    assert gov.coalition_party_ids == [p1.id]


def test_form_government_parliamentary_majority(db_session: Session):
    """Parliamentary: single party >50% forms government alone."""
    c = Country(id="GB", name="UK", gdp_usd=3_000_000_000_000)
    c.political_system = "parliamentary"
    db_session.add(c)

    p1 = Party(country_id="GB", name="Conservatives", ideology="conservative", support=0.55)
    p2 = Party(country_id="GB", name="Labour", ideology="socialist", support=0.35)
    p3 = Party(country_id="GB", name="LibDems", ideology="liberal", support=0.10)
    db_session.add_all([p1, p2, p3])
    db_session.flush()

    e = Election(country_id="GB", day=365, results={"Conservatives": 0.55, "Labour": 0.35, "LibDems": 0.10}, winner_party_id=p1.id)
    db_session.add(e)
    db_session.flush()

    gov = form_government(db_session, c, e)

    assert gov.head_party_id == p1.id
    assert gov.coalition_party_ids == [p1.id]


def test_form_government_parliamentary_coalition(db_session: Session):
    """Parliamentary: no majority -> coalition search with deterministic tie-break."""
    c = Country(id="DE", name="Germany", gdp_usd=4_000_000_000_000)
    c.political_system = "parliamentary"
    db_session.add(c)

    p1 = Party(country_id="DE", name="SPD", ideology="socialist", support=0.30)
    p2 = Party(country_id="DE", name="CDU", ideology="conservative", support=0.28)
    p3 = Party(country_id="DE", name="Greens", ideology="green", support=0.24)  # distance 1 from SPD
    p4 = Party(country_id="DE", name="FDP", ideology="liberal", support=0.10)
    p5 = Party(country_id="DE", name="AfD", ideology="nationalist", support=0.08)
    db_session.add_all([p1, p2, p3, p4, p5])
    db_session.flush()

    e = Election(
        country_id="DE", day=365,
        results={"SPD": 0.30, "CDU": 0.28, "Greens": 0.24, "FDP": 0.10, "AfD": 0.08},
        winner_party_id=p1.id,
    )
    db_session.add(e)
    db_session.flush()

    gov = form_government(db_session, c, e)

    # Coalition must exceed 50%
    coalition_support = sum(p.support for p in db_session.query(Party).filter(Party.id.in_(gov.coalition_party_ids)).all())
    assert coalition_support > 0.5
    # Winner party must be in coalition
    assert p1.id in gov.coalition_party_ids


def test_confidence_vote_opposition_majority_resigns(db_session: Session):
    """Opposition >50% triggers government resignation."""
    c = Country(id="FR", name="France", gdp_usd=2_800_000_000_000)
    c.political_system = "parliamentary"
    db_session.add(c)

    p1 = Party(country_id="FR", name="Renaissance", ideology="liberal", support=0.35)
    p2 = Party(country_id="FR", name="RN", ideology="nationalist", support=0.30)
    p3 = Party(country_id="FR", name="NUPES", ideology="socialist", support=0.25)
    p4 = Party(country_id="FR", name="LR", ideology="conservative", support=0.10)
    db_session.add_all([p1, p2, p3, p4])
    db_session.flush()

    e = Election(country_id="FR", day=365, results={"Renaissance": 0.35, "RN": 0.30, "NUPES": 0.25, "LR": 0.10}, winner_party_id=p1.id)
    db_session.add(e)
    db_session.flush()

    gov = form_government(db_session, c, e)
    db_session.flush()

    # Renaissance(0.35) + LR(0.10) = 0.45 -> minority; opposition 0.55 > 0.5
    result = confidence_vote(db_session, c, gov)

    assert result.resigned is True
    assert result.snap_election_scheduled is True


def test_confidence_vote_government_survives(db_session: Session):
    """Opposition <= 50% -> government survives."""
    c = Country(id="JP", name="Japan", gdp_usd=5_000_000_000_000)
    c.political_system = "parliamentary"
    db_session.add(c)

    p1 = Party(country_id="JP", name="LDP", ideology="conservative", support=0.55)
    p2 = Party(country_id="JP", name="CDP", ideology="liberal", support=0.30)
    p3 = Party(country_id="JP", name="Komeito", ideology="buddhist", support=0.15)
    db_session.add_all([p1, p2, p3])
    db_session.flush()

    e = Election(country_id="JP", day=365, results={"LDP": 0.55, "CDP": 0.30, "Komeito": 0.15}, winner_party_id=p1.id)
    db_session.add(e)
    db_session.flush()

    gov = form_government(db_session, c, e)
    db_session.flush()

    result = confidence_vote(db_session, c, gov)

    assert result.resigned is False
    assert result.snap_election_scheduled is False