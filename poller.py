import asyncio
import io
import logging
from datetime import datetime, timezone

import httpx
from telegram import Bot, InlineKeyboardButton, InlineKeyboardMarkup, InputFile
from telegram.error import BadRequest

import bufet_client
import formatter
import storage
from bufet_client import UnauthorizedError
from config import POLL_INTERVAL_ACTIVE, POLL_INTERVAL_IDLE

logger = logging.getLogger(__name__)


def _now_utc() -> datetime:
    return datetime.now(timezone.utc)


def _detect_changes(tracked: dict, order: dict) -> list[str]:
    ts = order.get("timestamps") or {}
    changes = []

    if ts.get("when_cooking_completed") and not tracked.get("has_cooking_completed"):
        changes.append("COOKING_COMPLETED")
    if ts.get("when_sended") and not tracked.get("has_sended"):
        changes.append("SENDED")
    if ts.get("when_delivered") and not tracked.get("has_delivered"):
        changes.append("DELIVERED")
    if ts.get("when_cancelled"):
        old_status = tracked.get("last_status", "")
        if old_status != "Cancelled":
            changes.append("CANCELLED")
    if order.get("order_status") == "Closed" and tracked.get("last_status") != "Closed":
        if "DELIVERED" not in changes:
            changes.append("CLOSED")

    return changes


async def _send_photo_safe(bot: Bot, chat_id: int, image_url: str, caption: str, reply_markup=None):
    try:
        await bot.send_photo(
            chat_id=chat_id,
            photo=image_url,
            caption=caption,
            parse_mode="HTML",
            reply_markup=reply_markup,
        )
        return
    except BadRequest:
        logger.info("Direct photo URL failed, downloading via httpx")
    except Exception as e:
        logger.warning("send_photo error: %s", e)

    image_data = await bufet_client.download_image(image_url)
    if image_data:
        try:
            await bot.send_photo(
                chat_id=chat_id,
                photo=InputFile(io.BytesIO(image_data), filename="order.jpg"),
                caption=caption,
                parse_mode="HTML",
                reply_markup=reply_markup,
            )
            return
        except Exception as e:
            logger.warning("send_photo with bytes failed: %s", e)

    await bot.send_message(
        chat_id=chat_id, text=caption, parse_mode="HTML", reply_markup=reply_markup
    )


async def _notify_new_order(bot: Bot, telegram_id: int, order: dict) -> None:
    text, image_url, buttons_data = formatter.format_new_order(order)

    reply_markup = None
    if buttons_data:
        keyboard = [[InlineKeyboardButton(b["text"], url=b["url"]) for b in buttons_data]]
        reply_markup = InlineKeyboardMarkup(keyboard)

    if image_url:
        await _send_photo_safe(bot, telegram_id, image_url, text, reply_markup)
    else:
        await bot.send_message(
            chat_id=telegram_id, text=text, parse_mode="HTML", reply_markup=reply_markup
        )


async def _notify_change(bot: Bot, telegram_id: int, order: dict, change: str) -> None:
    if change == "COOKING_COMPLETED":
        text = formatter.format_cooking_completed(order)
    elif change == "SENDED":
        text = formatter.format_sended(order)
    elif change == "DELIVERED":
        text = formatter.format_delivered(order)
    elif change == "CANCELLED":
        text = formatter.format_cancelled(order)
    elif change == "CLOSED":
        text = formatter.format_closed(order)
    else:
        return

    await bot.send_message(chat_id=telegram_id, text=text, parse_mode="HTML")


async def poll_loop(bot: Bot) -> None:
    logger.info("Poller started")
    http_client = httpx.AsyncClient(timeout=30)

    try:
        while True:
            try:
                users = await storage.get_active_users()
            except Exception as e:
                logger.error("Failed to get active users: %s", e, exc_info=True)
                await asyncio.sleep(10)
                continue

            for user in users:
                tid = user["telegram_id"]
                try:
                    has_active = await storage.has_active_orders(tid)
                    interval = POLL_INTERVAL_ACTIVE if has_active else POLL_INTERVAL_IDLE

                    if user.get("last_polled_at"):
                        try:
                            last = datetime.fromisoformat(user["last_polled_at"])
                            if last.tzinfo is None:
                                last = last.replace(tzinfo=timezone.utc)
                            elapsed = (_now_utc() - last).total_seconds()
                            if elapsed < interval:
                                continue
                        except (ValueError, TypeError):
                            pass

                    orders = await bufet_client.fetch_orders(
                        user["bufet_session"], user.get("xsrf_token"), http_client
                    )
                    await storage.update_last_polled(tid)

                    first_sync = await storage.is_first_sync(tid)

                    for order in orders:
                        tracked = await storage.get_tracked_order(order["id"])

                        if tracked is None:
                            if first_sync:
                                await storage.add_tracked(
                                    order, tid, finalized=storage.is_final(order)
                                )
                            else:
                                await _notify_new_order(bot, tid, order)
                                await storage.add_tracked(
                                    order, tid, finalized=storage.is_final(order)
                                )
                        else:
                            changes = _detect_changes(tracked, order)
                            for change in changes:
                                await _notify_change(bot, tid, order, change)
                            await storage.update_tracked(order)

                        if storage.is_final(order):
                            await storage.mark_finalized(order["id"])

                    if first_sync:
                        await storage.mark_first_sync_done(tid)

                except UnauthorizedError:
                    logger.warning("Session expired for user %d", tid)
                    try:
                        await bot.send_message(
                            chat_id=tid,
                            text="\u26a0\ufe0f Твоя сесія Bufet закінчилась. "
                            "Надішли новий cookie командою /update_cookie",
                        )
                    except Exception:
                        pass
                    await storage.deactivate_user(tid)
                except Exception as e:
                    logger.error("Poller error for user %d: %s", tid, e, exc_info=True)

            await asyncio.sleep(10)
    finally:
        await http_client.aclose()
        logger.info("Poller stopped")
