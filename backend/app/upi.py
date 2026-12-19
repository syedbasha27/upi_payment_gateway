from decimal import ROUND_HALF_UP, Decimal
from typing import Dict, Optional
from urllib.parse import quote


def rupees_to_paise(amount) -> int:
    value = Decimal(str(amount)) * 100
    return int(value.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def paise_to_rupees_str(paise: int) -> str:
    return f"{paise // 100}.{paise % 100:02d}"


def build_upi_query(
    upi_id: str,
    payee_name: str,
    amount_paise: int,
    order_id: str,
    note: Optional[str] = None,
) -> str:
    params = [
        ("pa", upi_id),
        ("pn", payee_name),
        ("am", paise_to_rupees_str(amount_paise)),
        ("cu", "INR"),
        ("tr", order_id),
        ("tn", note or f"Order {order_id[:8]}"),
    ]
    return "&".join(f"{key}={quote(str(value), safe='@')}" for key, value in params)


def build_app_links(query: str) -> Dict[str, str]:
    return {
        "any": f"upi://pay?{query}",
        "gpay": f"tez://upi/pay?{query}",
        "phonepe": f"phonepe://pay?{query}",
        "paytm": f"paytmmp://pay?{query}",
    }
