"""Small, idempotent PostgreSQL migrations for application-managed development schema changes."""

from sqlalchemy import inspect, text

from src.app.database.session import get_engine


def apply_auth_migration() -> None:
    """Add the nullable password hash column without touching existing banking data."""
    engine = get_engine()
    columns = {column["name"] for column in inspect(engine).get_columns("users")}
    if "password_hash" not in columns:
        with engine.begin() as connection:
            connection.execute(text("ALTER TABLE users ADD COLUMN password_hash VARCHAR(255)"))


def apply_notifications_migration() -> None:
    """Create the customer notification table and indexes idempotently."""
    engine = get_engine()
    if inspect(engine).has_table("notifications"):
        return
    with engine.begin() as connection:
        connection.execute(
            text(
                """
                CREATE TABLE IF NOT EXISTS notifications (
                    id UUID PRIMARY KEY,
                    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    transaction_id UUID NULL REFERENCES transactions(id) ON DELETE CASCADE,
                    title VARCHAR(160) NOT NULL CONSTRAINT ck_notifications_title_not_blank CHECK (char_length(title) > 0),
                    message TEXT NOT NULL CONSTRAINT ck_notifications_message_not_blank CHECK (char_length(message) > 0),
                    notification_type VARCHAR(50) NOT NULL,
                    is_read BOOLEAN NOT NULL DEFAULT FALSE,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                    CONSTRAINT uq_notifications_transaction_event UNIQUE (user_id, transaction_id, notification_type)
                )
                """
            )
        )
        connection.execute(
            text(
                "CREATE INDEX IF NOT EXISTS ix_notifications_user_read_created "
                "ON notifications (user_id, is_read, created_at)"
            )
        )
