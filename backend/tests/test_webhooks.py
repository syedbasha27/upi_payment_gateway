from app.models import DeliveryStatus
from app.security import verify_webhook
from app.webhooks import backoff_seconds, process_due_deliveries


def paid_order(service, merchant):
    order = service.create_order(merchant, 499, "pdf_1", None, None)
    service.approve_order(merchant, order.id)
    return order


def test_backoff_doubles_and_caps():
    assert [backoff_seconds(n) for n in (1, 2, 3)] == [5, 10, 20]
    assert backoff_seconds(30) == 600


def test_delivery_is_signed_and_marked_delivered(service, merchant_creds, repo, sender, clock):
    merchant, creds = merchant_creds
    paid_order(service, merchant)
    assert process_due_deliveries(repo, clock(), sender=sender, max_attempts=3) == 1
    call = sender.calls[0]
    assert call["url"] == "https://shop.example/webhook"
    assert verify_webhook(
        creds["webhook_secret"],
        call["body"],
        call["headers"]["X-EasyPay-Signature"],
        now=int(clock().timestamp()),
    )
    assert repo.list_deliveries(merchant.id)[0].status == DeliveryStatus.DELIVERED


def test_failures_retry_with_backoff_then_go_dead(service, merchant_creds, repo, sender, clock):
    merchant, _ = merchant_creds
    paid_order(service, merchant)
    sender.status = 500

    process_due_deliveries(repo, clock(), sender=sender, max_attempts=3)
    delivery = repo.list_deliveries(merchant.id)[0]
    assert delivery.status == DeliveryStatus.PENDING and delivery.attempts == 1

    assert process_due_deliveries(repo, clock(), sender=sender, max_attempts=3) == 0

    clock.advance(5)
    process_due_deliveries(repo, clock(), sender=sender, max_attempts=3)
    assert repo.list_deliveries(merchant.id)[0].attempts == 2

    clock.advance(10)
    process_due_deliveries(repo, clock(), sender=sender, max_attempts=3)
    delivery = repo.list_deliveries(merchant.id)[0]
    assert delivery.status == DeliveryStatus.DEAD
    assert delivery.last_error == "HTTP 500"


def test_network_errors_are_treated_as_failures(service, merchant_creds, repo, clock):
    merchant, _ = merchant_creds
    paid_order(service, merchant)

    def broken_sender(url, body, headers):
        raise ConnectionError("connection refused")

    process_due_deliveries(repo, clock(), sender=broken_sender, max_attempts=3)
    delivery = repo.list_deliveries(merchant.id)[0]
    assert delivery.status == DeliveryStatus.PENDING
    assert "connection refused" in delivery.last_error


def test_no_webhook_url_means_no_delivery(service, repo):
    merchant, _ = service.register_merchant("No Hook Store", "nohook@okbank", None)
    paid_order(service, merchant)
    assert repo.list_deliveries(merchant.id) == []
