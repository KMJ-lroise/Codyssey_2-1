"""매달 반복하는 규칙과 실제 거래를 구분해서 관리합니다."""

from calendar import monthrange
from datetime import date

from .errors import BudgetError
from .models import RecurringRule, Transaction
from .repository import LedgerStore
from .services import add_records
from .validators import parse_month


def save_rule(store: LedgerStore, rule: RecurringRule) -> None:
    rules = store.rules()
    if rule.id in rules:
        raise BudgetError("반복 번호가 이미 있어요.", "다시 시도해 주세요.")
    rules[rule.id] = rule
    store.save_rules(rules.values())


def remove_rule(store: LedgerStore, rule_id: str) -> None:
    rules = store.rules()
    if rule_id not in rules:
        raise BudgetError("없는 반복 번호예요.", "recurring list로 반복 번호를 확인해 주세요.")
    del rules[rule_id]
    store.save_rules(rules.values())


def generate(store: LedgerStore, month: str) -> tuple[int, int]:
    year, number = map(int, parse_month(month).split("-"))
    last = monthrange(year, number)[1]
    planned = {}
    for rule in store.rules().values():
        # 같은 규칙과 같은 달이면 다시 실행해도 같은 번호가 나옵니다.
        key = f"TX-{rule.id}-{year:04d}{number:02d}"
        planned[key] = Transaction(
            key, rule.type, date(year, number, min(last, rule.day)),
            rule.amount, rule.category, rule.memo, rule.tags,
        )
    total = len(planned)
    for record in store.iter_transactions():
        planned.pop(record.id, None)
    if planned:
        add_records(store, planned.values())
    return len(planned), total - len(planned)
