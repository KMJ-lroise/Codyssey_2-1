"""기록을 추가하고, 원하는 건을 찾아 고치거나 지웁니다."""

from collections.abc import Iterable, Iterator
from dataclasses import replace
from heapq import nlargest
from itertools import chain
from uuid import uuid4

from .errors import BudgetError
from .models import Transaction
from .repository import LedgerStore


def new_id() -> str:
    return "TX-" + uuid4().hex[:12].upper()


def add_records(store: LedgerStore, records: Iterable[Transaction]) -> None:
    store.write_transactions(chain(store.iter_transactions(), records))


def change_record(store: LedgerStore, record_id: str, changes: dict | None) -> None:
    """changes가 None이면 삭제합니다. 번호가 없거나 겹치면 교체를 취소합니다."""
    def edited() -> Iterator[Transaction]:
        found = False
        for item in store.iter_transactions():
            if item.id != record_id:
                yield item
                continue
            if found:
                raise BudgetError("같은 번호의 기록이 여러 개예요.", "원본 파일을 확인해 주세요.")
            found = True
            if changes is not None:
                yield replace(item, **changes)
        if not found:
            raise BudgetError(f"없는 기록 번호예요. {record_id}", "list로 번호를 확인해 주세요.")

    store.write_transactions(edited())


def latest(records: Iterable[Transaction], limit: int) -> Iterator[Transaction]:
    # 파일 전체 대신 최신 N건만 기억합니다. 같은 날짜에는 나중에 적은 것이 먼저입니다.
    ranked = ((item.date, order, item) for order, item in enumerate(records))
    for _, _, item in nlargest(limit, ranked):
        yield item
