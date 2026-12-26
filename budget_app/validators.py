"""키보드나 파일에서 받은 값을 검사하고 계산에 쓸 형태로 바꿉니다."""

import re
from collections.abc import Collection
from datetime import date
from typing import Literal

from .errors import BudgetError


def parse_date(value: str) -> date:
    text = value.strip()
    if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", text):
        try:
            return date.fromisoformat(text)
        except ValueError:
            pass
    raise BudgetError("날짜의 모양이 틀렸거나 달력에 없는 날이에요.",
                      "2024-02-29처럼 연도, 월, 일을 적어 주세요.")


def parse_amount(value: str) -> int:
    text = value.strip()
    if re.fullmatch(r"[0-9]+", text):
        try:
            amount = int(text)
        except ValueError:
            raise BudgetError("금액이 너무 길어요.", "숫자의 개수를 확인해 주세요.") from None
        if amount > 0:
            return amount
    raise BudgetError("금액은 1원 이상의 정수여야 해요.",
                      "3000처럼 쉼표나 원 표시 없이 숫자만 적어 주세요.")


def parse_type(value: str) -> Literal["income", "expense"]:
    text = value.strip()
    if text == "income":
        return "income"
    if text == "expense":
        return "expense"
    raise BudgetError("돈을 받았는지 썼는지 알 수 없어요.",
                      "받은 돈은 income, 쓴 돈은 expense를 입력해 주세요.")


def parse_category(value: str, categories: Collection[str]) -> str:
    name = value.strip()
    if not name or name not in categories:
        raise BudgetError("등록되지 않은 분류예요.",
                          "category add로 등록하거나 다음 중 하나를 입력해 주세요. " + ", ".join(categories))
    return name


def parse_tags(value: str) -> tuple[str, ...]:
    return tuple(tag.strip() for tag in value.split(",") if tag.strip())


def parse_count(value: str) -> int:
    try:
        return parse_amount(value)
    except BudgetError:
        raise BudgetError("개수가 올바르지 않아요.", "1 이상의 정수를 적어 주세요.") from None


def parse_month(value: str) -> str:
    text = value.strip()
    try:
        parse_date(text + "-01")
    except BudgetError:
        raise BudgetError("해당 월을 찾을 수 없어요.", "2024-01처럼 연도와 월을 적어 주세요.") from None
    return text


def period(start: str | None, end: str | None) -> tuple[date | None, date | None]:
    first = parse_date(start) if start is not None else None
    last = parse_date(end) if end is not None else None
    if first and last and first > last:
        raise BudgetError("시작일이 종료일보다 늦어요.", "시작일과 종료일을 확인해 주세요.")
    return first, last


def parse_day(value: str) -> int:
    if re.fullmatch(r"[0-9]{1,2}", value.strip()) and 1 <= int(value) <= 31:
        return int(value)
    raise BudgetError("매달 반복할 날짜가 올바르지 않아요.", "1부터 31 사이의 숫자를 입력해 주세요.")
