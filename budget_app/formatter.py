"""한글은 두 칸, 영문과 숫자는 한 칸으로 계산해서 열을 맞춥니다."""

from collections.abc import Iterable
from itertools import islice
from unicodedata import combining, east_asian_width

from .models import RecurringRule, Transaction


def width(text: str) -> int:
    return sum(2 if east_asian_width(c) in ("W", "F") else 1
               for c in text if not combining(c))


def _cell(text: str, size: int, right: bool) -> str:
    spaces = " " * (size - width(text))
    return spaces + text if right else text + spaces


def _row(item: Transaction | RecurringRule) -> tuple[str, ...]:
    when = str(item.date) if isinstance(item, Transaction) else f"매달 {item.day}일"
    kind = "수입" if item.type == "income" else "지출"
    values = (item.id, when, kind, item.category, f"{item.amount:,}원", item.memo,
              ", ".join(item.tags))
    return tuple("".join(c if c.isprintable() else " " for c in value) for value in values)


def print_records(records: Iterable[Transaction | RecurringRule]) -> None:
    header = ("번호", "날짜", "종류", "분류", "금액", "메모", "태그")
    rows = map(_row, records)
    printed = False
    # 검색 결과가 길어도 화면 한 묶음만 기억합니다.
    while batch := list(islice(rows, 100)):
        printed = True
        sizes = [max(map(width, column)) for column in zip(header, *batch)]
        for index, row in enumerate([header, *batch]):
            cells = [_cell(value, size, col == 4)
                     for col, (value, size) in enumerate(zip(row, sizes))]
            print(" | ".join(cells).rstrip())
            if index == 0:
                print("-+-".join("-" * size for size in sizes))
    if not printed:
        print("해당하는 기록이 없어요.")
