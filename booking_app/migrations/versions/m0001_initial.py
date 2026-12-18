"""Користувачі, ресурси, бронювання."""

from alembic import op

revision = "0001"
down_revision = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS btree_gist")
    op.execute("""
        CREATE TABLE users (
            id varchar PRIMARY KEY,
            name varchar NOT NULL,
            role varchar(16) NOT NULL
        )
    """)
    op.execute("""
        CREATE TABLE resources (
            id varchar PRIMARY KEY,
            name varchar NOT NULL UNIQUE,
            is_active boolean NOT NULL
        )
    """)
    op.execute("""
        CREATE TABLE bookings (
            id varchar PRIMARY KEY,
            resource_id varchar NOT NULL REFERENCES resources (id),
            user_id varchar NOT NULL REFERENCES users (id),
            starts_at timestamptz NOT NULL,
            ends_at timestamptz NOT NULL,
            status varchar(16) NOT NULL,
            created_at timestamptz NOT NULL,
            idempotency_key varchar,
            CONSTRAINT booking_period_valid CHECK (starts_at < ends_at),
            CONSTRAINT booking_idempotency UNIQUE (user_id, idempotency_key),
            CONSTRAINT booking_no_overlap EXCLUDE USING gist (
                resource_id WITH =, tstzrange(starts_at, ends_at) WITH &&
            ) WHERE (status = 'active')
        )
    """)


def downgrade() -> None:
    op.execute("DROP TABLE bookings, resources, users")
