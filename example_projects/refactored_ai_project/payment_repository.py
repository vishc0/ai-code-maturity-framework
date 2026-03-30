"""
payment_repository.py — Data access layer for payment operations.

Isolates all database I/O from business logic.
Business logic never touches DB directly — it calls this repository.
"""
import logging
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)


class PaymentRepository:
    """
    Encapsulates all database operations for the payment domain.
    Inject a db connection at construction — enables testing with mock connections.
    """

    def __init__(self, db_connection) -> None:
        self._db = db_connection

    def get_user_by_id(self, user_id: str) -> Optional[Dict]:
        """Fetch user record by ID. Returns None if not found."""
        try:
            with self._db.cursor() as cursor:
                cursor.execute(
                    "SELECT id, email, status, points FROM users WHERE id = %s",
                    (user_id,),  # parameterized — no SQL injection
                )
                row = cursor.fetchone()
                if not row:
                    return None
                return {"id": row[0], "email": row[1], "status": row[2], "points": row[3]}
        except Exception as e:
            logger.error("get_user_by_id failed for user_id=%s: %s", user_id, e, exc_info=True)
            raise

    def save_transaction(self, user_id: str, amount: float, transaction_id: str) -> bool:
        """Persist a completed transaction record."""
        try:
            with self._db.cursor() as cursor:
                cursor.execute(
                    "INSERT INTO transactions (user_id, amount, transaction_id, created_at) "
                    "VALUES (%s, %s, %s, NOW())",
                    (user_id, amount, transaction_id),
                )
            self._db.commit()
            logger.info("Transaction saved: user=%s txn=%s amount=%.2f", user_id, transaction_id, amount)
            return True
        except Exception as e:
            self._db.rollback()
            logger.error("save_transaction failed: user=%s txn=%s: %s", user_id, transaction_id, e, exc_info=True)
            raise

    def update_loyalty_points(self, user_id: str, points_to_add: int) -> bool:
        """Increment loyalty points for a user."""
        try:
            with self._db.cursor() as cursor:
                cursor.execute(
                    "UPDATE users SET points = points + %s WHERE id = %s",
                    (points_to_add, user_id),
                )
            self._db.commit()
            return True
        except Exception as e:
            self._db.rollback()
            logger.error("update_loyalty_points failed: user=%s: %s", user_id, e, exc_info=True)
            raise

    def get_transaction_by_id(self, transaction_id: str) -> Optional[Dict]:
        """Fetch a transaction record by ID."""
        try:
            with self._db.cursor() as cursor:
                cursor.execute(
                    "SELECT id, user_id, amount, status, created_at FROM transactions WHERE id = %s",
                    (transaction_id,),
                )
                row = cursor.fetchone()
                if not row:
                    return None
                return {
                    "id": row[0], "user_id": row[1], "amount": row[2],
                    "status": row[3], "created_at": str(row[4]),
                }
        except Exception as e:
            logger.error("get_transaction_by_id failed: txn=%s: %s", transaction_id, e, exc_info=True)
            raise

    def mark_transaction_refunded(self, transaction_id: str, reason: str) -> bool:
        """Update transaction status to refunded."""
        try:
            with self._db.cursor() as cursor:
                cursor.execute(
                    "UPDATE transactions SET status = 'refunded', reason = %s WHERE id = %s",
                    (reason, transaction_id),
                )
            self._db.commit()
            return True
        except Exception as e:
            self._db.rollback()
            logger.error("mark_transaction_refunded failed: txn=%s: %s", transaction_id, e, exc_info=True)
            raise

    def list_transactions_for_user(
        self, user_id: str, page: int = 1, limit: int = 20
    ) -> List[Dict]:
        """Paginated transaction history for a user."""
        offset = (page - 1) * limit
        try:
            with self._db.cursor() as cursor:
                cursor.execute(
                    "SELECT id, amount, status, created_at FROM transactions "
                    "WHERE user_id = %s ORDER BY created_at DESC LIMIT %s OFFSET %s",
                    (user_id, limit, offset),
                )
                rows = cursor.fetchall()
                return [
                    {"id": r[0], "amount": r[1], "status": r[2], "created": str(r[3])}
                    for r in rows
                ]
        except Exception as e:
            logger.error("list_transactions_for_user failed: user=%s: %s", user_id, e, exc_info=True)
            raise
