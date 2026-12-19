from app.security import generate_token, hash_token, sign_webhook, verify_webhook

SECRET = "whsec_test"
BODY = b'{"event_id":"abc"}'


def test_signature_round_trip():
    header = sign_webhook(SECRET, BODY, timestamp=1000)
    assert verify_webhook(SECRET, BODY, header, now=1000)


def test_tampered_body_is_rejected():
    header = sign_webhook(SECRET, BODY, timestamp=1000)
    assert not verify_webhook(SECRET, b'{"event_id":"xyz"}', header, now=1000)


def test_wrong_secret_is_rejected():
    header = sign_webhook(SECRET, BODY, timestamp=1000)
    assert not verify_webhook("other", BODY, header, now=1000)


def test_stale_timestamp_is_rejected():
    header = sign_webhook(SECRET, BODY, timestamp=1000)
    assert not verify_webhook(SECRET, BODY, header, tolerance_seconds=300, now=1400)
    assert verify_webhook(SECRET, BODY, header, tolerance_seconds=300, now=1299)


def test_malformed_headers_are_rejected():
    for header in ["", "garbage", "t=abc,v1=zz", "v1=only"]:
        assert not verify_webhook(SECRET, BODY, header, now=1000)


def test_tokens_are_prefixed_unique_and_hashed_deterministically():
    first, second = generate_token("epk"), generate_token("epk")
    assert first.startswith("epk_") and first != second
    assert hash_token(first) == hash_token(first)
    assert hash_token(first) != hash_token(second)
    assert first not in hash_token(first)
