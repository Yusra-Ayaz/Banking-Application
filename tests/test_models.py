"""Structural tests for the PostgreSQL ORM model foundation."""

from sqlalchemy import CheckConstraint, ForeignKeyConstraint

import src.app.models  # noqa: F401 - registers all mapped tables with Base metadata
from src.app.database.session import Base
from src.app.models import Account, Notification, Transaction, User


def test_all_models_are_registered_with_the_declarative_base() -> None:
    assert set(Base.metadata.tables) == {"users", "accounts", "transactions", "notifications"}
    assert User.__table__ is Base.metadata.tables["users"]
    assert Account.__table__ is Base.metadata.tables["accounts"]
    assert Transaction.__table__ is Base.metadata.tables["transactions"]
    assert Notification.__table__ is Base.metadata.tables["notifications"]


def test_user_and_account_schema_constraints() -> None:
    users = User.__table__
    accounts = Account.__table__

    assert users.c.id.primary_key
    assert users.c.email.unique
    assert accounts.c.id.primary_key
    assert accounts.c.account_number.unique
    assert accounts.c.balance.type.precision == 18
    assert accounts.c.balance.type.scale == 2
    assert any(
        isinstance(constraint, ForeignKeyConstraint)
        and constraint.elements[0].target_fullname == "users.id"
        for constraint in accounts.constraints
    )
    assert {constraint.name for constraint in accounts.constraints if isinstance(constraint, CheckConstraint)} == {
        "ck_accounts_balance_nonnegative",
        "ck_accounts_currency_code",
    }


def test_transaction_schema_constraints_and_relationships() -> None:
    transactions = Transaction.__table__

    assert transactions.c.id.primary_key
    assert transactions.c.reference.unique
    assert {constraint.name for constraint in transactions.constraints if isinstance(constraint, CheckConstraint)} == {
        "ck_transactions_amount_positive",
        "ck_transactions_currency_code",
        "ck_transactions_distinct_accounts",
    }
    foreign_key_targets = {
        foreign_key.target_fullname
        for constraint in transactions.constraints
        if isinstance(constraint, ForeignKeyConstraint)
        for foreign_key in constraint.elements
    }
    assert foreign_key_targets == {"accounts.id"}
    assert User.accounts.property.mapper.class_ is Account
    assert Account.outgoing_transactions.property.mapper.class_ is Transaction
    assert Account.incoming_transactions.property.mapper.class_ is Transaction
    assert Transaction.sender_account.property.mapper.class_ is Account
    assert Transaction.recipient_account.property.mapper.class_ is Account


def test_model_indexes_support_common_account_and_transaction_lookups() -> None:
    account_indexes = {index.name for index in Account.__table__.indexes}
    transaction_indexes = {index.name for index in Transaction.__table__.indexes}

    assert "ix_accounts_user_id_status" in account_indexes
    assert transaction_indexes >= {
        "ix_transactions_sender_created_at",
        "ix_transactions_recipient_created_at",
        "ix_transactions_status_created_at",
    }
    assert "ix_notifications_user_read_created" in {index.name for index in Notification.__table__.indexes}
