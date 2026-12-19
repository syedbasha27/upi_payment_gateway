from app.sms_parser import parse_credit_sms


def test_parses_amount_and_utr():
    parsed = parse_credit_sms(
        "Rs 499.37 credited to a/c XX1234 on 06-12-26 by UPI Ref No 412345678901. -HDFC Bank"
    )
    assert parsed.amount_paise == 49937
    assert parsed.utr == "412345678901"


def test_parses_comma_amount_and_utr_label():
    parsed = parse_credit_sms("INR 1,250.00 received in your A/c XX1234 via UPI. UTR: 412345678902")
    assert parsed.amount_paise == 125000
    assert parsed.utr == "412345678902"


def test_credit_without_utr_still_parses():
    parsed = parse_credit_sms("Rs.75.05 credited to your account")
    assert parsed.amount_paise == 7505
    assert parsed.utr is None


def test_debit_messages_are_rejected():
    assert parse_credit_sms("Rs 499.37 debited from a/c XX1234 UPI Ref No 412345678903") is None


def test_messages_without_credit_or_amount_are_rejected():
    assert parse_credit_sms("Your OTP is 123456") is None
    assert parse_credit_sms("Amount credited to your account") is None
    assert parse_credit_sms("") is None
