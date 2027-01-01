"""용돈 기록 한 건에 들어갈 항목을 정합니다."""

from dataclasses import dataclass
from datetime import date
from typing import Literal


@dataclass(frozen=True)
class Transaction:
    """실제 거래 한 건입니다. 날짜(date)가 있고 이 금액만 월별 합계에 들어갑니다."""

    id: str
    type: Literal["income", "expense"]
    date: date
    amount: int
    category: str
    memo: str = ""
    tags: tuple[str, ...] = ()


@dataclass(frozen=True)
class RecurringRule:
    """매달 며칠(day)에 거래를 만들지 정합니다. 규칙 자체는 잔액에 더하지 않습니다."""

    id: str
    day: int
    type: Literal["income", "expense"]
    amount: int
    category: str
    memo: str = ""
    tags: tuple[str, ...] = ()
