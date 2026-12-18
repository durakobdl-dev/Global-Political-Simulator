"""Bot message texts — all user-facing strings in one place.

HTML formatting (parse_mode='HTML') is used throughout.
"""
from __future__ import annotations

from typing import Optional


# ──────────────────────────────────────────────────────────────────────
# Helpers
# ──────────────────────────────────────────────────────────────────────

def _flag(iso_a2: str) -> str:
    """Convert ISO 3166-1 alpha-2 to regional indicator emoji flag."""
    if not iso_a2 or len(iso_a2) != 2:
        return "🏳️"
    iso_a2 = iso_a2.upper()
    return "".join(chr(ord(c) + 127397) for c in iso_a2)


def _fmt_int(n: int) -> str:
    """Format integer with space as thousands separator (Russian style)."""
    return f"{n:,}".replace(",", " ")


def _fmt_float(n: float, decimals: int = 1) -> str:
    """Format float with space as thousands separator."""
    return f"{n:,.{decimals}f}".replace(",", " ")


def _delta_str(current: float, previous: Optional[float]) -> str:
    """Format delta with ▲/▼ and percentage."""
    if previous is None or previous == 0:
        return ""
    try:
        pct = ((current - previous) / abs(previous)) * 100
    except ZeroDivisionError:
        return ""
    if pct > 0:
        return f" ▲{pct:.1f}%"
    if pct < 0:
        return f" ▼{abs(pct):.1f}%"
    return ""


def _divider() -> str:
    return "━━━━━━━━━━━━━━━"


# ──────────────────────────────────────────────────────────────────────
# Message templates
# ──────────────────────────────────────────────────────────────────────

# ── /start / /menu ──
WELCOME_NEW = (
    "🌍 <b>Global Political Simulator</b>\n"
    "<i>Управляй страной, меняй историю</i>\n\n"
    "Ты — лидер нации с 1991 года. Принимай решения по экономике, "
    "политике и армии. Мир реагирует на каждый твой шаг."
)

WELCOME_RETURNING = (
    "🌍 <b>Global Political Simulator</b>\n"
    "<i>С возвращением, лидер {country_name}!</i>\n\n"
    "День {day}. Твой прогресс сохранён — продолжай управление."
)

# ── Main menu ──
MENU_TEXT = "📋 <b>Главное меню</b>\n<i>Выбери действие:</i>"

# ── Country dashboard /status ──
STATUS_HEADER = (
    "{flag} <b>{country_name}</b>  |  День {day}  |  {date_str}"
)

STATUS_ECONOMY = (
    "💰 <b>Экономика</b>\n"
    "  ВВП: <b>{gdp} USD</b> ({gdp_pc} на душу){gdp_delta}\n"
    "  Инфляция: <b>{inflation:.1f}%</b>{inflation_delta}\n"
    "  Безработица: <b>{unemployment:.1f}%</b>{unemployment_delta}\n"
    "  Бюджет: <b>{budget} USD</b>\n"
    "  Долг: <b>{debt} USD</b>\n"
    "  Резервы: <b>{reserves} USD</b>"
)

STATUS_POLITICS = (
    "🏛 <b>Политика</b>\n"
    "  Система: <b>{system}</b>\n"
    "  Поддержка: <b>{approval:.1f}%</b>{approval_delta}\n"
    "  Коррупция: <b>{corruption:.1f}%</b>\n"
    "  Налог: <b>{tax:.1f}%</b>\n"
    "  НИОКР: <b>{rd:.1f}%</b> бюджета"
)

STATUS_INTERNATIONAL = (
    "🌐 <b>Международное положение</b>\n"
    "  Население: <b>{population}</b>{pop_delta}\n"
    "  Еда: <b>{food:.0f}/100</b>\n"
    "  Здоровье: <b>{health:.0f}/100</b>\n"
    "  Образование: <b>{education:.0f}/100</b>"
)

STATUS_FOOTER = (
    "{divider}\n"
    "<i>Обновляется автоматически каждый игровой день</i>"
)


# ── Country selection ──
COUNTRY_SELECT_HEADER = (
    "🗺 <b>Выбор страны</b>\n"
    "<i>Регион: {region_name}  •  Страница {page}/{total_pages}</i>\n"
    "{divider}"
)

COUNTRY_SELECT_EMPTY = "В этом регионе пока нет доступных стран."

COUNTRY_SELECT_ITEM = (
    "{flag} <b>{name}</b>\n"
    "  <i>{system}</i>  |  ВВП: <b>{gdp} USD</b>  |  Нас.: <b>{pop}</b>"
)

COUNTRY_SELECT_FOOTER = (
    "{divider}\n"
    "<i>Нажми на страну, чтобы начать игру</i>"
)


# ── News ──
NEWS_HEADER = (
    "🗞 <b>Мировые новости</b>\n"
    "<i>День {day}  •  Страница {page}/{total_pages}</i>\n"
    "{divider}"
)

NEWS_ITEM = (
    "{icon} <b>{title}</b>\n"
    "<i>{date_str}</i>\n"
    "{body}"
)

NEWS_EMPTY = "Новостей пока нет. События появятся по ходу симуляции."

NEWS_FOOTER = (
    "{divider}\n"
    "<i>Нажми «Подробнее», чтобы открыть в игре</i>"
)

NEWS_ICONS = {
    "economy": "📉",
    "politics": "🏛",
    "military": "⚔️",
    "diplomacy": "🤝",
    "ecology": "🌿",
}

# ── Help ──
HELP_TEXT = (
    "ℹ️ <b>Помощь</b>\n\n"
    "<b>Что это?</b>\n"
    "Global Political Simulator — пошаговая геополитическая игра. "
    "Ты управляешь страной с 1991 года: экономика, политика, армия, дипломатия.\n\n"
    "<b>Основные команды</b>\n"
    "• /start — титульный экран и меню\n"
    "• /menu — главное меню (кнопками)\n"
    "• /status — сводка по твоей стране\n"
    "• /help — это сообщение\n\n"
    "<b>Как играть</b>\n"
    "1. Выбери страну через меню «🎮 Играть»\n"
    "2. Каждый игровой день (каждые {seconds_per_day} сек.) мир меняется\n"
    "3. Открывай веб-версию кнопкой «Open game» для глубокого управления\n"
    "4. Читай новости — они отражают реальные события в симуляции\n\n"
    "<b>Кнопки</b>\n"
    "Все действия доступны через кнопки — команды вводить не нужно.\n"
    "Кнопка «🔄 Обновить» редактирует сообщение на месте, не спамит."
)

# ── Errors ──
ERROR_GENERIC = (
    "😕 <b>Что-то пошло не так</b>\n\n"
    "Мы уже разбираемся. Попробуй ещё раз через минуту."
)

ERROR_COUNTRY_NOT_FOUND = (
    "😕 <b>Страна не найдена</b>\n\n"
    "Возможно, она уже выбрана другим игроком или удалена из игры.\n"
    "Вернись в меню и выбери другую."
)

ERROR_NO_PLAYER_COUNTRY = (
    "😕 <b>У тебя нет страны</b>\n\n"
    "Сначала выбери страну через меню «🎮 Играть» или «🆕 Новая игра»."
)

ERROR_CALLBACK_EXPIRED = (
    "😕 <b>Кнопка устарела</b>\n\n"
    "Это меню больше не активно. Нажми /menu для нового."
)

# ── Loading ──
LOADING = "⏳ <b>Загружаю…</b>"

# ── Success ──
SUCCESS_COUNTRY_SELECTED = (
    "✅ <b>Страна выбрана!</b>\n\n"
    "Ты теперь лидер {flag} <b>{name}</b>.\n"
    "Используй /status для сводки или открой веб-версию."
)

SUCCESS_REFRESHED = "✅ <b>Обновлено</b>"


# ──────────────────────────────────────────────────────────────────────
# Formatters — build final HTML messages from data
# ──────────────────────────────────────────────────────────────────────

def format_welcome(is_returning: bool = False, country_name: str = "", day: int = 0) -> str:
    if is_returning and country_name:
        return WELCOME_RETURNING.format(country_name=country_name, day=day)
    return WELCOME_NEW


def format_menu() -> str:
    return MENU_TEXT


def format_status(
    country: dict,
    day: int,
    date_str: str,
    prev: Optional[dict] = None,
) -> str:
    """Build the country dashboard message."""
    flag = _flag(country.get("id", ""))
    name = country.get("name", "—")
    divider = _divider()

    # Economy block
    gdp = _fmt_int(country.get("gdp_usd", 0))
    gdp_pc = _fmt_int(country.get("gdp_per_capita_usd", 0))
    inflation = country.get("inflation_pct", 0.0)
    unemployment = country.get("unemployment_pct", 0.0)
    budget = _fmt_int(country.get("gov_budget_usd", 0))
    debt = _fmt_int(country.get("public_debt_usd", 0))
    reserves = _fmt_int(country.get("reserves_usd", 0))
    approval = country.get("approval", 0.0)

    gdp_delta = _delta_str(country.get("gdp_usd", 0), prev.get("gdp_usd") if prev else None)
    inflation_delta = _delta_str(inflation, prev.get("inflation_pct") if prev else None)
    unemployment_delta = _delta_str(unemployment, prev.get("unemployment_pct") if prev else None)
    approval_delta = _delta_str(approval, prev.get("approval") if prev else None)

    economy = STATUS_ECONOMY.format(
        gdp=gdp, gdp_pc=gdp_pc, gdp_delta=gdp_delta,
        inflation=inflation, inflation_delta=inflation_delta,
        unemployment=unemployment, unemployment_delta=unemployment_delta,
        budget=budget, debt=debt, reserves=reserves,
    )

    # Politics block
    system = country.get("political_system", "—").capitalize()
    corruption = country.get("corruption_index", 0.0)
    tax = country.get("tax_rate_pct", 0.0)
    rd = country.get("rd_share", 0.0) * 100

    politics = STATUS_POLITICS.format(
        system=system,
        approval=approval, approval_delta=approval_delta,
        corruption=corruption,
        tax=tax,
        rd=rd,
    )

    # International block
    population = _fmt_int(country.get("population", 0))
    food = country.get("food_index", 0.0)
    health = country.get("health_index", 0.0)
    education = country.get("education_index", 0.0)
    pop_delta = _delta_str(country.get("population", 0), prev.get("population") if prev else None)

    international = STATUS_INTERNATIONAL.format(
        population=population, pop_delta=pop_delta,
        food=food, health=health, education=education,
    )

    header = STATUS_HEADER.format(
        flag=flag, country_name=name, day=day, date_str=date_str
    )

    footer = STATUS_FOOTER.format(divider=divider)

    return "\n\n".join([header, economy, politics, international, footer])


def format_country_select(
    countries: list[dict],
    region_name: str,
    page: int,
    total_pages: int,
) -> str:
    divider = _divider()
    header = COUNTRY_SELECT_HEADER.format(
        region_name=region_name, page=page, total_pages=total_pages, divider=divider
    )

    if not countries:
        return header + "\n\n" + COUNTRY_SELECT_EMPTY + "\n\n" + COUNTRY_SELECT_FOOTER.format(divider=divider)

    items = []
    for c in countries:
        flag = _flag(c.get("id", ""))
        name = c.get("name", "—")
        system = c.get("political_system", "—").capitalize()
        gdp = _fmt_int(c.get("gdp_usd", 0))
        pop = _fmt_int(c.get("population", 0))
        items.append(COUNTRY_SELECT_ITEM.format(
            flag=flag, name=name, system=system, gdp=gdp, pop=pop
        ))

    body = "\n\n".join(items)
    footer = COUNTRY_SELECT_FOOTER.format(divider=divider)

    return "\n\n".join([header, body, footer])


def format_news(
    items: list[dict],
    day: int,
    page: int,
    total_pages: int,
) -> str:
    divider = _divider()
    header = NEWS_HEADER.format(day=day, page=page, total_pages=total_pages, divider=divider)

    if not items:
        return header + "\n\n" + NEWS_EMPTY + "\n\n" + NEWS_FOOTER.format(divider=divider)

    news_items = []
    for item in items:
        cat = item.get("category", "")
        icon = NEWS_ICONS.get(cat, "📰")
        title = item.get("title", "")
        body = item.get("body", "")
        date_str = f"День {item.get('day', 0)}"
        news_items.append(NEWS_ITEM.format(
            icon=icon, title=title, date_str=date_str, body=body
        ))

    body = "\n\n".join(news_items)
    footer = NEWS_FOOTER.format(divider=divider)

    return "\n\n".join([header, body, footer])


def format_help(seconds_per_day: int) -> str:
    return HELP_TEXT.format(seconds_per_day=seconds_per_day)


def format_error(key: str) -> str:
    errors = {
        "generic": ERROR_GENERIC,
        "country_not_found": ERROR_COUNTRY_NOT_FOUND,
        "no_player_country": ERROR_NO_PLAYER_COUNTRY,
        "callback_expired": ERROR_CALLBACK_EXPIRED,
    }
    return errors.get(key, ERROR_GENERIC)


def format_loading() -> str:
    return LOADING


def format_success(key: str, **kwargs) -> str:
    if key == "country_selected":
        flag = _flag(kwargs.get("id", ""))
        name = kwargs.get("name", "—")
        return SUCCESS_COUNTRY_SELECTED.format(flag=flag, name=name)
    if key == "refreshed":
        return SUCCESS_REFRESHED
    return "✅ <b>Готово</b>"


# ──────────────────────────────────────────────────────────────────────
# Button labels (for keyboards.py)
# ──────────────────────────────────────────────────────────────────────

BTN_PLAY = "🎮 Играть"
BTN_NEW_GAME = "🆕 Новая игра"
BTN_MY_COUNTRY = "📊 Моя страна"
BTN_NEWS = "🗞 Новости мира"
BTN_HELP = "ℹ️ Помощь"
BTN_REFRESH = "🔄 Обновить"
BTN_OPEN_MAP = "🗺 Открыть карту"
BTN_BACK = "◀️ Назад"
BTN_NEXT = "Далее ▶️"
BTN_TO_MENU = "◀️ В меню"
BTN_SELECT_COUNTRY = "Выбрать"
BTN_DETAILS = "Подробнее"