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
- Front model with `attacker_won()`, `defender_won()`, `is_stale()`, `is_finished()` methods
- Front progress tracking: +3 per battle for winner, -3 per battle for loser, edge-based adjustment
- War endings (Phase 12): occupation, capitulation, truce after 90 stale days
- Reparations: 3% of loser GDP transferred to winner (except truce)
- Diplomacy: at_war → False, score ±30 (winner +30, loser -30, truce 0)
- War lifecycle managed in `game_world.run_military_tick()` with `_get_or_create_front()` and `end_war()`

### Проверено в тестах
- Front model methods (attacker_won, defender_won, is_stale, is_finished)
- end_war occupation: 3% GDP reparations applied
- end_war capitulation: 3% GDP reparations applied  
- end_war truce: no GDP changes, score = 0, at_war cleaned
- War progress → war ending conditions checked after each battle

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

## Сделано 2026-12-17 — задача 1 завершена (секторы в сид-данных)
- Архитектурное решение утверждено: sectors — настоящая колонка у Country
  (JSON-формат {name: {output_base, productivity}}), миграция
  alembic/versions/add_sectors_column.py (add_sectors_column, поверх
  add_pk_widen_to_string4), применена к dev data/gps.db.
- Тип SectorJSON (TypeDecorator over JSON) в app/models/country.py: в Python
  у Country.sectors всегда Sector-инстансы, в БД — plain dict; round-trip
  через process_bind_param / process_result_value. Country.__init__
  нормализует dict-сектора из JSON-пейлоадов (sim-скрипт и т.п.).
- load_seed.py записывает sectors через колонку; game_world.py
  _init_transient_country оставлен как safeguard (только trade_*).
- Регенерация data/historical/countries_1991.json: 190 стран, секторы по
  утверждённому правилу (3 сектора, доли от gdp_per_capita: <15k 70/15/15,
  15k–30k 30/30/40, ≥30k 10/30/60, services = остаток, без RNG).
  Тесты: tests/seed/test_build_seed.py + test_seed_validation.py
  (test_load_seed_normalizes_sectors, test_sectors_survive_commit_and_refetch
  — REGRESSION-тест на исходный баг «потеря атрибутов после commit+get»;
  слёзы monkeypatch-объекта и DEBUG-скрипты _diag_sectors*.py удалены).
- tech_mult НЕ статичен: run_tick предсоздаёт базовые Technology-домены
  (industry/services/agriculture/energy) для стран без строк — invest_rd
  двигает уровни, tech_multiplier реально влияет на GDP.
- Гейты: полный стенд 119 passed, перф-гейт 30 тиков за 6.75с (< 10с),
  симуляция 2010 (12 мес, 365 тиков): GDP УЖЕ ДВИГАЕТСЯ (US 6.396T -> 9.594T,
  +50% — потолок tech cap 1.5x), approval всё ещё 50.0 (задача 3), долг в
  минус (задача 2) — ожидаемо, они дальше по списку.

## Сделано 2026-12-17 — задачи 2 и 3 завершены
- Задача 2 (казна, вариант А): долг не ниже 0. update_budget_debt
  (app/services/economy/budget.py): surplus сначала гасит долг; остаток над
  полным погашением -> новая колонка reserves_usd (миграция
  add_reserves_column.py, server_default 0.0), а не компаунд в минус.
  Deterministic, порядок вычислений сохранён (deficit -> austerity ->
  interest -> floor). Тесты: tests/economy/test_budget.py (+4: floor,
  surplus<debt, 30-тик детерминизм, дефицит растит долг).
- Задача 3 (approval 30-70 детерминированно): approval_for(political_system,
  corruption_index) в build_seed_1991.py — базовый approval по политстрой
  (разброс) + коррупционный штраф, клам 30-70, без RNG. Сид-страны больше
  не сидят все на 50.0. Тесты: tests/seed/test_build_seed.py (+4: bands,
  spread, corruption penalty, determinism).
- game_world.py: _SNAPSHOT_FIELDS дополнен reserves_usd (колонка, которую
  двигает бюджетный движок).
- Итог симуляции 2010 (12 мес): approval range 38.0-60.0 (был 50.0-50.0),
  Debt/GDP 0%..0% (долг не уходит в минус), GDP движется. Полный стенд
  127 passed; перф-гейт (см. ниже).
- Собрано в коммит 872019d (14 файлов: модель + 2 миграции + сид-генератор
  + тесты + tools-отчёты), в origin/main (17.12). Следующее — пункты 4-5
  ниже (калибровка роста GDP + Reserves/медиана approval в sim-отчёте).

## Сделано 2026-12-18 — боевая фаза закрыта (валидатор жизненного цикла войны)
- Корневая причина «0 войн» в симуляции: БД симуляции не содержала BilateralRelation
  (сид — только страны) → rel_map пуст → AI-решатель без целей → дипломатический и
  военный каналы спали. Логика цикла была зелёна в юнит-тестах, но не валидировалась
  симуляцией.
- Посев отношений: app/services/diplomacy/relation_seed.py — детерминированно, без RNG,
  в стиле сид-канала (score/baseline — именованные банды; power_ratio = gdp[b]/gdp[a],
  как секторные веса от gdp_per_capita). 7 пар: US–JP, IN–ID (immediate −80), CA–CN
  (near_threshold −80), DE–FR (delayed −65→базлайн −80: дрейф пересекает −70 ≈ день 41),
  VE–CL (delayed −65→−75: ≈ день 69), гарды GR–PT (far −30) и CN–US (tense_no_war −60,
  пинится своим базлайном). Тесты: tests/diplomacy/test_relation_seed.py (+5).
- Фикс (а) stall: run_military_tick считает stall_days по игровым дням без НОВОГО
  рекорда |progress|: битва, поставившая рекорд, сбрасывает в 0; без рекорда
  (победитель переключился / равные силы) += дни с последней битвы. is_stale()
  проверяется ДО гейта битвы — тревус-путь достижим из тика. Тесты:
  tests/military/test_military_tick.py (+5: шаг фронта, trevus из тика, рост stall,
  ре-янкор базлайна, калибровочный гейт).
- Фикс (б) темп: FRONT_PROGRESS_STEP = 10.0 (+ edge ∈ [0,1], шаг 10–11 за битву) —
  100 прогресса ≈ 9–10 битв × кулдаун 7 дн. ≈ 63–70 дней (центр коридора 2–5 мес.,
  гейт теста 60–150). Битв за войну: 10 (было ~25–33 при шаге 3.0+edge).
- Нормализация в end_war: baseline → 0, score → +30/−30 (тревус 0). Дрейф не
  притягивает пару обратно через −70 → бесконечный поток ре-войн исключён
  по построению.
- Валидатор цикла (tools/sim_war_lifecycle.py, 12 мес., 190 стран, 365 тиков ~140с):
  5 войн, ВСЕ в коридоре 60–150 дн. (63–69 дн., средняя 66.6): DE–FR день 41→104
  (occupation), VE–CL 69→132 (capitulation), US–JP 1→70 (capitulation), IN–ID 1→70
  (capitulation), CA–CN 1→70 (occupation). Гарды GR–PT и CN–US войны не начали;
  at-war пар к концу года: 0 (поток войн не бесконечен). Репарации 3% ВВП
  проигравшего в отчёте по каждой войне; пост-войны счёты −1.5…−2.9, базлайны 0.
- Гейты: полный стенд 154 passed (1 perf в deselect, +10 новых тестов);
  перф-гейт 30 тиков за 8.44с (< 10с). Боевая фаза закрыта: цикл валидирован
  симуляцией, не только юнит-тестами.

## Следующий этап — задачи (даны владельцем, 16.12.2026)
1. ~~**Секторы в сид-данных для динамики GDP**~~ — сделано 17.12 (см. выше):
   колонка sectors (JSON + SectorJSON), миграция, сид с секторами по
   gdp_per_capita, tech-mult движется через базовые Technology-домены.
2. ~~**Модель профицита казны**~~ — сделано 17.12 (вариант А): долг не ниже
   0, surplus -> резерв (reserves_usd). См. «Сделано 2026-12-17 — задачи 2 и 3».
3. ~~**Разброс стартового approval**~~ — сделано 17.12: approval_for() сид
   approval 30-70 детерминированно от political_system/corruption_index.
4. ~~**Калибровка скорости роста GDP (даны владельцем, 17.12)**~~ — сделано
   17.12: гипотеза подтверждена зондом (tools/probe_gdp_calib.py): tech_mult
   применяется каждый тик (365/год), но flat cap 1.5 бился за ~30 тиков и
   держался весь год -> +50% у всех. Минимальная правка (боевую логику не
   трогали): cap стал зависимым от уровня развития (конвергенция) по
   seed-колонке gdp_per_capita_usd (статичная в тике — без осцилляций):
   развитые (>=15k, та же граница что у секторов) -> TECH_CAP_DEVELOPED 1.04
   (+4%/год, коридор 2-5%); развивающиеся (<15k) -> TECH_CAP_DEVELOPING 1.12
   (+12%/год, коридор 10-15%). engine.py: константы TECH_CAP_DEVELOPED/
   DEVELOPING + _tech_cap(country), test_tech.py +4 (RED->GREEN). Итог на
   полном сите (365 тиков): развитые n=19 все +4.0%/год; развивающиеся
   n=171 медиана +8.0% (0-12%). Перф-гейт 30 тиков 6.43с. Зонд
   tools/probe_gdp_calib.py оставлен (не одноразовый — инструмент
   калибровки, можно удалить при желании).
5. **Дополнить вывод sim-скрипта (tools/sim_2010_12m.py, 17.12)**: в
   отчёт добавить строки Reserves (суммарно по всем странам и топ-5 по
   reserves_usd) и медиану approval (вместо/вдобавок к min-max диапазону).

## Запуск тестов — ВАЖНО
- Только: venv\Scripts\python.exe -m pytest tests -q --deselect tests/perf/test_tick_time.py
  (запуск из backend).
- НИКОГДА не запускать pytest.exe напрямую — был ImportError в conftest из-за путей
  (python -m pytest добавляет текущую папку в путь поиска модулей).
- Перф-тест — один раз в конце, финальный гейт: 30 тиков <= 10 с.
- Временные скрипты — только в backend/tools. Рабочий стол не трогать
  (bat-файлы с рабочего стола уже удалены).

## Пуш после закрытия фазы — ПРАВИЛО (с 18.12.2026)
- После КАЖДОГО закрытого этапа/фазы (финальный коммит зелёный) — обязательный
  `git push` в origin (main): до этого всё лежало только локально. Порядок:
  (1) закоммитить остатки, (2) push, (3) показать вывод push и `git status`
  (ветка up-to-date / чистая). Без подтверждения синхронизации фаза не считается закрытой.

## resolved_day (Фазы 11-12)
- Кулдаун битв (1 раз в 7 игровых дней) — оставить.
- Урон 30% ВВП за одну битву — НА ПЕРЕСМОТР: слишком жёстко, привести к долям
  процента ВВП с зависимостью от сил сторон. Формулу боевых потерь показать
  владельцу ДО правки.

- Edge capping when loser strength is zero: edge clamped to 1 → maximum 8% loser loss (BASE_LOSS 3% + EDGE_K 5%); winner always loses flat 1% GDP per battle regardless of edge (design decision: avoids division by zero and keeps losses proportional to combat advantage).

## Сделано 2026-12-18 — фаза 18 (PostgreSQL)

- Конфиг (app/core/config.py): ADMIN_USERNAMES (строка, разбор через
  admin_usernames() — lower-cased set, case-insensitive); BOT_TOKEN — алиас
  TELEGRAM_BOT_TOKEN (property bot_token). Итог: ключи не зашиты, токен —
  env.
- app/main.py: /health теперь проверяет БД (SELECT 1) и отдаёт 503 при
  ошибке → readiness-прогон Render корректен. Lifespan: start_bot/stop_bot
  (aiogram polling в своём event loop внутри web-процесса) —
  один процесс (web + scheduler + bot polling), как требует бесплатный
  план Render.
- app/bot/middlewares.py: admin-проверка по username
  (ADMIN_USERNAMES) вместо GPS_ADMIN_USER_IDS; is_admin() ленивый
  (чтение env/settings при вызове).
- Миграции под PostgreSQL (оба правки критичны):
  * add_pk_widen_to_string4: была raw-SQLite DDL (не запускается на PG) —
    теперь ветка по dialect: SQLite — старый путь; PG — ALTER COLUMN TYPE
    VARCHAR(4) на 14 колонках (id/фКи всех таблиц, включая technologies
    и event_log, которых SQLite-путь пропускал — иначе FK остаются
    String(2) и отклоняют seed с 4-символьными ISO-кодами).
  * add_sectors_column: server_default='{}' рендерился как DEFAULT {}
    — синтаксическая ошибка PG; теперь sa.text("'{}'::json") (колонка
    native json, не jsonb — иначе cast не подходит).
- tools/rehearse_deploy.py: репетиция «как на Render» на локальном
  PostgreSQL 17 (17.12): alembic upgrade head (вся цепочка), parity
  alembic==create_all (18 таблиц), seed 190 стран через scripts/load_seed.py,
  3 тика GameWorld (committed, snapshots), single-process boot
  (lifespan: create_all + scheduler + bot polling), /health 200.
  Реальный цикл бит по цепочке миграций на PG прошёл.
- Тесты: tests/test_main.py (+7): admin_usernames парсер, /health 200/503
  (DB-down), start_bot/stop_bot в одном event loop + отключение без
  токена, is_admin по username (case-insensitive, no from_user).
- Гейты: полный стенд 161 passed (1 perf в deselect), перф не трогал.
- Результат репетиции на PG: ALL STEPS PASSED → готов к Render/Neon.
- Пуш после закрытия фазы (правило с 18.12): 20c5f1c + cdc10a9 в origin/main.
- Замечание: бинарь /bin/pg_ctl в роли установки; для репетиции
  достаточно уже работающего postgresql-x64-17 (PostgreSQL 17.12), что и
  использовалось. Если понадобится автостенд — поставить вручную.

## Сделано 2026-12-18 — фаза 19 (deploy)

- Готово в коде (без панелей):
  * backend/render.yaml: web service, startCommand = pip install
    requirements-prod.txt && alembic upgrade head && python -m app.main,
    healthCheck /health, envVariables из Dashboard (DATABASE_URL,
    TELEGRAM_BOT_TOKEN, BOT_TOKEN alias, ADMIN_API_KEY,
    ADMIN_USERNAMES).
  * backend/DEPLOY.md: пошагово от создания базы Neon до первого
    запуска + чеклист проверки (/health, /api/sim, /api/world, лог
    [bot] polling) + администраторские username + опционально локальный
    прогон на Neon.
  * BOT_TOKEN alias + config bot_token (см. фазу 18).
  * tools/rehearse_deploy.py — прогоняется на PG 17, ALL STEPS PASSED
    (симуляция ближайшего времени: код не менялся с 20c5f1c).
- НЕ сделано (по заданию владельца): реальный деплой в панель Render
  и подключение DATABASE_URL к Neon — владелец вставляет строку сам;
  ключи/токены в код не зашиты.
- Ожидаемые проверки в панели после выкладки: GET /health → 200
  {"status":"ok"}; GET /api/sim → day 0; GET /api/world → 190 стран;
  в логах Render — «[bot] polling»; в Neon — таблицы после
  alembic upgrade head (alembic_version = add_fronts_table).

## Сделано 2026-12-18 (вечер) — psycopg 3 драйвер и явный диалект

- Ошибка первого деплоя на Render: `ModuleNotFoundError: No module named
  'psycopg'` — SQLAlchemy 2.0 по умолчанию выбирает диалект `psycopg` (v3),
  а requirements-prod.txt содержал только `psycopg2-binary`.
- Решение (предпочтительное): добавлен `psycopg[binary]>=3` в
  requirements-prod.txt (автоматически тянет бинарный wheel); удалена
  зависимость от `psycopg2-binary` в проде (осталась в requirements.txt для
  совместимости локальных тестов, но игнорируется prod-командой).
- app/database/db.py: при запуске на PostgreSQL принудительно переписывает
  схему URL на `postgresql+psycopg://...` (если пришло `postgresql://` или
  `postgres://`), чтобы **везде** (runtime, alembic, rehearse) был один
  драйвер. Это снимает неопределённость при деплое.
- alembic/env.py: использует тот же `_DATABASE_URL` (с прибитым диалектом)
  — `alembic upgrade head` в startCommand Render не переключится на
  psycopg2.
- Тестирование локально:
  * `DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/gps_rehearsal`
    → alembic upgrade head: OK (add_fronts_table)
  * tools/rehearse_deploy.py: ALL STEPS PASSED (18 таблиц, 190 стран, 3
    тика, single-process boot, /health 200).
  * Neon-style URL `?sslmode=require` парсится корректно (на локалке
    падает «server does not support SSL» — ожидаемо, на Neon SSL есть).
- Гейты: полный стенд 161 passed (SQLite), перф не трогал.
- Пуш: следующий коммит подхватит Render и перевыложится автоматически.

## Сделано 2026-12-18 (вечер2) — fix(render): uvicorn entrypoint, PORT, task tracebacks

- Ошибка второго деплоя на Render: «Application exited early» через
  ~16 с, без traceback. Причина: `python -m app.main` только импортировал
  модуль, без `__main__` — процесс завершился, uvicorn не запускался.
- Исправление:
  * app/main.py: `main()` запускает `uvicorn.run(app, host="0.0.0.0",
    port=int(os.environ.get("PORT","8000")), log_level="info")` —
    блокирует процесс, слушает PORT от Render, биндит 0.0.0.0.
  * app/main.py + app/bot/main.py: monkey-patch `asyncio.create_task`
    → оборачивает callback в логирование полного traceback. Падение
    любой фоновой задачи (бот polling, scheduler тик) теперь видно в
    логах Render.
  * app/main.py: при старте логируются presence-only env vars
    (BOT_TOKEN, TELEGRAM_BOT_TOKEN, ADMIN_API_KEY, ADMIN_USERNAMES,
    DATABASE_URL), порт, строка "[app started]".
  * app/bot/main.py: `if __name__ == "__main__"` — standalone режим
    тоже покрыт task-death логированием.
- Тесты: 161 passed (SQLite).
- Репетиция (tools/rehearse_deploy.py, PG 17, postgresql+psycopg://):
  ALL STEPS PASSED (18 таблиц, 190 стран, 3 тика, single-process boot,
  /health 200).
- Пуш: fd0dba9 → origin/main. Render подхватит и перевыложится.

## Сделано 2026-12-18 (вечер3) — fix(render): /status молчал на prod

- Ошибка третьего деплоя на Render: бот отвечал на /start, но /status
  молчал. Traceback: httpx.ConnectError Connection refused в
  app/bot/routers.py: handle_status → client_api.get("/api/sim").
- Причина: app/bot/main.py зашивал `_API_BASE = GPS_API_BASE или
  http://localhost:8000`, а Render подаёт свой PORT (не 8000). Бот звонил
  на неправильный порт, и uvicorn ничего не слушал там.
- Исправление:
  * app/core.config.py: новое поле `PORT: int = 8000` и свойство
    `self_api_url` → `http://127.0.0.1:<PORT>`. Читает PORT из окружения
    так же, как uvicorn в main.py — один источник правды для адреса и
    порта.
  * app/bot/main.py: `_API_BASE = settings.self_api_url` — больше нет
    зашитого localhost:8000.
  * app/main.py: `port = settings.PORT` вместо
    `int(os.environ.get("PORT", "8000"))` — uvicorn и бот читают порт
    из одного места.
  * Убрал лишние упоминания localhost:8000 из requirements и кода (остался
    только GPS_WEB_URL по умолчанию — это внешний Mini App, не API).
  * DEPLOY.md: предупреждение — не выставлять PORT вручную (Render
    инжектит сам); PORT используется и вебом, и ботом.
- Тесты: +3 (test_self_api_url_default_8000,
  test_self_api_url_reads_port_env, test_uvicorn_uses_settings_port).
  Полный стенд: 164 passed (SQLite).
- Репетиция с PORT=10000: ALL STEPS PASSED — рассинхрон порта ловится
  локально.
- Пуш: следующий коммит (0d39ad6 +这次) → origin/main. Render
  подхватит и перевыложится.


