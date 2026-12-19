"""Місткість і характеристики аудиторії (розбіжність 1 з audit-task2.md)."""

from alembic import op

revision = "0003"
down_revision = "0002"


def upgrade() -> None:
    # Наявним аудиторіям місткість ставиться 1, щоб колонка могла бути обов'язковою;
    # викладач потім задає справжнє число.
    op.execute("ALTER TABLE resources ADD COLUMN capacity integer NOT NULL DEFAULT 1")
    op.execute("ALTER TABLE resources ALTER COLUMN capacity DROP DEFAULT")
    op.execute("ALTER TABLE resources ADD CONSTRAINT capacity_positive CHECK (capacity > 0)")
    op.execute("ALTER TABLE resources ADD COLUMN features varchar[] NOT NULL DEFAULT '{}'")


def downgrade() -> None:
    op.execute("ALTER TABLE resources DROP COLUMN features")
    op.execute("ALTER TABLE resources DROP COLUMN capacity")
