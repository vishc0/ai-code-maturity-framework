"""
payment_service.py — Business logic for payment operations.

No database calls. No HTTP calls. Pure business logic only.
All I/O is injected via the repository and gateway interfaces.
This makes every function unit-testable without a live database or Stripe account.
"""
import logging
from dataclasses import dataclass
from typing import Dict, Optional

logger = logging.getLogger(__name__)

# ── Domain types ──────────────────────────────────────────────────────────────

@dataclass
class CardDetails:
    """Value object for card data. Validated before construction."""
    number: str
    expiry_month: int
    expiry_year: int
    cvv: str

    @classmethod
    def from_raw(cls, number: str, expiry: str, cvv: str) -> "CardDetails":
        """
        Parse and validate raw card input.
        Raises ValueError with a human-readable message on invalid input.
        """
        if len(number.replace(" ", "")) != 16 or not number.replace(" ", "").isdigit():
            raise ValueError("Card number must be 16 digits.")
        parts = expiry.split("/")
        if len(parts) != 2:
            raise ValueError("Expiry must be in MM/YY format.")
        month, year = int(parts[0]), int(parts[1])
        if not 1 <= month <= 12:
            raise ValueError("Expiry month must be between 01 and 12.")
        if len(cvv) < 3:
            raise ValueError("CVV must be at least 3 digits.")
        return cls(number=number, expiry_month=month, expiry_year=year, cvv=cvv)


@dataclass
class PaymentResult:
    success: bool
    transaction_id: Optional[str] = None
    error: Optional[str] = None


# ── Service ───────────────────────────────────────────────────────────────────

class PaymentService:
    """
    Orchestrates payment operations. Depends on injected repository and gateways.
    Contains zero I/O — all network/DB calls go through injected dependencies.
    """

    def __init__(self, repository, stripe_gateway, notification_gateway) -> None:
        """
        Args:
            repository: PaymentRepository instance for DB operations.
            stripe_gateway: StripeGateway instance for payment processing.
            notification_gateway: NotificationGateway for emails/events.
        """
        self._repo = repository
        self._stripe = stripe_gateway
        self._notify = notification_gateway

    def process_payment(
        self,
        user_id: str,
        amount: float,
        card_number: str,
        expiry: str,
        cvv: str,
        currency: str = "USD",
    ) -> PaymentResult:
        """
        Process a payment for a user.

        Args:
            user_id: Authenticated user identifier.
            amount: Payment amount in dollars (positive float).
            card_number: 16-digit card number.
            expiry: Card expiry in MM/YY format.
            cvv: Card security code (3-4 digits).
            currency: ISO 4217 currency code (default USD).

        Returns:
            PaymentResult with success status and transaction ID on success.

        Raises:
            ValueError: If card details or amount are invalid.
            RuntimeError: If the payment gateway fails.
        """
        logger.info("process_payment started: user=%s amount=%.2f currency=%s", user_id, amount, currency)

        # Validate input
        if amount <= 0:
            raise ValueError("Payment amount must be positive.")
        card = CardDetails.from_raw(card_number, expiry, cvv)

        # Fetch user (raises if not found)
        user = self._repo.get_user_by_id(user_id)
        if user is None:
            raise ValueError(f"User {user_id} not found.")
        if user["status"] == "blocked":
            logger.warning("Payment blocked: user=%s status=blocked", user_id)
            return PaymentResult(success=False, error="Account is blocked.")

        # Charge via gateway
        try:
            charge_result = self._stripe.charge(
                amount_cents=int(amount * 100),
                currency=currency,
                card=card,
                customer_id=user_id,
            )
        except Exception as e:
            logger.error("Stripe charge failed: user=%s: %s", user_id, e, exc_info=True)
            raise RuntimeError("Payment gateway error. Please try again.") from e

        # Persist transaction
        self._repo.save_transaction(user_id, amount, charge_result["id"])
        self._repo.update_loyalty_points(user_id, int(amount))

        # Notify (fire and forget — failure here should not fail the payment)
        try:
            self._notify.send_payment_confirmation(
                email=user["email"],
                amount=amount,
                transaction_id=charge_result["id"],
            )
        except Exception as e:
            logger.warning("Payment confirmation email failed (non-blocking): %s", e)

        logger.info("process_payment complete: user=%s txn=%s", user_id, charge_result["id"])
        return PaymentResult(success=True, transaction_id=charge_result["id"])

    def process_refund(
        self, transaction_id: str, user_id: str, reason: str
    ) -> PaymentResult:
        """
        Process a refund for a completed transaction.

        Args:
            transaction_id: ID of the transaction to refund.
            user_id: Must match the transaction's owner (authorization check).
            reason: Human-readable refund reason for audit trail.

        Returns:
            PaymentResult with refund ID on success.
        """
        logger.info("process_refund started: txn=%s user=%s", transaction_id, user_id)

        txn = self._repo.get_transaction_by_id(transaction_id)
        if txn is None:
            raise ValueError(f"Transaction {transaction_id} not found.")
        if txn["user_id"] != user_id:
            logger.warning(
                "Unauthorized refund attempt: txn=%s claimed_user=%s actual_user=%s",
                transaction_id, user_id, txn["user_id"]
            )
            raise PermissionError("Not authorized to refund this transaction.")

        try:
            refund = self._stripe.refund(charge_id=transaction_id)
        except Exception as e:
            logger.error("Stripe refund failed: txn=%s: %s", transaction_id, e, exc_info=True)
            raise RuntimeError("Refund gateway error.") from e

        self._repo.mark_transaction_refunded(transaction_id, reason)

        user = self._repo.get_user_by_id(user_id)
        if user:
            try:
                self._notify.send_refund_confirmation(
                    email=user["email"],
                    reason=reason,
                )
            except Exception as e:
                logger.warning("Refund confirmation email failed (non-blocking): %s", e)

        logger.info("process_refund complete: txn=%s refund=%s", transaction_id, refund["id"])
        return PaymentResult(success=True, transaction_id=refund["id"])

    def get_transaction_history(
        self, user_id: str, page: int = 1, limit: int = 20
    ) -> Dict:
        """
        Retrieve paginated transaction history for a user.

        Args:
            user_id: User identifier.
            page: 1-indexed page number.
            limit: Records per page (max 100).

        Returns:
            Dict with transactions list and pagination metadata.
        """
        limit = min(limit, 100)  # enforce upper bound
        transactions = self._repo.list_transactions_for_user(user_id, page=page, limit=limit)
        return {
            "transactions": transactions,
            "page": page,
            "limit": limit,
            "count": len(transactions),
        }
