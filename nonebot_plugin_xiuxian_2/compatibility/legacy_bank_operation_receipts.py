from __future__ import annotations
from ..infrastructure.database import backend as db_backend

from pathlib import Path
from typing import Any


class LegacyBankOperationReceiptRepository:
    """Read migrated bank replay receipts without creating or changing schema."""

    def __init__(self, database: str | Path) -> None:
        self.database = Path(database)

    def _read(self, table: str, operation_id: str, columns: tuple[str, ...]) -> dict[str, Any] | None:
        operation_id = str(operation_id).strip()
        if not operation_id:
            return None
        if not db_backend.table_exists(self.database, table):
            return None
        available = {name.lower() for name in db_backend.column_names(self.database, table)}
        if not {column.lower() for column in columns}.issubset(available):
            return None
        selected = ",".join(db_backend.quote_ident(column) for column in columns)
        row = db_backend.query_one(
            self.database,
            f"SELECT {selected} FROM {db_backend.quote_ident(table)} WHERE operation_id=?",
            (operation_id,),
        )
        return None if row is None else dict(row)

    def get_deposit_result(self, operation_id: str) -> dict[str, Any] | None:
        row = self._read(
            "bank_deposit_operations",
            operation_id,
            ("operation_id", "deposited", "interest", "wallet_stone", "saved_stone", "saved_at"),
        )
        if row is None:
            return None
        return {
            "status": "duplicate",
            "deposited": int(row["deposited"]),
            "interest": int(row["interest"]),
            "wallet_stone": int(row["wallet_stone"]),
            "saved_stone": int(row["saved_stone"]),
            "saved_at": str(row["saved_at"]),
        }

    def get_withdrawal_result(self, operation_id: str) -> dict[str, Any] | None:
        row = self._read(
            "bank_withdrawal_operations",
            operation_id,
            ("operation_id", "withdrawn", "interest", "wallet_stone", "saved_stone", "saved_at"),
        )
        if row is None:
            return None
        return {
            "status": "duplicate",
            "withdrawn": int(row["withdrawn"]),
            "interest": int(row["interest"]),
            "wallet_stone": int(row["wallet_stone"]),
            "saved_stone": int(row["saved_stone"]),
            "saved_at": str(row["saved_at"]),
        }

    def get_upgrade_result(self, operation_id: str) -> dict[str, Any] | None:
        row = self._read(
            "bank_upgrade_operations",
            operation_id,
            ("operation_id", "cost", "wallet_stone", "bank_level"),
        )
        if row is None:
            return None
        return {
            "status": "duplicate",
            "cost": int(row["cost"]),
            "wallet_stone": int(row["wallet_stone"]),
            "bank_level": str(row["bank_level"]),
        }

    def get_interest_result(self, operation_id: str) -> dict[str, Any] | None:
        row = self._read(
            "bank_interest_operations",
            operation_id,
            ("operation_id", "interest", "wallet_stone", "saved_at"),
        )
        if row is None:
            return None
        return {
            "status": "duplicate",
            "interest": int(row["interest"]),
            "wallet_stone": int(row["wallet_stone"]),
            "saved_at": str(row["saved_at"]),
        }


__all__ = ["LegacyBankOperationReceiptRepository"]
