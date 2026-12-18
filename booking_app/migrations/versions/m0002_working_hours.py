"""Робочі години й заявки, що чекають на розгляд викладача."""

from alembic import op

revision = "0002"
down_revision = "0001"


def upgrade() -> None:
    op.execute("""
        CREATE TABLE working_hours (
            id integer PRIMARY KEY CHECK (id = 1),
            days varchar NOT NULL,
            opens time NOT NULL,
            closes time NOT NULL,
            zone varchar NOT NULL
        )
    """)
    # Типово четвер і п'ятниця з 10:00 до 16:00 за Києвом (spec.md).
    op.execute("INSERT INTO working_hours VALUES (1, '3,4', '10:00', '16:00', 'Europe/Kyiv')")
    # Заявка, що очікує, теж займає час. Обмеження перебудовується з блокуванням таблиці:
    # на навчальному обсязі це частки секунди.
    op.execute("ALTER TABLE bookings DROP CONSTRAINT booking_no_overlap")
    op.execute("""
        ALTER TABLE bookings ADD CONSTRAINT booking_no_overlap EXCLUDE USING gist (
            resource_id WITH =, tstzrange(starts_at, ends_at) WITH &&
        ) WHERE (status IN ('active', 'pending'))
    """)


def downgrade() -> None:
    op.execute("ALTER TABLE bookings DROP CONSTRAINT booking_no_overlap")
    op.execute("""
        ALTER TABLE bookings ADD CONSTRAINT booking_no_overlap EXCLUDE USING gist (
            resource_id WITH =, tstzrange(starts_at, ends_at) WITH &&
        ) WHERE (status = 'active')
    """)
    op.execute("DROP TABLE working_hours")
