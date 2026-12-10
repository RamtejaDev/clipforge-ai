"""Razorpay order, checkout verification, and webhook helpers."""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import time
from typing import Any

import requests

from .config import Settings

logger = logging.getLogger("clipforge.payments")


class PaymentError(RuntimeError):
    def __init__(self, message: str, status_code: int = 502) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class RazorpayService:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    @property
    def configured(self) -> bool:
        return self.settings.razorpay_configured

    def _require_config(self) -> tuple[str, str]:
        key_id = self.settings.razorpay_key_id
        key_secret = self.settings.razorpay_key_secret
        if not key_id or not key_secret:
            raise PaymentError(
                "Razorpay is not configured on this server.",
                status_code=503,
            )
        return key_id, key_secret

    def _request(
        self,
        method: str,
        path: str,
        *,
        payload: dict[str, Any] | None = None,
        retries: int = 1,
    ) -> dict[str, Any]:
        key_id, key_secret = self._require_config()
        url = f"{self.settings.razorpay_base_url}{path}"
        last_error = "Razorpay request failed."

        for attempt in range(retries + 1):
            try:
                response = requests.request(
                    method,
                    url,
                    auth=(key_id, key_secret),
                    json=payload,
                    headers={"Accept": "application/json"},
                    timeout=(10, 30),
                )
            except requests.RequestException as exc:
                last_error = f"Could not reach Razorpay: {exc}"
                if attempt < retries:
                    time.sleep(1.5 * (attempt + 1))
                    continue
                raise PaymentError(
                    "Could not reach Razorpay. Please try again.",
                    502,
                ) from exc

            if 200 <= response.status_code < 300:
                try:
                    body = response.json()
                except ValueError as exc:
                    raise PaymentError(
                        "Razorpay returned an invalid response.",
                        502,
                    ) from exc
                if not isinstance(body, dict):
                    raise PaymentError("Razorpay returned an invalid response.", 502)
                return body

            try:
                error_body = response.json()
                error = error_body.get("error", error_body)
                if isinstance(error, dict):
                    last_error = str(
                        error.get("description")
                        or error.get("message")
                        or error.get("reason")
                        or f"HTTP {response.status_code}"
                    )
                else:
                    last_error = str(error)
            except ValueError:
                last_error = (response.text or f"HTTP {response.status_code}")[:500]

            logger.warning(
                "Razorpay %s %s failed with %s: %s",
                method,
                path,
                response.status_code,
                last_error,
            )

            if response.status_code >= 500 and attempt < retries:
                time.sleep(1.5 * (attempt + 1))
                continue

            if response.status_code in {401, 403}:
                raise PaymentError(
                    "Razorpay credentials were rejected. Check the server keys.",
                    503,
                )
            raise PaymentError(
                f"Razorpay rejected the request: {last_error}",
                502 if response.status_code >= 500 else 400,
            )

        raise PaymentError(last_error, 502)

    def create_order(
        self,
        *,
        job_id: str,
        amount_paise: int,
        currency: str,
    ) -> dict[str, Any]:
        order = self._request(
            "POST",
            "/orders",
            payload={
                "amount": amount_paise,
                "currency": currency,
                "receipt": job_id,
                "notes": {
                    "job_id": job_id,
                    "product": "ClipForge AI 3-Reel pack",
                },
            },
            retries=0,
        )
        order_id = order.get("id")
        if not order_id:
            raise PaymentError("Razorpay did not return an order id.", 502)
        return order

    def fetch_payment(self, payment_id: str) -> dict[str, Any]:
        return self._request("GET", f"/payments/{payment_id}", retries=2)

    def capture_payment(
        self,
        *,
        payment_id: str,
        amount_paise: int,
        currency: str,
    ) -> dict[str, Any]:
        return self._request(
            "POST",
            f"/payments/{payment_id}/capture",
            payload={"amount": amount_paise, "currency": currency},
            retries=0,
        )

    def verify_checkout_signature(
        self,
        *,
        order_id: str,
        payment_id: str,
        signature: str,
    ) -> bool:
        _, key_secret = self._require_config()
        message = f"{order_id}|{payment_id}".encode()
        expected = hmac.new(
            key_secret.encode("utf-8"),
            message,
            hashlib.sha256,
        ).hexdigest()
        return hmac.compare_digest(expected, signature)

    def verify_webhook_signature(self, *, raw_body: bytes, signature: str) -> bool:
        secret = self.settings.razorpay_webhook_secret
        if not secret:
            raise PaymentError(
                "Razorpay webhooks are not configured on this server.",
                503,
            )
        expected = hmac.new(
            secret.encode("utf-8"),
            raw_body,
            hashlib.sha256,
        ).hexdigest()
        return hmac.compare_digest(expected, signature)

    @staticmethod
    def parse_webhook_payment(body: dict[str, Any]) -> dict[str, Any] | None:
        """Extract order/payment data from a payment or order webhook."""
        event = str(body.get("event") or "")
        payload = body.get("payload") or {}
        payment_entity = (payload.get("payment") or {}).get("entity") or {}
        order_entity = (payload.get("order") or {}).get("entity") or {}

        if event.startswith("payment.") and payment_entity:
            return {
                "order_id": payment_entity.get("order_id"),
                "payment_id": payment_entity.get("id"),
                "amount_paise": payment_entity.get("amount"),
                "currency": payment_entity.get("currency"),
                "status": payment_entity.get("status"),
            }

        if event.startswith("order.") and order_entity:
            payment_id = order_entity.get("payment_id") or (
                payment_entity.get("id") if payment_entity else None
            )
            return {
                "order_id": order_entity.get("id"),
                "payment_id": payment_id,
                "amount_paise": order_entity.get("amount_paid")
                or order_entity.get("amount"),
                "currency": order_entity.get("currency"),
                "status": "captured" if order_entity.get("status") == "paid" else None,
            }
        return None

    @staticmethod
    def public_key_id(settings: Settings) -> str | None:
        if not settings.razorpay_configured:
            return None
        return settings.razorpay_key_id

    @staticmethod
    def describe_runtime(settings: Settings) -> str:
        if settings.razorpay_configured:
            return "Razorpay checkout configured."
        return "Razorpay keys are missing; paid unlock is disabled."


def webhook_json(raw_body: bytes) -> dict[str, Any]:
    try:
        body = json.loads(raw_body)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise PaymentError("Invalid webhook payload.", 400) from exc
    if not isinstance(body, dict):
        raise PaymentError("Invalid webhook payload.", 400)
    return body
