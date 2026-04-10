import aiosqlite
from datetime import datetime, timezone

_db_path: str = ""


async def init(db_path: str) -> None:
    global _db_path
    _db_path = db_path
    async with aiosqlite.connect(_db_path) as db:
        await db.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                telegram_id INTEGER PRIMARY KEY,
                bufet_user_id INTEGER,
                bufet_session TEXT NOT NULL,
                xsrf_token TEXT,
                added_at TEXT NOT NULL,
                last_polled_at TEXT,
                is_active INTEGER DEFAULT 1,
                first_sync_done INTEGER DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS tracked_orders (
                bufet_order_id INTEGER PRIMARY KEY,
                telegram_id INTEGER NOT NULL,
                last_status TEXT,
                has_cooking_completed INTEGER DEFAULT 0,
                has_sended INTEGER DEFAULT 0,
                has_delivered INTEGER DEFAULT 0,
                is_finalized INTEGER DEFAULT 0,
                first_seen_at TEXT NOT NULL,
                last_updated_at TEXT,
                FOREIGN KEY (telegram_id) REFERENCES users(telegram_id)
            );

            CREATE INDEX IF NOT EXISTS idx_tracked_telegram ON tracked_orders(telegram_id);
            CREATE INDEX IF NOT EXISTS idx_tracked_finalized ON tracked_orders(is_finalized);
            """
        )


def _conn():
    return aiosqlite.connect(_db_path)


async def upsert_user(
    telegram_id: int,
    bufet_session: str,
    xsrf_token: str | None,
    bufet_user_id: int | None = None,
) -> None:
    now = datetime.now(timezone.utc).isoformat()
    async with _conn() as db:
        await db.execute(
            """
            INSERT INTO users (telegram_id, bufet_user_id, bufet_session, xsrf_token, added_at, is_active, first_sync_done)
            VALUES (?, ?, ?, ?, ?, 1, 0)
            ON CONFLICT(telegram_id) DO UPDATE SET
                bufet_session = excluded.bufet_session,
                xsrf_token = excluded.xsrf_token,
                bufet_user_id = COALESCE(excluded.bufet_user_id, users.bufet_user_id),
                is_active = 1,
                first_sync_done = 0
            """,
            (telegram_id, bufet_user_id, bufet_session, xsrf_token, now),
        )
        await db.commit()


async def get_active_users() -> list[dict]:
    async with _conn() as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute(
            "SELECT * FROM users WHERE is_active = 1"
        )
        rows = await cursor.fetchall()
        return [dict(r) for r in rows]


async def update_last_polled(telegram_id: int) -> None:
    now = datetime.now(timezone.utc).isoformat()
    async with _conn() as db:
        await db.execute(
            "UPDATE users SET last_polled_at = ? WHERE telegram_id = ?",
            (now, telegram_id),
        )
        await db.commit()


async def deactivate_user(telegram_id: int) -> None:
    async with _conn() as db:
        await db.execute(
            "UPDATE users SET is_active = 0 WHERE telegram_id = ?",
            (telegram_id,),
        )
        await db.commit()


async def delete_user(telegram_id: int) -> None:
    async with _conn() as db:
        await db.execute(
            "DELETE FROM tracked_orders WHERE telegram_id = ?", (telegram_id,)
        )
        await db.execute(
            "DELETE FROM users WHERE telegram_id = ?", (telegram_id,)
        )
        await db.commit()


async def is_first_sync(telegram_id: int) -> bool:
    async with _conn() as db:
        cursor = await db.execute(
            "SELECT first_sync_done FROM users WHERE telegram_id = ?",
            (telegram_id,),
        )
        row = await cursor.fetchone()
        if row is None:
            return True
        return row[0] == 0


async def mark_first_sync_done(telegram_id: int) -> None:
    async with _conn() as db:
        await db.execute(
            "UPDATE users SET first_sync_done = 1 WHERE telegram_id = ?",
            (telegram_id,),
        )
        await db.commit()


async def has_active_orders(telegram_id: int) -> bool:
    async with _conn() as db:
        cursor = await db.execute(
            "SELECT 1 FROM tracked_orders WHERE telegram_id = ? AND is_finalized = 0 LIMIT 1",
            (telegram_id,),
        )
        return await cursor.fetchone() is not None


async def get_tracked_order(bufet_order_id: int) -> dict | None:
    async with _conn() as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute(
            "SELECT * FROM tracked_orders WHERE bufet_order_id = ?",
            (bufet_order_id,),
        )
        row = await cursor.fetchone()
        return dict(row) if row else None


async def add_tracked(
    order: dict, telegram_id: int, finalized: bool = False
) -> None:
    now = datetime.now(timezone.utc).isoformat()
    ts = order.get("timestamps") or {}
    async with _conn() as db:
        await db.execute(
            """
            INSERT OR IGNORE INTO tracked_orders
            (bufet_order_id, telegram_id, last_status,
             has_cooking_completed, has_sended, has_delivered,
             is_finalized, first_seen_at, last_updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                order["id"],
                telegram_id,
                order.get("order_status"),
                1 if ts.get("when_cooking_completed") else 0,
                1 if ts.get("when_sended") else 0,
                1 if ts.get("when_delivered") else 0,
                1 if finalized else 0,
                now,
                now,
            ),
        )
        await db.commit()


async def update_tracked(order: dict) -> None:
    now = datetime.now(timezone.utc).isoformat()
    ts = order.get("timestamps") or {}
    finalized = is_final(order)
    async with _conn() as db:
        await db.execute(
            """
            UPDATE tracked_orders SET
                last_status = ?,
                has_cooking_completed = ?,
                has_sended = ?,
                has_delivered = ?,
                is_finalized = ?,
                last_updated_at = ?
            WHERE bufet_order_id = ?
            """,
            (
                order.get("order_status"),
                1 if ts.get("when_cooking_completed") else 0,
                1 if ts.get("when_sended") else 0,
                1 if ts.get("when_delivered") else 0,
                1 if finalized else 0,
                now,
                order["id"],
            ),
        )
        await db.commit()


async def mark_finalized(bufet_order_id: int) -> None:
    async with _conn() as db:
        await db.execute(
            "UPDATE tracked_orders SET is_finalized = 1 WHERE bufet_order_id = ?",
            (bufet_order_id,),
        )
        await db.commit()


async def get_active_orders_for_user(telegram_id: int) -> list[dict]:
    async with _conn() as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute(
            "SELECT * FROM tracked_orders WHERE telegram_id = ? AND is_finalized = 0",
            (telegram_id,),
        )
        rows = await cursor.fetchall()
        return [dict(r) for r in rows]


def is_final(order: dict) -> bool:
    status = order.get("order_status", "")
    ts = order.get("timestamps") or {}
    if status in ("Closed", "Cancelled"):
        return True
    if ts.get("when_cancelled") or ts.get("when_delivered"):
        return True
    return False
