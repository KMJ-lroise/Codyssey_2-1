"""python -m tests.benchmark 로 가상 거래 10만 건의 처리 비용을 확인합니다."""

import gc
import json
import platform
import tracemalloc
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from typing import Callable

from budget_app.ordering import newest_first
from budget_app.repository import LedgerStore
from budget_app.services import change_record, latest, select, summary

COUNT = 100_000


def prepare(store: LedgerStore) -> None:
    store.initialize()
    with store.transactions.open("w", encoding="utf-8") as file:
        for i in range(COUNT):
            row = dict(id=f"TX-{i:06d}", date=f"2024-01-{i % 31 + 1:02d}", type="expense",
                       amount=1000, category="food", memo="점심", tags=["식사"])
            file.write(json.dumps(row, ensure_ascii=False) + "\n")


def measure(label: str, operation: Callable[[], object]) -> None:
    gc.collect()
    start = perf_counter()
    operation()
    print(f"{label}  {perf_counter() - start:.2f}초", flush=True)


def peak(label: str, operation: Callable[[], object]) -> None:
    gc.collect()
    tracemalloc.start()
    try:
        operation()
        _, maximum = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    print(f"{label}  {maximum / 1024**2:.2f} MiB", flush=True)


def main() -> None:
    print(platform.system(), platform.python_version(), f"{COUNT:,}건")
    with TemporaryDirectory() as folder:
        store = LedgerStore(Path(folder))
        prepare(store)

        def search_all() -> None:
            results = newest_first(select(store.iter_transactions(), query="점심"))
            count = sum(1 for _ in results)
            assert count == COUNT

        def search_ten() -> None:
            results = latest(select(store.iter_transactions(), query="점심"), 10)
            count = len(list(results))
            assert count == 10

        measure("전체 검색 및 정렬", search_all)
        measure("최신 10건 검색", search_ten)
        measure("월별 요약", lambda: summary(store, "2024-01", 3))
        measure("1건 수정", lambda: change_record(store, "TX-000001", {"amount": 2000}))
        peak("모든 거래를 리스트에 보관", lambda: list(store.iter_transactions()))
        peak("최신 10건만 보관", lambda: list(latest(store.iter_transactions(), 10)))


if __name__ == "__main__":
    main()
