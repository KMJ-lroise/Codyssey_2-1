"""용돈 기록 한 건에 들어갈 항목을 정합니다."""

from dataclasses import dataclass
from datetime import date
from typing import Literal


@dataclass(frozen=True)
class Transaction:
    """받은 돈(income) 또는 쓴 돈(expense) 한 건의 기록입니다."""

    id: str
    type: Literal["income", "expense"]
    date: date
    amount: int
    category: str
    memo: str = ""
    tags: tuple[str, ...] = ()
