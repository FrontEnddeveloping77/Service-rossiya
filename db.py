import os
import sqlite3
from datetime import datetime, timezone

import aiosqlite

from utils import normalize_plate_key

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    tg_id       INTEGER PRIMARY KEY,
    lang        TEXT,
    phone       TEXT,
    first_name  TEXT,
    created_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS workers (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name   TEXT NOT NULL,
    specialty   TEXT NOT NULL,
    phone       TEXT NOT NULL UNIQUE,
    tg_id       INTEGER UNIQUE,
    is_active   INTEGER NOT NULL DEFAULT 1,
    created_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS services (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT NOT NULL,
    name_key    TEXT NOT NULL,
    name_uz     TEXT,
    name_ru     TEXT,
    price       INTEGER NOT NULL CHECK (price > 0),
    currency    TEXT NOT NULL CHECK (currency IN ('RUB', 'UZS')),
    is_active   INTEGER NOT NULL DEFAULT 1,
    created_at  TEXT NOT NULL,
    UNIQUE (name_key, currency)
);

-- Bitta buyurtma = bitta mashina tashrifi
CREATE TABLE IF NOT EXISTS orders (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_tg_id  INTEGER,
    car_plate       TEXT,
    worker_id       INTEGER REFERENCES workers(id),
    status          TEXT NOT NULL DEFAULT 'new'
                    CHECK (status IN ('new', 'in_progress', 'done', 'cancelled')),
    created_at      TEXT NOT NULL,
    finished_at     TEXT
);

CREATE TABLE IF NOT EXISTS order_items (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id      INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
    service_id    INTEGER REFERENCES services(id),
    worker_id     INTEGER REFERENCES workers(id),
    service_name  TEXT NOT NULL,
    price         INTEGER NOT NULL,
    currency      TEXT NOT NULL,
    qty           INTEGER NOT NULL DEFAULT 1,
    status        TEXT NOT NULL DEFAULT 'in_progress'
                  CHECK (status IN ('in_progress', 'done')),
    finished_at   TEXT
);

-- Haqiqatda tushgan pul. Hisobotdagi "tushum" shu jadvaldan olinadi
CREATE TABLE IF NOT EXISTS payments (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id    INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
    amount      INTEGER NOT NULL CHECK (amount > 0),
    currency    TEXT NOT NULL CHECK (currency IN ('RUB', 'UZS')),
    created_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS worker_shifts (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    worker_id   INTEGER NOT NULL REFERENCES workers(id) ON DELETE CASCADE,
    arrived_at  TEXT NOT NULL,
    left_at     TEXT
);

CREATE TABLE IF NOT EXISTS daily_stats (
    stat_date   TEXT PRIMARY KEY,
    arrived     INTEGER NOT NULL DEFAULT 0,
    done        INTEGER NOT NULL DEFAULT 0,
    rub_total   INTEGER NOT NULL DEFAULT 0,
    uzs_total   INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS worker_daily_stats (
    worker_id      INTEGER NOT NULL REFERENCES workers(id) ON DELETE CASCADE,
    stat_date      TEXT NOT NULL,
    came           INTEGER NOT NULL DEFAULT 0,
    worked_seconds INTEGER NOT NULL DEFAULT 0,
    cars_done      INTEGER NOT NULL DEFAULT 0,
    rub_total      INTEGER NOT NULL DEFAULT 0,
    uzs_total      INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (worker_id, stat_date)
);

CREATE INDEX IF NOT EXISTS idx_orders_created   ON orders(created_at);
CREATE INDEX IF NOT EXISTS idx_orders_finished  ON orders(finished_at);
CREATE INDEX IF NOT EXISTS idx_payments_created ON payments(created_at);
CREATE INDEX IF NOT EXISTS idx_worker_shifts_worker ON worker_shifts(worker_id, left_at);
"""


def utcnow() -> str:
    """Bazada barcha vaqt UTC da, 'YYYY-MM-DD HH:MM:SS' ko'rinishida saqlanadi."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


class Database:
    def __init__(self, path: str):
        self.path = path
        self._conn = None

    async def connect(self) -> None:
        db_dir = os.path.dirname(self.path)
        if db_dir:
            os.makedirs(db_dir, exist_ok=True)
        self._conn = await aiosqlite.connect(self.path)
        self._conn.row_factory = aiosqlite.Row
        await self._conn.execute("PRAGMA foreign_keys = ON")
        await self._conn.execute("PRAGMA journal_mode = WAL")
        await self._conn.executescript(SCHEMA)

        columns = await self._conn.execute("PRAGMA table_info(services)")
        existing = {row[1] for row in await columns.fetchall()}
        if "name_uz" not in existing:
            await self._conn.execute("ALTER TABLE services ADD COLUMN name_uz TEXT")
            await self._conn.execute("UPDATE services SET name_uz = name WHERE name_uz IS NULL")
        if "name_ru" not in existing:
            await self._conn.execute("ALTER TABLE services ADD COLUMN name_ru TEXT")
            await self._conn.execute("UPDATE services SET name_ru = name_uz WHERE name_ru IS NULL")

        item_columns = await self._conn.execute("PRAGMA table_info(order_items)")
        item_existing = {row[1] for row in await item_columns.fetchall()}
        if "worker_id" not in item_existing:
            await self._conn.execute("ALTER TABLE order_items ADD COLUMN worker_id INTEGER REFERENCES workers(id)")
        if "status" not in item_existing:
            await self._conn.execute("ALTER TABLE order_items ADD COLUMN status TEXT NOT NULL DEFAULT 'in_progress'")
        if "finished_at" not in item_existing:
            await self._conn.execute("ALTER TABLE order_items ADD COLUMN finished_at TEXT")
        await self._conn.commit()

    async def close(self) -> None:
        if self._conn:
            await self._conn.close()

    # ---------- ichki yordamchilar ----------
    async def _one(self, sql: str, params=()):
        cur = await self._conn.execute(sql, params)
        row = await cur.fetchone()
        await cur.close()
        return dict(row) if row else None

    async def _all(self, sql: str, params=()):
        cur = await self._conn.execute(sql, params)
        rows = await cur.fetchall()
        await cur.close()
        return [dict(r) for r in rows]

    # ---------- foydalanuvchilar ----------
    async def get_user(self, tg_id: int):
        return await self._one("SELECT * FROM users WHERE tg_id = ?", (tg_id,))

    async def get_lang(self, tg_id: int) -> str:
        user = await self.get_user(tg_id)
        return user["lang"] if user and user["lang"] in ("uz", "ru") else "ru"

    async def upsert_user(self, tg_id: int, first_name: str) -> None:
        await self._conn.execute(
            "INSERT INTO users (tg_id, first_name, created_at) VALUES (?, ?, ?) "
            "ON CONFLICT(tg_id) DO UPDATE SET first_name = excluded.first_name",
            (tg_id, first_name, utcnow()),
        )
        await self._conn.commit()

    async def set_lang(self, tg_id: int, lang: str, first_name: str) -> None:
        await self._conn.execute(
            "INSERT INTO users (tg_id, lang, first_name, created_at) VALUES (?, ?, ?, ?) "
            "ON CONFLICT(tg_id) DO UPDATE SET lang = excluded.lang",
            (tg_id, lang, first_name, utcnow()),
        )
        await self._conn.commit()

    async def set_user_phone(self, tg_id: int, phone: str) -> None:
        await self._conn.execute("UPDATE users SET phone = ? WHERE tg_id = ?", (phone, tg_id))
        await self._conn.commit()

    async def find_user_by_phone(self, phone: str):
        return await self._one("SELECT * FROM users WHERE phone = ?", (phone,))

    # ---------- ishchilar ----------
    async def add_worker(self, full_name: str, specialty: str, phone: str):
        """Yangi ishchi id sini qaytaradi. Faol raqam band bo'lsa None, o'chirilgan raqam esa tiklanadi."""
        existing = await self._one("SELECT * FROM workers WHERE phone = ?", (phone,))
        if existing:
            if existing["is_active"]:
                return None
            cur = await self._conn.execute(
                "UPDATE workers SET full_name = ?, specialty = ?, is_active = 1, tg_id = NULL "
                "WHERE id = ?",
                (full_name, specialty, existing["id"]),
            )
            await self._conn.commit()
            return cur.lastrowid if cur.lastrowid else existing["id"]

        try:
            cur = await self._conn.execute(
                "INSERT INTO workers (full_name, specialty, phone, created_at) VALUES (?, ?, ?, ?)",
                (full_name, specialty, phone, utcnow()),
            )
            await self._conn.commit()
            return cur.lastrowid
        except sqlite3.IntegrityError:
            return None

    async def get_worker_by_tg(self, tg_id: int):
        return await self._one("SELECT * FROM workers WHERE tg_id = ? AND is_active = 1", (tg_id,))

    async def get_worker_by_phone(self, phone: str):
        return await self._one("SELECT * FROM workers WHERE phone = ?", (phone,))

    async def link_worker_tg(self, worker_id: int, tg_id: int) -> bool:
        """Ishchini Telegram akkauntiga bog'laydi. Boshqa akkauntga bog'langan bo'lsa, tegmaydi."""
        try:
            cur = await self._conn.execute(
                "UPDATE workers SET tg_id = ? WHERE id = ? AND is_active = 1 "
                "AND (tg_id IS NULL OR tg_id = ?)",
                (tg_id, worker_id, tg_id),
            )
            await self._conn.commit()
            return cur.rowcount > 0
        except sqlite3.IntegrityError:
            return False

    async def link_worker_by_phone(self, phone: str, tg_id: int):
        worker = await self.get_worker_by_phone(phone)
        if not worker or not worker["is_active"]:
            return None
        if worker["tg_id"] == tg_id:
            return worker
        if worker["tg_id"] is None and await self.link_worker_tg(worker["id"], tg_id):
            return await self.get_worker_by_phone(phone)
        return None

    async def list_workers(self):
        return await self._all("SELECT * FROM workers WHERE is_active = 1 ORDER BY full_name")

    async def deactivate_worker(self, worker_id: int) -> bool:
        cur = await self._conn.execute(
            "UPDATE workers SET is_active = 0, tg_id = NULL WHERE id = ? AND is_active = 1",
            (worker_id,),
        )
        await self._conn.commit()
        return cur.rowcount > 0

    async def get_worker(self, worker_id: int):
        return await self._one("SELECT * FROM workers WHERE id = ? AND is_active = 1", (worker_id,))

    async def update_worker(self, worker_id: int, **fields) -> bool:
        allowed = {"full_name", "specialty", "phone"}
        updates = {key: value for key, value in fields.items() if key in allowed}
        if not updates:
            return False
        try:
            set_clause = ", ".join(f"{key} = ?" for key in updates)
            cur = await self._conn.execute(
                f"UPDATE workers SET {set_clause} WHERE id = ? AND is_active = 1",
                (*updates.values(), worker_id),
            )
            await self._conn.commit()
            return cur.rowcount > 0
        except sqlite3.IntegrityError:
            return False

    # ---------- ishlar (xizmatlar) ----------
    async def add_service(self, name_uz: str, name_ru: str, price: int, currency: str):
        """Yangi ishni ikki tilda saqlaydi. O'zbek nomi va valyutada mavjud bo'lsa None."""
        try:
            cur = await self._conn.execute(
                "INSERT INTO services (name, name_key, name_uz, name_ru, price, currency, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (name_uz, name_uz.casefold(), name_uz, name_ru, price, currency, utcnow()),
            )
            await self._conn.commit()
            return cur.lastrowid
        except sqlite3.IntegrityError:
            return None

    async def list_services(self):
        return await self._all(
            "SELECT * FROM services WHERE is_active = 1 ORDER BY name_key, currency"
        )

    async def deactivate_service(self, service_id: int) -> bool:
        cur = await self._conn.execute(
            "UPDATE services SET is_active = 0 WHERE id = ? AND is_active = 1",
            (service_id,),
        )
        await self._conn.commit()
        return cur.rowcount > 0

    async def get_service(self, service_id: int):
        return await self._one("SELECT * FROM services WHERE id = ? AND is_active = 1", (service_id,))

    async def update_service(self, service_id: int, **fields) -> bool:
        allowed = {"name", "name_key", "name_uz", "name_ru", "price", "currency"}
        updates = {key: value for key, value in fields.items() if key in allowed}
        if not updates:
            return False
        try:
            set_clause = ", ".join(f"{key} = ?" for key in updates)
            cur = await self._conn.execute(
                f"UPDATE services SET {set_clause} WHERE id = ? AND is_active = 1",
                (*updates.values(), service_id),
            )
            await self._conn.commit()
            return cur.rowcount > 0
        except sqlite3.IntegrityError:
            return False

    # ---------- hisobot ----------
    async def create_customer_order(self, worker_id: int, car_plate: str, service_ids: list) -> dict:
        """Yangi mijoz buyurtmasini bir nechta xizmatlar bilan saqlaydi."""
        if not service_ids:
            return None
        cur = await self._conn.execute(
            "INSERT INTO orders (customer_tg_id, car_plate, worker_id, status, created_at) "
            "VALUES (?, ?, ?, 'new', ?)",
            (None, car_plate, worker_id, utcnow()),
        )
        order_id = cur.lastrowid
        for service_id in service_ids:
            service = await self.get_service(service_id)
            if not service:
                continue
            await self._conn.execute(
                "INSERT INTO order_items (order_id, service_id, worker_id, service_name, price, currency, qty, status) "
                "VALUES (?, ?, ?, ?, ?, ?, 1, 'in_progress')",
                (order_id, service_id, worker_id, service.get("name_uz") or service["name"], service["price"], service["currency"]),
            )
        await self._conn.commit()
        return await self._one("SELECT * FROM orders WHERE id = ?", (order_id,))

    async def create_car_order(
        self,
        car_plate: str,
        service_ids: list,
        custom_services: list,
        worker_id: int | None = None,
        assign_items: bool = True,
    ) -> dict:
        """Mashina buyurtmasini tayyor va qo'lda yozilgan xizmatlar bilan yaratadi."""
        items_to_insert = []
        for service_id in service_ids:
            service = await self.get_service(service_id)
            if service:
                items_to_insert.append((
                    service_id,
                    service.get("name_uz") or service["name"],
                    service["price"],
                    service["currency"],
                ))
        for custom in custom_services:
            items_to_insert.append((None, custom["name"], custom["price"], custom["currency"]))

        if not items_to_insert:
            return None

        item_worker_id = worker_id if assign_items else None
        order_status = "in_progress" if item_worker_id is not None else "new"
        cur = await self._conn.execute(
            "INSERT INTO orders (customer_tg_id, car_plate, worker_id, status, created_at) "
            "VALUES (NULL, ?, ?, ?, ?)",
            (car_plate, worker_id, order_status, utcnow()),
        )
        order_id = cur.lastrowid
        created_items = []
        for service_id, service_name, price, currency in items_to_insert:
            item_cur = await self._conn.execute(
                "INSERT INTO order_items (order_id, service_id, worker_id, service_name, price, currency, qty, status) "
                "VALUES (?, ?, ?, ?, ?, ?, 1, 'in_progress')",
                (order_id, service_id, item_worker_id, service_name, price, currency),
            )
            created_items.append(await self._one("SELECT * FROM order_items WHERE id = ?", (item_cur.lastrowid,)))
        await self._conn.commit()
        order = await self._one("SELECT * FROM orders WHERE id = ?", (order_id,))
        if order:
            order["items"] = [it for it in created_items if it]
        return order

    async def create_admin_car_order(self, car_plate: str, service_ids: list, custom_services: list) -> dict:
        """Admin mashina qabul qilganda ishchisiz buyurtma va xizmatlarni yaratadi."""
        return await self.create_car_order(car_plate, service_ids, custom_services, worker_id=None)

    async def list_open_orders(self):
        """Hali ishchiga biriktirilmagan xizmati bor faol mashinalar ro'yxati."""
        return await self._all(
            "SELECT o.* FROM orders o "
            "WHERE o.car_plate IS NOT NULL AND o.status IN ('new', 'in_progress') "
            "AND EXISTS (SELECT 1 FROM order_items oi WHERE oi.order_id = o.id AND oi.worker_id IS NULL AND oi.status = 'in_progress') "
            "ORDER BY o.id DESC LIMIT 20"
        )

    async def list_unassigned_order_items(self, order_id: int):
        return await self._all(
            "SELECT * FROM order_items "
            "WHERE order_id = ? AND worker_id IS NULL AND status = 'in_progress' "
            "ORDER BY id",
            (order_id,),
        )

    async def find_active_order_by_plate(self, car_plate: str):
        """Faol buyurtmalardan raqam bo'yicha mashina va hali olinmagan xizmatlarni topadi."""
        target = normalize_plate_key(car_plate)
        if not target:
            return None, []
        active_orders = await self._all(
            "SELECT * FROM orders "
            "WHERE car_plate IS NOT NULL AND status IN ('new', 'in_progress') "
            "ORDER BY id DESC"
        )
        matched_order = None
        for order in active_orders:
            if normalize_plate_key(order["car_plate"]) == target:
                if matched_order is None:
                    matched_order = order
                items = await self.list_unassigned_order_items(order["id"])
                if items:
                    return order, items
        return matched_order, []

    async def claim_order_items(self, order_id: int, worker_id: int, item_ids: list) -> list:
        """Ishchi tanlagan xizmatlarni unga biriktiradi va buyurtmani jarayonga o'tkazadi."""
        claimed = []
        for item_id in item_ids:
            cur = await self._conn.execute(
                "UPDATE order_items SET worker_id = ? "
                "WHERE id = ? AND order_id = ? AND worker_id IS NULL AND status = 'in_progress'",
                (worker_id, item_id, order_id),
            )
            if cur.rowcount > 0:
                row = await self._one("SELECT * FROM order_items WHERE id = ?", (item_id,))
                if row:
                    claimed.append(row)
        if claimed:
            await self._conn.execute(
                "UPDATE orders SET status = 'in_progress' WHERE id = ? AND status = 'new'",
                (order_id,),
            )
        await self._conn.commit()
        return claimed

    # ---------- ishchi keldi/ketdi ----------
    async def is_worker_at_work(self, worker_id: int, tz) -> bool:
        """Ishchi bugun ishxonaga kelganini va hali ketmaganini tekshiradi."""
        today_start_utc = (
            datetime.now(tz)
            .replace(hour=0, minute=0, second=0, microsecond=0)
            .astimezone(timezone.utc)
            .strftime("%Y-%m-%d %H:%M:%S")
        )
        row = await self._one(
            "SELECT 1 FROM worker_shifts "
            "WHERE worker_id = ? AND arrived_at >= ? AND left_at IS NULL LIMIT 1",
            (worker_id, today_start_utc),
        )
        return row is not None

    async def record_worker_arrival(self, worker_id: int) -> str:
        now = utcnow()
        await self._conn.execute(
            "INSERT INTO worker_shifts (worker_id, arrived_at) VALUES (?, ?)",
            (worker_id, now),
        )
        await self._conn.commit()
        return now

    async def record_worker_leave(self, worker_id: int) -> dict:
        now = utcnow()
        shift = await self._one(
            "SELECT * FROM worker_shifts WHERE worker_id = ? AND left_at IS NULL ORDER BY id DESC LIMIT 1",
            (worker_id,),
        )
        if shift:
            await self._conn.execute(
                "UPDATE worker_shifts SET left_at = ? WHERE worker_id = ? AND left_at IS NULL",
                (now, worker_id),
            )
            done_row = await self._one(
                "SELECT COUNT(*) AS c FROM order_items "
                "WHERE worker_id = ? AND status = 'done' AND finished_at >= ? AND finished_at <= ?",
                (worker_id, shift["arrived_at"], now),
            )
        else:
            done_row = await self._one(
                "SELECT COUNT(*) AS c FROM order_items WHERE worker_id = ? AND status = 'done'",
                (worker_id,),
            )
        active_row = await self._one(
            "SELECT COUNT(*) AS c FROM order_items WHERE worker_id = ? AND status = 'in_progress'",
            (worker_id,),
        )
        await self._conn.commit()
        return {
            "arrived_at": shift["arrived_at"] if shift else None,
            "left_at": now,
            "done_count": done_row["c"] if done_row else 0,
            "active_count": active_row["c"] if active_row else 0,
        }

    async def list_worker_order_items(self, worker_id: int):
        return await self._all(
            "SELECT oi.*, o.car_plate, o.created_at AS order_created_at "
            "FROM order_items oi JOIN orders o ON o.id = oi.order_id "
            "WHERE oi.worker_id = ? AND oi.status = 'in_progress' "
            "ORDER BY o.created_at DESC, oi.id",
            (worker_id,),
        )

    async def complete_order_item(self, item_id: int, worker_id: int) -> dict:
        item = await self._one(
            "SELECT oi.*, o.car_plate FROM order_items oi "
            "JOIN orders o ON o.id = oi.order_id "
            "WHERE oi.id = ? AND oi.worker_id = ? AND oi.status = 'in_progress'",
            (item_id, worker_id),
        )
        if not item:
            return None

        now = utcnow()
        await self._conn.execute(
            "UPDATE order_items SET status = 'done', finished_at = ? WHERE id = ?",
            (now, item_id),
        )

        pending = await self._one(
            "SELECT COUNT(*) AS c FROM order_items WHERE order_id = ? AND status = 'in_progress'",
            (item["order_id"],),
        )
        completed_order = False
        if pending["c"] == 0:
            await self._conn.execute(
                "UPDATE orders SET status = 'done', finished_at = ? WHERE id = ?",
                (now, item["order_id"]),
            )
            existing = await self._one(
                "SELECT id FROM payments WHERE order_id = ? LIMIT 1",
                (item["order_id"],),
            )
            if not existing:
                totals = await self._all(
                    "SELECT currency, SUM(price) AS total FROM order_items "
                    "WHERE order_id = ? GROUP BY currency",
                    (item["order_id"],),
                )
                for total in totals:
                    await self._conn.execute(
                        "INSERT INTO payments (order_id, amount, currency, created_at) VALUES (?, ?, ?, ?)",
                        (item["order_id"], total["total"], total["currency"], now),
                    )
            completed_order = True

        await self._conn.commit()
        item["completed_order"] = completed_order
        return item

    async def create_public_customer_order(self, customer_tg_id: int, service_ids: list) -> dict:
        """Oddiy mijozning tanlangan xizmatlari bilan yangi buyurtma yaratadi."""
        if not service_ids:
            return None
        cur = await self._conn.execute(
            "INSERT INTO orders (customer_tg_id, car_plate, worker_id, status, created_at) "
            "VALUES (?, NULL, NULL, 'new', ?)",
            (customer_tg_id, utcnow()),
        )
        order_id = cur.lastrowid
        for service_id in service_ids:
            service = await self.get_service(service_id)
            if not service:
                continue
            await self._conn.execute(
                "INSERT INTO order_items (order_id, service_id, service_name, price, currency, qty) "
                "VALUES (?, ?, ?, ?, ?, 1)",
                (order_id, service_id, service["name"], service["price"], service["currency"]),
            )
        await self._conn.commit()
        return await self._one("SELECT * FROM orders WHERE id = ?", (order_id,))

    async def create_car_order(
        self,
        car_plate: str,
        service_ids: list,
        custom_services: list,
        worker_id: int | None = None,
        assign_items: bool = True,
    ) -> dict:
        """Mashina buyurtmasini tayyor va qo'lda yozilgan xizmatlar bilan yaratadi."""
        items_to_insert = []
        for service_id in service_ids:
            service = await self.get_service(service_id)
            if service:
                items_to_insert.append((
                    service_id,
                    service.get("name_uz") or service["name"],
                    service["price"],
                    service["currency"],
                ))
        for custom in custom_services:
            items_to_insert.append((None, custom["name"], custom["price"], custom["currency"]))

        if not items_to_insert:
            return None

        item_worker_id = worker_id if assign_items else None
        order_status = "in_progress" if item_worker_id is not None else "new"
        cur = await self._conn.execute(
            "INSERT INTO orders (customer_tg_id, car_plate, worker_id, status, created_at) "
            "VALUES (NULL, ?, ?, ?, ?)",
            (car_plate, worker_id, order_status, utcnow()),
        )
        order_id = cur.lastrowid
        created_items = []
        for service_id, service_name, price, currency in items_to_insert:
            item_cur = await self._conn.execute(
                "INSERT INTO order_items (order_id, service_id, worker_id, service_name, price, currency, qty, status) "
                "VALUES (?, ?, ?, ?, ?, ?, 1, 'in_progress')",
                (order_id, service_id, item_worker_id, service_name, price, currency),
            )
            created_items.append(await self._one("SELECT * FROM order_items WHERE id = ?", (item_cur.lastrowid,)))
        await self._conn.commit()
        order = await self._one("SELECT * FROM orders WHERE id = ?", (order_id,))
        if order:
            order["items"] = [it for it in created_items if it]
        return order

    async def create_admin_car_order(self, car_plate: str, service_ids: list, custom_services: list) -> dict:
        """Admin mashina qabul qilganda ishchisiz buyurtma va xizmatlarni yaratadi."""
        return await self.create_car_order(car_plate, service_ids, custom_services, worker_id=None)

    async def list_open_orders(self):
        """Hali ishchiga biriktirilmagan xizmati bor faol mashinalar ro'yxati."""
        return await self._all(
            "SELECT o.* FROM orders o "
            "WHERE o.car_plate IS NOT NULL AND o.status IN ('new', 'in_progress') "
            "AND EXISTS (SELECT 1 FROM order_items oi WHERE oi.order_id = o.id AND oi.worker_id IS NULL AND oi.status = 'in_progress') "
            "ORDER BY o.id DESC LIMIT 20"
        )

    async def list_unassigned_order_items(self, order_id: int):
        return await self._all(
            "SELECT * FROM order_items "
            "WHERE order_id = ? AND worker_id IS NULL AND status = 'in_progress' "
            "ORDER BY id",
            (order_id,),
        )

    async def find_active_order_by_plate(self, car_plate: str):
        """Faol buyurtmalardan raqam bo'yicha mashina va hali olinmagan xizmatlarni topadi."""
        target = normalize_plate_key(car_plate)
        if not target:
            return None, []
        active_orders = await self._all(
            "SELECT * FROM orders "
            "WHERE car_plate IS NOT NULL AND status IN ('new', 'in_progress') "
            "ORDER BY id DESC"
        )
        matched_order = None
        for order in active_orders:
            if normalize_plate_key(order["car_plate"]) == target:
                if matched_order is None:
                    matched_order = order
                items = await self.list_unassigned_order_items(order["id"])
                if items:
                    return order, items
        return matched_order, []

    async def claim_order_items(self, order_id: int, worker_id: int, item_ids: list) -> list:
        """Ishchi tanlagan xizmatlarni unga biriktiradi va buyurtmani jarayonga o'tkazadi."""
        claimed = []
        for item_id in item_ids:
            cur = await self._conn.execute(
                "UPDATE order_items SET worker_id = ? "
                "WHERE id = ? AND order_id = ? AND worker_id IS NULL AND status = 'in_progress'",
                (worker_id, item_id, order_id),
            )
            if cur.rowcount > 0:
                row = await self._one("SELECT * FROM order_items WHERE id = ?", (item_id,))
                if row:
                    claimed.append(row)
        if claimed:
            await self._conn.execute(
                "UPDATE orders SET status = 'in_progress' WHERE id = ? AND status = 'new'",
                (order_id,),
            )
        await self._conn.commit()
        return claimed

    # ---------- ishchi keldi/ketdi ----------
    async def is_worker_at_work(self, worker_id: int, tz) -> bool:
        """Ishchi bugun ishxonaga kelganini va hali ketmaganini tekshiradi."""
        today_start_utc = (
            datetime.now(tz)
            .replace(hour=0, minute=0, second=0, microsecond=0)
            .astimezone(timezone.utc)
            .strftime("%Y-%m-%d %H:%M:%S")
        )
        row = await self._one(
            "SELECT 1 FROM worker_shifts "
            "WHERE worker_id = ? AND arrived_at >= ? AND left_at IS NULL LIMIT 1",
            (worker_id, today_start_utc),
        )
        return row is not None

    async def record_worker_arrival(self, worker_id: int) -> str:
        now = utcnow()
        await self._conn.execute(
            "INSERT INTO worker_shifts (worker_id, arrived_at) VALUES (?, ?)",
            (worker_id, now),
        )
        await self._conn.commit()
        return now

    async def record_worker_leave(self, worker_id: int) -> dict:
        now = utcnow()
        shift = await self._one(
            "SELECT * FROM worker_shifts WHERE worker_id = ? AND left_at IS NULL ORDER BY id DESC LIMIT 1",
            (worker_id,),
        )
        if shift:
            await self._conn.execute(
                "UPDATE worker_shifts SET left_at = ? WHERE worker_id = ? AND left_at IS NULL",
                (now, worker_id),
            )
            done_row = await self._one(
                "SELECT COUNT(*) AS c FROM order_items "
                "WHERE worker_id = ? AND status = 'done' AND finished_at >= ? AND finished_at <= ?",
                (worker_id, shift["arrived_at"], now),
            )
        else:
            done_row = await self._one(
                "SELECT COUNT(*) AS c FROM order_items WHERE worker_id = ? AND status = 'done'",
                (worker_id,),
            )
        active_row = await self._one(
            "SELECT COUNT(*) AS c FROM order_items WHERE worker_id = ? AND status = 'in_progress'",
            (worker_id,),
        )
        await self._conn.commit()
        return {
            "arrived_at": shift["arrived_at"] if shift else None,
            "left_at": now,
            "done_count": done_row["c"] if done_row else 0,
            "active_count": active_row["c"] if active_row else 0,
        }

    async def list_active_orders(self):
        return await self._all(
            "SELECT * FROM orders WHERE car_plate IS NOT NULL AND status IN ('new', 'in_progress') "
            "ORDER BY id DESC"
        )

    async def list_worker_editable_orders(self, worker_id: int):
        return await self._all(
            "SELECT * FROM orders o "
            "WHERE o.car_plate IS NOT NULL AND o.status IN ('new', 'in_progress') "
            "AND (o.worker_id = ? OR EXISTS (SELECT 1 FROM order_items oi WHERE oi.order_id = o.id AND oi.worker_id = ?)) "
            "AND NOT EXISTS (SELECT 1 FROM order_items oi WHERE oi.order_id = o.id AND oi.worker_id IS NOT NULL AND oi.worker_id != ?) "
            "ORDER BY o.id DESC",
            (worker_id, worker_id, worker_id),
        )

    async def can_worker_edit_order(self, order_id: int, worker_id: int) -> bool:
        row = await self._one(
            "SELECT o.id FROM orders o "
            "WHERE o.id = ? AND o.car_plate IS NOT NULL AND o.status IN ('new', 'in_progress') "
            "AND (o.worker_id = ? OR EXISTS (SELECT 1 FROM order_items oi WHERE oi.order_id = o.id AND oi.worker_id = ?)) "
            "AND NOT EXISTS (SELECT 1 FROM order_items oi WHERE oi.order_id = o.id AND oi.worker_id IS NOT NULL AND oi.worker_id != ?)",
            (order_id, worker_id, worker_id, worker_id),
        )
        return row is not None

    async def get_order(self, order_id: int):
        return await self._one("SELECT * FROM orders WHERE id = ?", (order_id,))

    async def list_order_items(self, order_id: int):
        return await self._all(
            "SELECT * FROM order_items WHERE order_id = ? ORDER BY id",
            (order_id,),
        )

    async def get_order_item(self, item_id: int):
        return await self._one("SELECT * FROM order_items WHERE id = ?", (item_id,))

    async def update_order_plate(self, order_id: int, car_plate: str) -> bool:
        cur = await self._conn.execute(
            "UPDATE orders SET car_plate = ? WHERE id = ? AND status IN ('new', 'in_progress')",
            (car_plate, order_id),
        )
        await self._conn.commit()
        return cur.rowcount > 0

    async def update_order_item_price(self, item_id: int, order_id: int, price: int, currency: str) -> bool:
        cur = await self._conn.execute(
            "UPDATE order_items SET price = ?, currency = ? "
            "WHERE id = ? AND order_id = ? AND status = 'in_progress'",
            (price, currency, item_id, order_id),
        )
        await self._conn.commit()
        return cur.rowcount > 0

    async def delete_order_item(self, item_id: int, order_id: int) -> str:
        """Buyurtma xizmatini o'chiradi. 'ok', 'last' yoki 'not_found' qaytaradi."""
        item = await self._one(
            "SELECT id FROM order_items WHERE id = ? AND order_id = ? AND status = 'in_progress'",
            (item_id, order_id),
        )
        if not item:
            return "not_found"
        cnt = await self._one("SELECT COUNT(*) AS c FROM order_items WHERE order_id = ?", (order_id,))
        if cnt and cnt["c"] <= 1:
            return "last"
        await self._conn.execute("DELETE FROM order_items WHERE id = ?", (item_id,))
        await self._conn.commit()
        return "ok"

    async def add_items_to_order(
        self,
        order_id: int,
        service_ids: list,
        custom_services: list,
        worker_id: int | None = None,
    ) -> int:
        order = await self._one(
            "SELECT * FROM orders WHERE id = ? AND status IN ('new', 'in_progress')",
            (order_id,),
        )
        if not order:
            return 0
        items_to_insert = []
        for service_id in service_ids:
            service = await self.get_service(service_id)
            if service:
                items_to_insert.append((
                    service_id,
                    service.get("name_uz") or service["name"],
                    service["price"],
                    service["currency"],
                ))
        for custom in custom_services:
            items_to_insert.append((None, custom["name"], custom["price"], custom["currency"]))
        if not items_to_insert:
            return 0
        for service_id, service_name, price, currency in items_to_insert:
            await self._conn.execute(
                "INSERT INTO order_items (order_id, service_id, worker_id, service_name, price, currency, qty, status) "
                "VALUES (?, ?, ?, ?, ?, ?, 1, 'in_progress')",
                (order_id, service_id, worker_id, service_name, price, currency),
            )
        await self._conn.commit()
        return len(items_to_insert)

    async def delete_order(self, order_id: int) -> bool:
        cur = await self._conn.execute(
            "DELETE FROM orders WHERE id = ? AND status IN ('new', 'in_progress')",
            (order_id,),
        )
        await self._conn.commit()
        return cur.rowcount > 0

    async def cleanup_old_data(self, tz) -> dict:
        """O'tgan kunlarning smena va tafsilotlarini tozalaydi, hisobot raqamlarini daily_stats da saqlab qoladi."""
        now_local = datetime.now(tz)
        today_start_local = now_local.replace(hour=0, minute=0, second=0, microsecond=0)
        today_start_utc = today_start_local.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")

        def to_local_date(utc_str: str) -> str:
            dt = datetime.strptime(utc_str, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
            return dt.astimezone(tz).strftime("%Y-%m-%d")

        old_shifts = await self._all(
            "SELECT * FROM worker_shifts WHERE arrived_at < ?",
            (today_start_utc,),
        )
        worker_delta = {}

        def add_worker_stat(
            worker_id: int,
            date_str: str,
            came: int = 0,
            worked_seconds: int = 0,
            cars_done: int = 0,
            rub: int = 0,
            uzs: int = 0,
        ) -> None:
            entry = worker_delta.setdefault((worker_id, date_str), [0, 0, 0, 0, 0])
            entry[0] = max(entry[0], came)
            entry[1] += worked_seconds
            entry[2] += cars_done
            entry[3] += rub
            entry[4] += uzs

        for shift in old_shifts:
            secs = 0
            if shift["left_at"]:
                a_dt = datetime.strptime(shift["arrived_at"], "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
                l_dt = datetime.strptime(shift["left_at"], "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
                secs = max(0, int((l_dt - a_dt).total_seconds()))
            add_worker_stat(shift["worker_id"], to_local_date(shift["arrived_at"]), came=1, worked_seconds=secs)

        shifts_cur = await self._conn.execute(
            "DELETE FROM worker_shifts WHERE arrived_at < ?",
            (today_start_utc,),
        )
        shifts_deleted = shifts_cur.rowcount

        old_orders = await self._all(
            "SELECT * FROM orders "
            "WHERE status IN ('done', 'cancelled') "
            "AND created_at < ? "
            "AND (finished_at IS NULL OR finished_at < ?)",
            (today_start_utc, today_start_utc),
        )

        stats_delta = {}

        def add_stat(date_str: str, arrived: int = 0, done: int = 0, rub: int = 0, uzs: int = 0) -> None:
            entry = stats_delta.setdefault(date_str, [0, 0, 0, 0])
            entry[0] += arrived
            entry[1] += done
            entry[2] += rub
            entry[3] += uzs

        old_order_ids = []
        for order in old_orders:
            old_order_ids.append(order["id"])
            if order["status"] != "cancelled" and order["car_plate"]:
                add_stat(to_local_date(order["created_at"]), arrived=1)
            if order["status"] == "done" and order["finished_at"]:
                add_stat(to_local_date(order["finished_at"]), done=1)
                done_items = await self._all(
                    "SELECT worker_id, price, currency, finished_at FROM order_items "
                    "WHERE order_id = ? AND worker_id IS NOT NULL AND status = 'done'",
                    (order["id"],),
                )
                per_worker = {}
                for it in done_items:
                    w_entry = per_worker.setdefault(it["worker_id"], [order["finished_at"], 0, 0])
                    if it["finished_at"] and it["finished_at"] > w_entry[0]:
                        w_entry[0] = it["finished_at"]
                    if it["currency"] == "RUB":
                        w_entry[1] += it["price"]
                    elif it["currency"] == "UZS":
                        w_entry[2] += it["price"]
                for wid, (w_fin, w_rub, w_uzs) in per_worker.items():
                    add_worker_stat(wid, to_local_date(w_fin), cars_done=1, rub=w_rub, uzs=w_uzs)

            order_payments = await self._all(
                "SELECT amount, currency, created_at FROM payments WHERE order_id = ?",
                (order["id"],),
            )
            for pay in order_payments:
                p_date = to_local_date(pay["created_at"])
                if pay["currency"] == "RUB":
                    add_stat(p_date, rub=pay["amount"])
                elif pay["currency"] == "UZS":
                    add_stat(p_date, uzs=pay["amount"])

        for date_str, (arrived, done, rub, uzs) in stats_delta.items():
            await self._conn.execute(
                "INSERT INTO daily_stats (stat_date, arrived, done, rub_total, uzs_total) "
                "VALUES (?, ?, ?, ?, ?) "
                "ON CONFLICT(stat_date) DO UPDATE SET "
                "arrived = daily_stats.arrived + excluded.arrived, "
                "done = daily_stats.done + excluded.done, "
                "rub_total = daily_stats.rub_total + excluded.rub_total, "
                "uzs_total = daily_stats.uzs_total + excluded.uzs_total",
                (date_str, arrived, done, rub, uzs),
            )

        month_start_date = today_start_local.strftime("%Y-%m-01")
        for (wid, date_str), (came, worked_seconds, cars_done, rub, uzs) in worker_delta.items():
            if date_str < month_start_date:
                continue
            await self._conn.execute(
                "INSERT INTO worker_daily_stats "
                "(worker_id, stat_date, came, worked_seconds, cars_done, rub_total, uzs_total) "
                "VALUES (?, ?, ?, ?, ?, ?, ?) "
                "ON CONFLICT(worker_id, stat_date) DO UPDATE SET "
                "came = MAX(worker_daily_stats.came, excluded.came), "
                "worked_seconds = worker_daily_stats.worked_seconds + excluded.worked_seconds, "
                "cars_done = worker_daily_stats.cars_done + excluded.cars_done, "
                "rub_total = worker_daily_stats.rub_total + excluded.rub_total, "
                "uzs_total = worker_daily_stats.uzs_total + excluded.uzs_total",
                (wid, date_str, came, worked_seconds, cars_done, rub, uzs),
            )

        wds_cur = await self._conn.execute(
            "DELETE FROM worker_daily_stats WHERE stat_date < ?",
            (month_start_date,),
        )

        for order_id in old_order_ids:
            await self._conn.execute("DELETE FROM orders WHERE id = ?", (order_id,))

        await self._conn.commit()
        if shifts_deleted > 0 or old_order_ids or wds_cur.rowcount > 0:
            await self._conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        return {
            "shifts_deleted": shifts_deleted,
            "orders_archived": len(old_order_ids),
            "worker_stats_cleared": wds_cur.rowcount,
        }

    async def worker_month_stats(self, worker_id: int, start_utc: str, end_utc: str, tz) -> dict:
        """Ishchining joriy oydagi kelgan kunlari, ishlagan soati, mashinalar soni va keltirgan tushumi."""
        def to_local_date(utc_str: str) -> str:
            dt = datetime.strptime(utc_str, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
            return dt.astimezone(tz).strftime("%Y-%m-%d")

        start_date = to_local_date(start_utc)
        end_date = to_local_date(end_utc)
        now_dt = datetime.now(timezone.utc)
        today_start_utc = (
            datetime.now(tz)
            .replace(hour=0, minute=0, second=0, microsecond=0)
            .astimezone(timezone.utc)
            .strftime("%Y-%m-%d %H:%M:%S")
        )

        came_dates = set()
        worked_seconds = 0
        cars_done = 0
        income_map = {"RUB": 0, "UZS": 0}

        archived_rows = await self._all(
            "SELECT * FROM worker_daily_stats "
            "WHERE worker_id = ? AND stat_date >= ? AND stat_date < ?",
            (worker_id, start_date, end_date),
        )
        for row in archived_rows:
            if row["came"]:
                came_dates.add(row["stat_date"])
            worked_seconds += row["worked_seconds"]
            cars_done += row["cars_done"]
            income_map["RUB"] += row["rub_total"]
            income_map["UZS"] += row["uzs_total"]

        live_shifts = await self._all(
            "SELECT * FROM worker_shifts "
            "WHERE worker_id = ? AND arrived_at >= ? AND arrived_at < ?",
            (worker_id, start_utc, end_utc),
        )
        for shift in live_shifts:
            came_dates.add(to_local_date(shift["arrived_at"]))
            a_dt = datetime.strptime(shift["arrived_at"], "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
            if shift["left_at"]:
                l_dt = datetime.strptime(shift["left_at"], "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
                worked_seconds += max(0, int((l_dt - a_dt).total_seconds()))
            elif shift["arrived_at"] >= today_start_utc:
                worked_seconds += max(0, int((now_dt - a_dt).total_seconds()))

        live_items = await self._all(
            "SELECT order_id, price, currency FROM order_items "
            "WHERE worker_id = ? AND status = 'done' AND finished_at >= ? AND finished_at < ?",
            (worker_id, start_utc, end_utc),
        )
        live_order_ids = set()
        for item in live_items:
            live_order_ids.add(item["order_id"])
            if item["currency"] in income_map:
                income_map[item["currency"]] += item["price"]
        cars_done += len(live_order_ids)

        income_list = [
            {"currency": cur, "total": total}
            for cur, total in sorted(income_map.items())
            if total > 0
        ]
        return {
            "days_came": len(came_dates),
            "worked_seconds": worked_seconds,
            "cars_done": cars_done,
            "income": income_list,
        }

    async def report(self, start_utc: str, end_utc: str, tz=None) -> dict:
        arrived = await self._one(
            "SELECT COUNT(*) AS c FROM orders "
            "WHERE car_plate IS NOT NULL AND created_at >= ? AND created_at < ? AND status != 'cancelled'",
            (start_utc, end_utc),
        )
        done = await self._one(
            "SELECT COUNT(*) AS c FROM orders "
            "WHERE status = 'done' AND finished_at >= ? AND finished_at < ?",
            (start_utc, end_utc),
        )
        income = await self._all(
            "SELECT currency, SUM(amount) AS total FROM payments "
            "WHERE created_at >= ? AND created_at < ? GROUP BY currency ORDER BY currency",
            (start_utc, end_utc),
        )

        arrived_total = arrived["c"]
        done_total = done["c"]
        income_map = {r["currency"]: r["total"] for r in income}

        if start_utc <= "1970-01-02" and end_utc >= "2999-01-01":
            archived = await self._one(
                "SELECT COALESCE(SUM(arrived), 0) AS a, COALESCE(SUM(done), 0) AS d, "
                "COALESCE(SUM(rub_total), 0) AS rub, COALESCE(SUM(uzs_total), 0) AS uzs "
                "FROM daily_stats"
            )
        else:
            ref_tz = tz or timezone.utc
            start_date = datetime.strptime(start_utc, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc).astimezone(ref_tz).strftime("%Y-%m-%d")
            end_date = datetime.strptime(end_utc, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc).astimezone(ref_tz).strftime("%Y-%m-%d")
            archived = await self._one(
                "SELECT COALESCE(SUM(arrived), 0) AS a, COALESCE(SUM(done), 0) AS d, "
                "COALESCE(SUM(rub_total), 0) AS rub, COALESCE(SUM(uzs_total), 0) AS uzs "
                "FROM daily_stats WHERE stat_date >= ? AND stat_date < ?",
                (start_date, end_date),
            )

        if archived:
            arrived_total += archived["a"]
            done_total += archived["d"]
            if archived["rub"]:
                income_map["RUB"] = income_map.get("RUB", 0) + archived["rub"]
            if archived["uzs"]:
                income_map["UZS"] = income_map.get("UZS", 0) + archived["uzs"]

        income_list = [
            {"currency": cur, "total": total}
            for cur, total in sorted(income_map.items())
            if total > 0
        ]
        return {"arrived": arrived_total, "done": done_total, "income": income_list}

    # ---------- test ma'lumotlari (faqat DEBUG=1 da ishlatiladi) ----------
    async def create_demo_data(self) -> None:
        now = utcnow()
        demo = [
            ("done", [("RUB", 500)]),
            ("done", [("UZS", 150000), ("UZS", 50000)]),
            ("in_progress", [("RUB", 300)]),
            ("new", []),
        ]
        for status, payments in demo:
            cur = await self._conn.execute(
                "INSERT INTO orders (car_plate, status, created_at, finished_at) VALUES ('DEMO', ?, ?, ?)",
                (status, now, now if status == "done" else None),
            )
            for currency, amount in payments:
                await self._conn.execute(
                    "INSERT INTO payments (order_id, amount, currency, created_at) VALUES (?, ?, ?, ?)",
                    (cur.lastrowid, amount, currency, now),
                )
        await self._conn.commit()

    async def clear_demo_data(self) -> None:
        await self._conn.execute(
            "DELETE FROM payments WHERE order_id IN (SELECT id FROM orders WHERE car_plate = 'DEMO')"
        )
        await self._conn.execute("DELETE FROM orders WHERE car_plate = 'DEMO'")
        await self._conn.commit()
