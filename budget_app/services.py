"""기록을 추가하고, 원하는 건을 찾아 고치거나 지웁니다."""

from collections import Counter
from datetime import date
from decimal import Decimal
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


def change_category(store: LedgerStore, action: str, name: str) -> None:
    names = list(store.category_names())
    name = name.strip()
    if not name or not name.isprintable():
        raise BudgetError("분류 이름이 올바르지 않아요.", "간식처럼 알아보기 쉬운 이름을 적어 주세요.")
    if action == "add":
        if name in names:
            raise BudgetError("이미 있는 분류예요.", "다른 이름을 써 주세요.")
        names.append(name)
    elif action == "remove":
        if name not in names:
            raise BudgetError("없는 분류예요.", "category list로 이름을 확인해 주세요.")
        if len(names) == 1:
            raise BudgetError("마지막 분류는 지울 수 없어요.", "먼저 다른 분류를 추가해 주세요.")
        if any(item.category == name for item in store.iter_transactions()):
            raise BudgetError("기록에서 사용 중인 분류예요.", "사용 중인 기록의 분류를 먼저 바꿔 주세요.")
        if any(rule.category == name for rule in store.rules().values()):
            raise BudgetError("반복 규칙에서 사용 중인 분류예요.", "먼저 해당 반복 규칙을 지워 주세요.")
        names.remove(name)
    store.save_categories(names)


def select(records: Iterable[Transaction], *, start: date | None = None,
           end: date | None = None, month: str | None = None,
           category: str | None = None, kind: str | None = None,
           query: str | None = None, tag: str | None = None) -> Iterator[Transaction]:
    for item in records:
        if start and item.date < start or end and item.date > end:
            continue
        if month and item.date.isoformat()[:7] != month:
            continue
        if category and item.category != category or kind and item.type != kind:
            continue
        if query and query.casefold() not in item.memo.casefold():
            continue
        if tag and tag not in item.tags:
            continue
        yield item


def summary(store: LedgerStore, month: str, top: int) -> list[str]:
    income = expense = 0
    totals: Counter[str] = Counter()
    for item in select(store.iter_transactions(), month=month):
        if item.type == "income":
            income += item.amount
        else:
            expense += item.amount
            totals[item.category] += item.amount
    lines = [f"{month} 한 달 요약"]
    if not income and not expense:
        lines.append("데이터 없음")
    lines.extend([f"총 수입 {income:,}원", f"총 지출 {expense:,}원", f"잔액 {income-expense:,}원"])
    budget = store.read_budgets().get(month)
    if budget:
        rate = Decimal(expense) * 100 / budget
        lines.append(f"예산 {budget:,}원 (사용률 {rate:.1f}%)")
        if expense > budget:
            lines.append(f"[경고] 예산을 {expense-budget:,}원 초과했어요.")
    if totals:
        lines.append(f"지출 TOP {top}")
        for rank, (name, amount) in enumerate(totals.most_common(top), 1):
            lines.append(f"{rank}) {name} {amount:,}원")
    return lines
