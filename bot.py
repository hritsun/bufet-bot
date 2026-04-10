import logging

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
)

import bufet_client
import formatter
import storage
from bufet_client import UnauthorizedError

logger = logging.getLogger(__name__)

START_TEXT = (
    "Привіт! Я бот для сповіщень про статуси замовлень Bufet \U0001f355\n\n"
    "Що вмію:\n"
    "- Сповіщати, коли твоє замовлення готове\n"
    "- Показувати склад, суму, час готовності\n"
    "- Надсилати нагадування про скасування чи видачу\n\n"
    "Щоб почати — потрібен cookie з сайту Bufet.\n"
    "Натисни /login і я розкажу, як його отримати."
)

LOGIN_TEXT = (
    "Щоб підключити бота до твого акаунта Bufet:\n\n"
    "1. Відкрий https://bufet-stage.ffsua.com/ у браузері (Chrome/Safari на Mac або ПК)\n"
    "2. Увійди зі свого номера телефону\n"
    "3. Відкрий DevTools (F12) \u2192 вкладка Application \u2192 Cookies \u2192 bufet-stage.ffsua.com\n"
    "4. Скопіюй значення <b>bufet_session</b> і <b>xsrf_token</b>\n"
    "5. Надішли їх мені в одному повідомленні у форматі:\n\n"
    "<code>/set_cookie bufet_session=ТВОЄ_ЗНАЧЕННЯ xsrf_token=ТВОЄ_ЗНАЧЕННЯ</code>\n\n"
    "\u26a0\ufe0f Увага: не відкривай додаток Bufet на телефоні одночасно з браузером — це може скинути сесію."
)

HELP_TEXT = (
    "<b>Команди бота:</b>\n\n"
    "/start — Привітання та інформація\n"
    "/login — Інструкція з підключення\n"
    "/set_cookie — Надіслати cookie для авторизації\n"
    "/update_cookie — Оновити cookie\n"
    "/status — Активні замовлення\n"
    "/stop — Видалити мої дані\n"
    "/help — Ця довідка"
)


def _parse_cookie_args(text: str) -> tuple[str | None, str | None]:
    bufet_session = None
    xsrf_token = None
    parts = text.split()
    for part in parts:
        if part.startswith("bufet_session="):
            bufet_session = part[len("bufet_session="):]
        elif part.startswith("xsrf_token="):
            xsrf_token = part[len("xsrf_token="):]
    return bufet_session, xsrf_token


async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(START_TEXT)


async def cmd_login(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_html(LOGIN_TEXT)


async def cmd_set_cookie(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    text = update.message.text or ""
    bufet_session, xsrf_token = _parse_cookie_args(text)

    if not bufet_session:
        await update.message.reply_html(
            "\u274c Не знайдено <b>bufet_session</b>. Формат:\n"
            "<code>/set_cookie bufet_session=ЗНАЧЕННЯ xsrf_token=ЗНАЧЕННЯ</code>"
        )
        return

    await update.message.reply_text("\u23f3 Перевіряю cookie...")

    try:
        orders = await bufet_client.fetch_orders(bufet_session, xsrf_token)
        user_id = None
        if orders:
            user_id = orders[0].get("user_id")

        await storage.upsert_user(
            telegram_id=update.effective_user.id,
            bufet_session=bufet_session,
            xsrf_token=xsrf_token,
            bufet_user_id=user_id,
        )

        active_count = sum(1 for o in orders if not storage.is_final(o))
        msg = "\u2705 Підключено! Спостерігаю за твоїми замовленнями."
        if active_count:
            msg += f"\n\U0001f4cb Знайдено активних замовлень: {active_count}"
        await update.message.reply_text(msg)

    except UnauthorizedError:
        await update.message.reply_text(
            "\u274c Cookie недійсний. Перевір, чи правильно скопіював."
        )
    except Exception as e:
        logger.error("set_cookie error: %s", e, exc_info=True)
        await update.message.reply_text(
            "\u274c Помилка при перевірці. Спробуй ще раз пізніше."
        )


async def cmd_update_cookie(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    text = update.message.text or ""
    bufet_session, xsrf_token = _parse_cookie_args(text)

    if not bufet_session:
        await update.message.reply_html(
            "Надішли cookie у форматі:\n"
            "<code>/update_cookie bufet_session=ЗНАЧЕННЯ xsrf_token=ЗНАЧЕННЯ</code>"
        )
        return

    await update.message.reply_text("\u23f3 Перевіряю cookie...")

    try:
        orders = await bufet_client.fetch_orders(bufet_session, xsrf_token)
        user_id = None
        if orders:
            user_id = orders[0].get("user_id")

        await storage.upsert_user(
            telegram_id=update.effective_user.id,
            bufet_session=bufet_session,
            xsrf_token=xsrf_token,
            bufet_user_id=user_id,
        )

        await update.message.reply_text(
            "\u2705 Cookie оновлено! Продовжую спостерігати."
        )

    except UnauthorizedError:
        await update.message.reply_text(
            "\u274c Cookie недійсний. Перевір, чи правильно скопіював."
        )
    except Exception as e:
        logger.error("update_cookie error: %s", e, exc_info=True)
        await update.message.reply_text(
            "\u274c Помилка при перевірці. Спробуй ще раз пізніше."
        )


async def cmd_status(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    tid = update.effective_user.id
    tracked = await storage.get_active_orders_for_user(tid)
    text = formatter.format_status_list(tracked)
    await update.message.reply_html(text)


async def cmd_stop(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    keyboard = InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("\u2705 Так, видалити", callback_data="stop_confirm"),
                InlineKeyboardButton("\u274c Ні", callback_data="stop_cancel"),
            ]
        ]
    )
    await update.message.reply_text(
        "Видалити всі твої дані з бота? Це не можна скасувати.",
        reply_markup=keyboard,
    )


async def callback_stop(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()

    if query.data == "stop_confirm":
        await storage.delete_user(query.from_user.id)
        await query.edit_message_text("\U0001f44b Дані видалено. Якщо захочеш повернутись — /start")
    else:
        await query.edit_message_text("Скасовано. Я продовжую працювати \U0001f355")


async def cmd_help(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_html(HELP_TEXT)


def register_handlers(app: Application) -> None:
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("login", cmd_login))
    app.add_handler(CommandHandler("set_cookie", cmd_set_cookie))
    app.add_handler(CommandHandler("update_cookie", cmd_update_cookie))
    app.add_handler(CommandHandler("status", cmd_status))
    app.add_handler(CommandHandler("stop", cmd_stop))
    app.add_handler(CommandHandler("help", cmd_help))
    app.add_handler(CallbackQueryHandler(callback_stop, pattern=r"^stop_"))
