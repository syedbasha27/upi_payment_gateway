import re
from dataclasses import dataclass
from typing import Optional

from .upi import rupees_to_paise

_DEBIT = re.compile(r"\bdebit(?:ed)?\b", re.IGNORECASE)
_CREDIT = re.compile(r"\b(?:credit(?:ed)?|received|deposited)\b", re.IGNORECASE)
_AMOUNT = re.compile(r"(?:Rs\.?|INR|\u20b9)\s*([0-9][0-9,]*(?:\.[0-9]{1,2})?)", re.IGNORECASE)
_UTR = re.compile(
    r"(?:UTR|UPI\s*Ref(?:\s*No)?|Ref(?:erence)?\s*No)\.?\s*[:\-]?\s*(\d{9,18})",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class ParsedCredit:
    amount_paise: int
    utr: Optional[str]


def parse_credit_sms(body: str) -> Optional[ParsedCredit]:
    """Return the credited amount and UTR, or None if this is not a credit alert.

    Any message that mentions a debit is rejected: a debit must never confirm an order.
    """
    if not body or _DEBIT.search(body):
        return None
    if not _CREDIT.search(body):
        return None
    amount_match = _AMOUNT.search(body)
    if not amount_match:
        return None
    amount_paise = rupees_to_paise(amount_match.group(1).replace(",", ""))
    utr_match = _UTR.search(body)
    return ParsedCredit(amount_paise=amount_paise, utr=utr_match.group(1) if utr_match else None)
