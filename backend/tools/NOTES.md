# Optimization Implementation Notes

Session: 2026-12-15 continuation
Status: Working on in-memory snapshot pattern optimization

## Current Issues Fixed

1. **trade_flags_from_map missing import**: Added `from app.services.diplomacy.relations import _canonical` to trade.py (line 11). The function was calling `_canonical()` but the import was missing.

2. **test_impose_sanctions test failure**: The test was building rel_map BEFORE imposing sanctions, so the relation row didn't exist in the in-memory map yet. When `apply_trade` called `trade_flags_from_map`, the relation wasn't found and returned default tariff/sanction values (sanctions=False). After `impose_sanctions` updated the relation object, the old object in rel_map didn't reflect the changes.

**Test-fix needed**: Build rel_map AFTER imposing sanctions (or rebuild it after `session.flush()` in `get_relation`). The test should:
```python
r = impose_sanctions(session, "US", "RU")
session.flush()  # Ensure relation row exists
# Now rebuild rel_map to get the updated object
all_rels = session.query(BilateralRelation).all()
rel_map = {(r.a_id, r.b_id) if r.a_id < r.b_id else (r.b_id, r.a_id): r
           for r in all_rels}
```

## Remaining Issues to Fix

1. **test_game_world_diplomacy_tick_runs_drift_and_ai_war**: Session=None for drift_from_map - need to handle gracefully or pass session pointer. Declare_war_from_map signature includes session parameter but may be used incorrectly.

2. **declare_war_from_map**: Missing from app.services.diplomacy.relations export in imports for the test runner. Function signature in relations.py line 111 includes session parameter, must be handled when session is None.

3. **test_trade_flags_default_treaty_and_sanctions**: Relies on original session.query() implementation; may need to update to use rel_map if that's part of the optimization.

4. **declare_war_from_map not working properly**: When session=None, the function calls `react_to_event(session, rel, _WarEvent())` which tries to persist to session. In game_world.py line 427, we pass `session=self.session` so this should work. But tests might be calling it without a session.

5. **13 test failures across multiple services**: Need to go through each failing test systematically.

## Running Tests

Always use: `./venv/Scripts/python.exe -m pytest tests/ -x -q --deselect tests/perf/test_tick_time.py`

Never use `pytest.exe` directly - causes ImportError due to path issues.

## Test Commands

```bash
cd /c/code/GLOBAL POLITICAL SIMULATOR/backend
./venv/Scripts/python.exe -m pytest tests/diplomacy/test_relations.py -xvs
./venv/Scripts/python.exe -m pytest tests/ai/test_decision_engine.py -xvs
./venv/Scripts/python.exe -m pytest tests/economy/test_budget.py -xvs
./venv/Scripts/python.exe -m pytest tests/integration/test_365_days.py -xvs
```
