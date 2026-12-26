"""용돈 기록을 화면에 표시합니다."""

from collections.abc import Iterable

from .models import Transaction


def print_records(records: Iterable[Transaction]) -> None:
    found = False
    for item in records:
        found = True
        kind = "수입" if item.type == "income" else "지출"
        print(f"{item.id} | {item.date} | {kind} | {item.category} | "
              f"{item.amount:,}원 | {item.memo} | {', '.join(item.tags)}")
    if not found:
        print("해당하는 기록이 없어요.")
