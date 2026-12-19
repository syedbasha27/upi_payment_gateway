from datetime import timedelta

import pytest

from app.errors import Conflict, NotFound
from app.models import OrderStatus
from app.upi import paise_to_rupees_str


def new_order(service, merchant, amount=499, reference="pdf_1", key=None):
    return service.create_order(merchant, amount, reference, None, key)


def credit_sms(order, utr="412345678901"):
    amount = paise_to_rupees_str(order.pay_amount_paise)
    return f"Rs {amount} credited to a/c XX1234 by UPI Ref No {utr}. -HDFC Bank"


def test_pay_amounts_are_unique_per_merchant(service, merchant_creds):
    merchant, _ = merchant_creds
    amounts = {new_order(service, merchant, 100, f"r{i}").pay_amount_paise for i in range(100)}
    assert len(amounts) == 100
    assert all(10000 <= amount <= 10099 for amount in amounts)


def test_101st_open_order_for_same_amount_conflicts(service, merchant_creds):
    merchant, _ = merchant_creds
    for i in range(100):
        new_order(service, merchant, 100, f"r{i}")
    with pytest.raises(Conflict):
        new_order(service, merchant, 100, "overflow")


def test_expired_orders_free_their_amounts(service, merchant_creds, clock):
    merchant, _ = merchant_creds
    for i in range(100):
        new_order(service, merchant, 100, f"r{i}")
    clock.advance(601)
    assert new_order(service, merchant, 100, "fresh").status == OrderStatus.PENDING


def test_idempotency_key_returns_the_same_order(service, merchant_creds):
    merchant, _ = merchant_creds
    first = new_order(service, merchant, key="purchase-1")
    second = new_order(service, merchant, key="purchase-1")
    assert first.id == second.id


def test_approve_marks_paid_and_queues_exactly_one_webhook(service, merchant_creds, repo):
    merchant, _ = merchant_creds
    order = new_order(service, merchant)
    paid = service.approve_order(merchant, order.id)
    assert paid.status == OrderStatus.PAID and paid.confirmed_by == "merchant"
    deliveries = repo.list_deliveries(merchant.id)
    assert len(deliveries) == 1 and deliveries[0].order_id == order.id


def test_sms_credit_confirms_the_matching_order(service, merchant_creds, repo):
    merchant, _ = merchant_creds
    order = new_order(service, merchant)
    result = service.ingest_sms(merchant, "VM-HDFCBK", credit_sms(order))
    assert result == {"result": "matched", "order_id": order.id}
    stored = repo.get_order(order.id)
    assert stored.status == OrderStatus.PAID and stored.confirmed_by == "sms"


def test_second_confirmation_loses_the_race(service, merchant_creds, repo):
    merchant, _ = merchant_creds
    order = new_order(service, merchant)
    service.approve_order(merchant, order.id)
    result = service.ingest_sms(merchant, "VM-HDFCBK", credit_sms(order))
    assert result["result"] == "unmatched"
    assert len(repo.list_deliveries(merchant.id)) == 1


def test_duplicate_sms_is_ignored(service, merchant_creds):
    merchant, _ = merchant_creds
    order = new_order(service, merchant)
    sms = credit_sms(order)
    assert service.ingest_sms(merchant, "VM-HDFCBK", sms)["result"] == "matched"
    assert service.ingest_sms(merchant, "VM-HDFCBK", sms)["result"] == "duplicate"


def test_unknown_sender_is_ignored(service, merchant_creds, repo):
    merchant, _ = merchant_creds
    order = new_order(service, merchant)
    result = service.ingest_sms(merchant, "AX-RANDOM", credit_sms(order))
    assert result["result"] == "ignored"
    assert repo.get_order(order.id).status == OrderStatus.PENDING


def test_debit_sms_never_confirms(service, merchant_creds, repo):
    merchant, _ = merchant_creds
    order = new_order(service, merchant)
    amount = paise_to_rupees_str(order.pay_amount_paise)
    result = service.ingest_sms(merchant, "VM-HDFCBK", f"Rs {amount} debited from a/c XX1234")
    assert result["result"] == "ignored"
    assert repo.get_order(order.id).status == OrderStatus.PENDING


def test_late_sms_marks_paid_late_without_a_webhook(service, merchant_creds, repo, clock):
    merchant, _ = merchant_creds
    order = new_order(service, merchant)
    clock.advance(601)
    result = service.ingest_sms(merchant, "VM-HDFCBK", credit_sms(order))
    assert result == {"result": "matched_late", "order_id": order.id}
    assert repo.get_order(order.id).status == OrderStatus.PAID_LATE
    assert repo.list_deliveries(merchant.id) == []


def test_sms_after_the_late_window_is_unmatched(service, merchant_creds, clock):
    merchant, _ = merchant_creds
    order = new_order(service, merchant)
    clock.advance(600 + 24 * 3600 + 1)
    assert service.ingest_sms(merchant, "VM-HDFCBK", credit_sms(order))["result"] == "unmatched"


def test_approving_an_expired_order_conflicts(service, merchant_creds, clock):
    merchant, _ = merchant_creds
    order = new_order(service, merchant)
    clock.advance(601)
    with pytest.raises(Conflict):
        service.approve_order(merchant, order.id)


def test_merchants_cannot_touch_each_others_orders(service, merchant_creds):
    merchant, _ = merchant_creds
    other, _ = service.register_merchant("Other Store", "other@okbank", None)
    order = new_order(service, merchant)
    with pytest.raises(NotFound):
        service.approve_order(other, order.id)


def test_checkout_view_reports_expiry_without_writes(service, merchant_creds, clock):
    merchant, _ = merchant_creds
    order = new_order(service, merchant)
    assert service.checkout_view(order.id)["status"] == "pending"
    clock.advance(601)
    assert service.checkout_view(order.id)["status"] == "expired"
