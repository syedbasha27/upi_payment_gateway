from app.upi import build_app_links, build_upi_query, paise_to_rupees_str, rupees_to_paise


def test_rupees_to_paise_handles_decimals_without_float_errors():
    assert rupees_to_paise(499) == 49900
    assert rupees_to_paise(499.37) == 49937
    assert rupees_to_paise(0.1) == 10
    assert rupees_to_paise("1250.50") == 125050


def test_paise_to_rupees_string_is_zero_padded():
    assert paise_to_rupees_str(5) == "0.05"
    assert paise_to_rupees_str(49937) == "499.37"
    assert paise_to_rupees_str(100000) == "1000.00"


def test_upi_query_contains_encoded_fields():
    query = build_upi_query("shop@okbank", "Demo Store", 49937, "abc123def456")
    assert "pa=shop@okbank" in query
    assert "pn=Demo%20Store" in query
    assert "am=499.37" in query
    assert "cu=INR" in query
    assert "tr=abc123def456" in query


def test_app_links_use_each_apps_scheme():
    links = build_app_links("pa=x@y&am=1.00")
    assert links["any"].startswith("upi://pay?")
    assert links["gpay"].startswith("tez://upi/pay?")
    assert links["phonepe"].startswith("phonepe://pay?")
    assert links["paytm"].startswith("paytmmp://pay?")
