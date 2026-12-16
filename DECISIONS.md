# DECISIONS.md — утверждённые решения проекта (записано владельцем, 15.12.2026)

## Оптимизация тика (Фаза 17.2) — В РАБОТЕ, статус уточнить по git status
- Профиль снят и одобрен. Корень тормозов: trade_flags вызывался 1 077 300 раз
  (190 стран x 189 пар x 30 тиков), каждый вызов — ORM-запрос. apply_trade —
  5 700 вызовов с чтением/записью БД внутри цикла. Итого тик 18,6 с вместо 0,33 с.
- План одобрен: снапшот-паттерн. В начале run_tick — одна пакетная загрузка всех
  BilateralRelation и Country в словари (rel_map, country_map). Внутри тика —
  НОЛЬ ORM-запросов, только работа с dict. В конце тика — батчевая запись изменений.
- Правки к плану (утверждены):
  1. Финальную запись стран заменить session.merge на add_all/bulk update.
  2. News engine проверить: если события пишутся поштучно — включить в батчевую запись тика.
  3. Целевая метрика: тик на 190 странах <= 0,3 с (не 0,5), запас 3x от бюджета 10 с / 30 тиков.
- Детерминизм: обход пар только в sorted(rel_map.keys()) — сохраняет прежний порядок
  query.all() по PK. Математику и Seed/RNG не менять. Порядок вычислений не менять.
- Работа по одному сервису за раз: trade.py -> relations.py -> war.py, тесты после каждого.
- Сервисы в зоне правки: app/services/economy/trade.py, app/services/relations/,
  app/services/war/, ядро тика в game_world.py.

## Запуск тестов — ВАЖНО
- Только: venv\Scripts\python.exe -m pytest tests -q --deselect tests/perf/test_tick_time.py
  (запуск из backend).
- НИКОГДА не запускать pytest.exe напрямую — был ImportError в conftest из-за путей
  (python -m pytest добавляет текущую папку в путь поиска модулей).
- Перф-тест — один раз в конце, финальный гейт: 30 тиков <= 10 с.
- Временные скрипты — только в backend/tools. Рабочий стол не трогать
  (bat-файлы с рабочего стола уже удалены).

## resolved_day (Фазы 11-12)
- Кулдаун битв (1 раз в 7 игровых дней) — оставить.
- Урон 30% ВВП за одну битву — НА ПЕРЕСМОТР: слишком жёстко, привести к долям
  процента ВВП с зависимостью от сил сторон. Формулу боевых потерь показать
  владельцу ДО правки.

## Сделано ранее
- PK-фикс: String(2) -> String(4) во всех 13 моделях, миграция add_pk_widen_to_string4,
  111 тестов зелёные, коммит c917df8, запушено в origin/main.
- Фазы 1-16 готово. Фаза 17.1 (wiring regions/technology) — готово.
- Фаза 18-19 (PostgreSQL + Docker, релиз) — не начата.
- В проекте есть Telegram-бот и Mini App (фазы 15-16). Задача на потом:
  README.md с точными командами запуска бэкенда и бота, подключение Menu Button.

## Статус на 2026-12-16 (после wip bc4fb85)
Снапшот-паттерн частично реализован (snapshot pattern in progress):

### Реализовано
- **game_world.py**: в начале тика пакетная загрузка BilateralRelation в rel_map (canonical ключи a<b) и Country в country_map. Все sub-engines принимают `(rel_map, country_map)` вместо `session` и работают с dict-lookup (НОЛЬ ORM-запросов внутри цикла). В конце тика batch write: все watched объекты помечаются `r._dirty = True`, затем `session.add_all` на changed_rels/changed_coun без `session.merge`. WorldSnapshot autosave через `session.merge`. Паттерн заложен, engine order соблюдён.

### В памяти (in-memory variants), но требует проверки
- **trade.py**: `trade_flags_from_map(rel_map, a_id, b_id)` возвращает `(tariff, sanctions)` без DB — DONE (считывает из `rel`).
- **relations.py**: `drift_from_map(rel_map)` — mean reversion drift внутри tick; `declare_war_from_map(rel_map, a_id, b_id, day, session)` — создаёт/обновляет BilateralRelation и вызывает `react_to_event(session, rel, _WarEvent())` — ТРЕБУЕТ session (не может работать без него).
- **decision_engine.py**: `__init__(country_map, rel_map, world_id)` — принимает dicts; `_war_rule_matches` использует хардкод `rel.score < -70.0 and ratio > 1.3` вместо констант `_SCORE_THRESHOLD`/`_POWER_RATIO_THRESHOLD` — ТО ЭТО УЖЕ ИЗМЕНЕНИЕ МАТЕМАТИКИ (строка 71 в текущем коде), нарушает правило "don't change math". НЕ ПРОВЕРЯНО — НУЖНО ВЕРНУТЬ КОНСТАНТЫ ИЛИ ПРОВЕРИТЬ С ВЛАДЕЛЬЦЕМ.

### Плагины с silent fallback (silent no-ops/no regressions)
- **technology/engine.py**: `tech_multiplier(country_id, country_map=None)` → возвращает `1.0` без map (silently drops tech advantage). `invest_rd(c, rd_share, country_map=None, session=None)` → читает `country.technology_domains` из памяти, если no map — фоллбек (не артефакт, но может падать если нет manual attach).
- **infrastructure/engine.py**: `trade_multiplier(country_id, infrastructure_map=None)` → возвращает `1.0` без map (silently drops logistics multiplier — regression). `yearly_infra_tick(country)` теперь принимает `country` (правильно), но game_world вызывает `yearly_infra_tick(c.id)` — SIG mismatch (line 374 в game_world.py).
- **regions/engine.py**: `run_regions_tick(country, day=0)` читает `getattr(country, "regions", None)` — это NO-OPT, регионы не загружаются в snapshot (нет BatchRelation+Region загрузки), тем самым тайк инвалидно (или вообще игнорируется).

### Placeholder в ecology
- **ecology**: `update_pollution(c)` вызывается без аргумента `session` и `clean_tech_level` (строки 389-393 в game_world.py). Реальная сигнатура: `update_pollution(country, session, clean_tech_level=0)`.

### Military tick
- **does NOT use rel_map correctly**: line 471 в game_world.py имеет хардкод `day - 7` вместо `WAR_RESOLUTION_COOLDOWN_DAYS` (величина 7 совпадает, но константа не используется — нарушает DRY).

### Тесты
- **ни одного running test ещё**: ни один pytest запуск не сделан. В.notes от прошлого сеанса zápоминаются: sanctions rel_map timing issue, `declare_war_from_map` session=None issue, ecology placeholder, `yearly_infra_tick` signature mismatch, регрессии в tech/infrastructure/regions silent fallbacks, decision_engine thresholds changed.

### Ошибка в game_world.py (в текущем коде, см. строка 471)
- **Хардкод вместо константы**: `if (rel.resolved_day or 0) > day - 7:` → НУЖНО `WAR_RESOLUTION_COOLDOWN_DAYS`.

---

### Не начато
- Проверка/исправление всех silent fallbacks (regions, tech, infrastructure).
- Возврат decision_engine к константам (если они не изменены).
- Проверка/исправление ecology placeholder (сигнатура обновлённого `update_pollution`).
- Проверка/исправление `declare_war_from_map` session handling.
- Проверка/исправление military tick хардкода дня.
- Батчевая запись news engine (если события пишутся поштучно — включить в batch write) — НЕ ПРОВЕРЯНО.

---

### План adb работы (по схеме из DECISIONS.md)
1. Запустить полный тестовый стенд: `venv\Scripts\python.exe -m pytest tests -q --deselect tests/perf/test_tick_time.py` из backend.
2. По одному движку per plan: trade → relations/diplomacy → war/military → ecology → regions → tech → infrastructure → decision engine.
3. После каждого:
   - TDD: failing test first, verify RED, write GREEN, verify GREEN suite.
   - Исправить конкретную сигнатурную ошибку/placeholder/регрессию, не меняя математику/Seed/порядок округления.
   - Проверить детерминизм (sorted(rel_map.keys()) для пар, order вычислений).
4. После всех исправлений:
   - Все 112 тестов зелёные → коммит "perf: in-memory snapshot for tick loop".
   - Перф-тест mysql раз один: 30 тиков <= 10 с.
   - Симуляция 2010 на 12 месяцев → `simulation_2010_12m.txt` на рабочий стол (C:\Users\влад\Desktop\simulation_2010_12m.txt), содержащая: ВВП топ-5 до/после, стабильность, войны за год.

---

## Сделано 2026-12-16 (до следующего этапа)
- Снапшот-паттерн завершён: коммит 03ed142 (perf: squeeze tick loop under the
  30-tick 10s budget), 5 файлов, в origin/main. Перф-гейт пройден: 30 тиков за
  3.87с (бюджет 10с). Полный стенд: 111 passed (1 perf в deselect).
- Симуляция 2010 на 12 месяцев прогнана (190 стран, 365 тиков, ~43.5с):
  отчёт на рабочем столе, скрипт tools/sim_2010_12m.py (коммит 19ce9e0).
  Результаты: GDP статичен (у seed-стран нет секторов), approval заморожен на
  50.0 (в seed все 50.0 и нет партий), долг всех стран ушёл в минус
  (seed-налоги > фиксированных 14% расходов на ВВП + 1%/день процент
  компаундится, 1.01^365 ≈ 38.5x). Мусорные скретч-файлы (run_2010.py,
  sim_2010.py, test_import.py x2, backend/backend/, fixtures_with_remap.py)
  удалены — все были untracked, в git их и не было.

## Следующий этап — задачи (даны владельцем, 16.12.2026)
1. **Секторы в сид-данных для динамики GDP**: у countries_1991.json нет поля
   sectors -> compute_gdp пропускается, GDP всех стран статичен всю симуляцию.
   Завести в сиде набор секторов (доли/объёмы) для каждой из 190 стран,
   чтобы экономика двигала ВВП. (Самый простой вариант по умолчанию:
   процедурно сгенерировать сектора из gdp_usd/population с фиксированным
   seed'ом — без ручной правки данных.)
2. **Модель профицита казны**: при налогах выше фиксированных 14% ВВП
   (WAGE_BILL 0.10 + DEFENSE 0.02 + SUBSIDY 0.02) бюджет в вечном профиците,
   долг уходит в минус; 1%/день процент компаундит артефакт. Варианты:
   A) ПОТОЛОК: долг не ниже 0 (surplus гасит долг, дальше в резерв) —
      самый простой, рекомендация по умолчанию;
   B) ЭЛАСТИЧНЫЕ РАСХОДЫ: доли расходов зависят от страны (безработица,
      education_index, military) — профицит исчезает сам;
   C) симметричный интерес: отрицательный долг = госрезерв, проценты
      платятся «народу», т.е. interest с отрицательным знаком;
   D) комбо A+C. При правке — только через тест (TDD), детерминизм
   (порядок вычислений) сохранять.
3. **Разброс стартового approval**: в seed все 50.0 -> approval заморожен на
   всю симуляцию (выборы требуют партий, партий нет). Завернуть сид:
   approval по странам в диапазоне (например, 30-70, детерминированно
   от political_system/corruption_index), чтобы политика двигалась.

## Запуск тестов — ВАЖНО
- Только: venv\Scripts\python.exe -m pytest tests -q --deselect tests/perf/test_tick_time.py
  (запуск из backend).
- НИКОГДА не запускать pytest.exe напрямую — был ImportError в conftest из-за путей
  (python -m pytest добавляет текущую папку в путь поиска модулей).
- Перф-тест — один раз в конце, финальный гейт: 30 тиков <= 10 с.
- Временные скрипты — только в backend/tools. Рабочий стол не трогать
  (bat-файлы с рабочего стола уже удалены).

## resolved_day (Фазы 11-12)
- Кулдаун битв (1 раз в 7 игровых дней) — оставить.
- Урон 30% ВВП за одну битву — НА ПЕРЕСМОТР: слишком жёстко, привести к долям
  процента ВВП с зависимостью от сил сторон. Формулу боевых потерь показать
  владельцу ДО правки.
