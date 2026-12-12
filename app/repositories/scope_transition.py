"""Offline operator inventory and atomic verified scope mapping."""
from sqlalchemy import select

from app.core.institution import DEPARTMENTS, HOSTELS
from app.models import Base

SCOPE_COLUMNS = {
    "users": ("hostel_code", "department_code"), "rooms": ("hostel_code",),
    "complaints": ("hostel_code",), "hostel_activities": ("hostel_code",),
    "fee_ledger": ("hostel_code",), "notices": ("hostel_code", "department_code"),
    "payment_orders": ("hostel_code",), "hostel_settings": ("hostel_code",),
}
CODES = {"hostel_code": HOSTELS, "department_code": DEPARTMENTS}


def tables():
    return {name: Base.metadata.tables[name] for name in SCOPE_COLUMNS}


def inventory(connection, records):
    needed = {}
    for name, columns in SCOPE_COLUMNS.items():
        table = records[name]
        key = next(iter(table.primary_key))
        for row in connection.execute(select(key, *(table.c[col] for col in columns))).mappings():
            for col in columns:
                old = row[col]
                if old is not None and old not in CODES[col]:
                    identity = f"{name}:{row[key.name]}:{col}"
                    needed[identity] = {"from": old, "to": None}
    return needed


def ensure_consistent(connection, records):
    users, rooms, fee, activities, orders = (records[name] for name in
        ("users", "rooms", "fee_ledger", "hostel_activities", "payment_orders"))
    edges = [(users, "room_id", rooms), (fee, "assessment_id", fee),
             (activities, "session_id", activities), (activities, "attendance_id", activities),
             (activities, "visit_id", activities), (orders, "assessment_id", fee), (orders, "payment_id", fee),
             (activities, "complaint_id", records["complaints"]), (records["notices"], "supersedes_id", records["notices"])]
    for child, field, parent in edges:
        other = parent.alias()
        query = select(child.c.id).join(other, child.c[field] == other.c.id).where(
            child.c.hostel_code != other.c.hostel_code,
        )
        if connection.execute(query.limit(1)).first():
            raise ValueError(f"Scope map conflicts with the {child.name}.{field} relationship.")


def apply_scope_map(connection, proposed):
    if connection.dialect.name == "postgresql":
        connection.exec_driver_sql(
            "LOCK TABLE users, rooms, complaints, hostel_activities, fee_ledger, notices, "
            "payment_orders, hostel_settings IN SHARE ROW EXCLUSIVE MODE"
        )
    else:
        connection.exec_driver_sql("BEGIN IMMEDIATE")
    records = tables()
    expected = inventory(connection, records)
    if proposed.keys() != expected.keys():
        raise ValueError("The map must cover exactly the current inventory. Reload the inventory and review changes.")
    for key, record in expected.items():
        _, _, column = key.split(":")
        data = proposed[key]
        if not isinstance(data, dict) or data.get("from") != record["from"] or data.get("to") not in CODES[column]:
            raise ValueError("The map is incomplete or has an unapproved destination.")
    users = records["users"]
    protected = select(users.c.id, users.c.password_hash, users.c.role, users.c.is_active, users.c.room_id).order_by(users.c.id)
    before = connection.execute(protected).all()
    for address, item in proposed.items():
        name, identity, field = address.split(":")
        table = records[name]
        key = next(iter(table.primary_key))
        value = int(identity) if key.name == "id" else identity
        result = connection.execute(table.update().where(key == value, table.c[field] == item["from"])
                                    .values({field: item["to"]}))
        if result.rowcount != 1:
            raise ValueError("A scoped row changed during mapping. Retry with a fresh inventory.")
    ensure_consistent(connection, records)
    if inventory(connection, records) or connection.execute(protected).all() != before:
        raise ValueError("Post-mapping verification failed.")
    return len(proposed)
