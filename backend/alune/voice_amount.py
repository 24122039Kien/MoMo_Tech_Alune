"""
The amount of money in a spoken command, read strictly.

alune/domain/money.py reads written amounts and picks every mention it recognises. For a
transfer that is not safe: in "một triệu hai" it finds "một triệu" and drops the "hai".
Here a number must be understood to its last word; anything left over makes the amount
unclear, and the app asks again instead of sending part of it.
"""

import re

from alune.domain.money import _number

_DIGITS = {
    "một": 1,
    "mốt": 1,
    "hai": 2,
    "ba": 3,
    "bốn": 4,
    "tư": 4,
    "năm": 5,
    "lăm": 5,
    "sáu": 6,
    "bảy": 7,
    "bẩy": 7,
    "tám": 8,
    "chín": 9,
}
_MILLION = {"triệu", "trieu", "tr", "củ"}
_THOUSAND = {"nghìn", "ngàn", "nghin", "ngan", "k"}
_DONG = {"đồng", "đ", "₫", "vnđ", "vnd"}
_TENS = {"mươi", "chục"}
# A number word or unit that the reading did not use means the amount is not understood
_NUMBERISH = (
    set(_DIGITS)
    | _MILLION
    | _THOUSAND
    | _TENS
    | {"mười", "trăm", "linh", "lẻ", "rưỡi", "nửa", "tỷ", "tỉ"}
)
# "củ" is also a vegetable, and a name may be "Ba" or "Năm": these alone mean nothing
_UNREAD = (_MILLION | _THOUSAND | {"tỷ", "tỉ"}) - {"củ"}
# What may follow "một triệu hai" for the "hai" to mean 200.000
_AFTER_TAIL = {
    "nhé", "nha", "nhá", "ạ", "cho", "tới", "đến", "gửi", "tiền", "nội", "ghi", "vào",
    "giúp", "đi", "luôn", "số", "stk", "với", "lời", "lý",
}  # fmt: skip
_TOKEN_RE = re.compile(r"\d+(?:[.,]\d+)*|[^\W\d_]+|₫|[,.!?;]")
_PUNCTUATION = set(",.!?;")
_GROUPED_RE = re.compile(r"\d{1,3}(?:[.,]\d{3})+")


class _Reader:
    def __init__(self, text: str) -> None:
        matches = list(_TOKEN_RE.finditer(text))
        self.tokens: list[str] = [m.group() for m in matches]
        self.spans: list[tuple[int, int]] = [m.span() for m in matches]

    def at(self, i: int) -> str:
        return self.tokens[i] if 0 <= i < len(self.tokens) else ""

    def digit(self, i: int) -> int | None:
        token = self.at(i)
        if len(token) == 1 and token.isdigit():
            return int(token)
        return _DIGITS.get(token)

    def tens(self, i: int) -> tuple[int, int] | None:
        """ "mười lăm", "hai mươi mốt", "5 chục": (value, next position)."""
        if self.at(i) == "mười":
            value, j = 10, i + 1
        elif self.digit(i) and self.at(i + 1) in _TENS:
            value, j = self.digit(i) * 10, i + 2
        else:
            return None
        if self.at(j) in _DIGITS:
            value, j = value + _DIGITS[self.at(j)], j + 1
        return value, j

    def group(self, i: int) -> tuple[str, str, int] | None:
        """
        A number below the next unit, as (digits, shape, next position). Shapes: "single"
        (one digit), "hundreds", "tens", "literal" (written with digits).
        """
        hundred = self.digit(i)
        if hundred and self.at(i + 1) == "trăm":
            value, j = hundred * 100, i + 2
            if self.at(j) in ("linh", "lẻ") and self.digit(j + 1):
                value, j = value + self.digit(j + 1), j + 2
            elif tens := self.tens(j):
                value, j = value + tens[0], tens[1]
            elif self.at(j) == "rưỡi":
                value, j = value + 50, j + 1
            return str(value), "hundreds", j
        if tens := self.tens(i):
            return str(tens[0]), "tens", tens[1]
        token = self.at(i)
        if token[:1].isdigit():
            return token, "single" if len(token) == 1 else "literal", i + 1
        if token in _DIGITS:
            return str(_DIGITS[token]), "single", i + 1
        return None

    def amount(self, i: int) -> tuple[int | None, int] | None:
        """
        The amount that starts at `i` as (value, next position); value None when it starts
        like an amount but cannot be read in full. None when no amount starts here.
        """
        if self.at(i) == "nửa" and self.at(i + 1) in _MILLION:
            return self.finish(500_000, i + 2)
        group = self.group(i)
        if not group:
            return None
        raw, shape, j = group
        unit = self.at(j)
        if unit in _MILLION:
            return self.millions(raw, j + 1)
        if unit in _THOUSAND:
            value, j = _scaled(raw, 1_000), j + 1
            if self.at(j) == "rưỡi":
                value, j = value + 500, j + 1
            return self.finish(value, j)
        if unit in _DONG and shape != "single":
            return self.finish(_scaled(raw, 1), j)
        if _GROUPED_RE.fullmatch(raw):  # "150.000" needs no unit
            return self.finish(_scaled(raw, 1), j)
        return None

    def millions(self, raw: str, j: int) -> tuple[int | None, int]:
        value = _scaled(raw, 1_000_000)
        if self.at(j) == "rưỡi":
            return self.finish(value + 500_000, j + 1)
        tail = self.group(j)
        if not tail:
            return self.finish(value, j)
        small, shape, k = tail
        if not small.isdigit() or not raw.isdigit():
            return None, k  # "1,5 triệu 2" means nothing we can be sure of
        if self.at(k) in _THOUSAND:
            return self.finish(value + int(small) * 1_000, k + 1)
        after = self.at(k)
        ends = not after or after in _PUNCTUATION or after in _AFTER_TAIL
        if shape == "single" and ends:  # "một triệu hai" = 1.200.000
            return self.finish(value + int(small) * 100_000, k)
        if shape == "hundreds":  # "một triệu hai trăm" = 1.200.000
            return self.finish(value + int(small) * 1_000, k)
        if shape == "literal" and len(small) == 3:  # "2 triệu 500"
            return self.finish(value + int(small) * 1_000, k)
        # "1 triệu 25", "một triệu hai mươi": 1.025.000 or 1.250.000? Ask.
        return None, k

    def finish(self, value: int, j: int) -> tuple[int | None, int]:
        if self.at(j) in _DONG:
            j += 1
        following = self.at(j)
        if following in _NUMBERISH or following[:1].isdigit():
            while self.at(j) in _NUMBERISH | _DONG or self.at(j)[:1].isdigit():
                j += 1
            return None, j
        return value, j

    def cut_off(self, i: int) -> bool:
        """The amount at `i` is only the end of a longer number, e.g. after "tỷ"."""
        before = self.at(i - 1)
        if before in _NUMBERISH - set(_DIGITS):
            return True
        # "Ba 100 nghìn" is a name and an amount; "tám trăm" after "hai" is not
        return not self.at(i)[:1].isdigit() and (before in _DIGITS or before.isdigit())


def _scaled(raw: str, unit: int) -> int:
    return round(_number(raw, unit)[0] * unit)


def read_amounts(text: str) -> list[int | None]:
    """Every amount in a normalised sentence, in order; None for one we cannot be sure of."""
    return [value for value, _, _ in scan_amounts(text)]


def scan_amounts(text: str) -> list[tuple[int | None, int, int]]:
    """Like read_amounts, with the start and end of each amount in the sentence."""
    reader = _Reader(text)
    found: list[tuple[int | None, int, int]] = []
    i = 0
    while i < len(reader.tokens):
        read = reader.amount(i)
        if read:
            value, end = read
            if reader.cut_off(i) or (value is not None and value < 1_000):
                value = None
            found.append((value, reader.spans[i][0], reader.spans[end - 1][1]))
            i = end
            continue
        if reader.at(i) in _UNREAD:
            found.append((None, *reader.spans[i]))
        i += 1
    return found
