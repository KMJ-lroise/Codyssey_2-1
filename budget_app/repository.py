"""JSONL 파일에 기록을 한 줄씩 보관합니다."""

import json
import os
import sys
from contextlib import contextmanager
from collections.abc import Iterable, Iterator
from dataclasses import asdict
from datetime import date
from pathlib import Path
from tempfile import NamedTemporaryFile

from .errors import BudgetError
from .models import RecurringRule, Transaction
from .validators import parse_amount, parse_category, parse_date, parse_month, parse_type

DEFAULT_CATEGORIES = ("allowance", "food", "transport", "school", "salary", "rent", "etc")


def _unique_fields(fields: list[tuple[str, object]]) -> dict:
    # 같은 칸에 서로 다른 값이 있을 때 하나를 임의로 선택하지 않습니다.
    row = dict(fields)
    if len(row) != len(fields):
        raise ValueError
    return row


def _read_rows(path: Path) -> Iterator[tuple[int, dict]]:
    # 한 번에 한 줄만 읽습니다. 문제가 있는 줄을 조용히 건너뛰지 않습니다.
    with path.open("rb") as file:
        for number, line in enumerate(file, start=1):
            if not line.strip():
                continue
            try:
                row = json.loads(line.decode("utf-8"), object_pairs_hook=_unique_fields)
                # 잘못된 유니코드 이스케이프를 다시 저장하기 전에 찾습니다.
                if b"\\u" in line:
                    json.dumps(row, ensure_ascii=False).encode("utf-8")
                if not isinstance(row, dict):
                    raise ValueError
            except (ValueError, RecursionError):
                raise BudgetError(f"{path.name}의 {number}번째 줄을 읽을 수 없어요.",
                                  "파일을 복사해 둔 뒤 해당 줄의 형식을 확인해 주세요.") from None
            yield number, row


def _write_rows(path: Path, rows: Iterable[dict]) -> None:
    # 같은 폴더에서 새 파일을 완성한 다음에만 원래 파일과 바꿉니다.
    file = NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                              suffix=".jsonl", delete=False)
    temp = Path(file.name)
    try:
        with file:
            for row in rows:
                file.write(json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n")
            file.flush()
            os.fsync(file.fileno())
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def _fields(row: dict, categories: tuple[str, ...]) -> dict:
    """읽을 때와 쓸 때 같은 기준으로 파일의 한 줄을 검사합니다."""
    tags = row.get("tags", [])
    fields = ("id", "type", "category")
    if (not all(isinstance(row.get(k), str) for k in fields)
            or not row["id"].strip()
            or type(row.get("amount")) is not int
            or not isinstance(row.get("memo", ""), str)
            or not isinstance(tags, list)
            or not all(isinstance(t, str) for t in tags)):
        raise BudgetError("기록의 항목이 빠졌거나 형식이 달라요.",
                          "기록 번호와 날짜, 종류, 분류, 금액을 확인해 주세요.")
    return dict(
        id=row["id"], type=parse_type(row["type"]),
        amount=parse_amount(str(row["amount"])),
        category=parse_category(row["category"], categories),
        memo=row.get("memo", ""), tags=tuple(tags),
    )


def _transaction(row: dict, categories: tuple[str, ...]) -> Transaction:
    if not isinstance(row.get("date"), str):
        raise BudgetError("날짜를 읽을 수 없어요.", "연도-월-일 형식으로 적어 주세요.")
    return Transaction(date=parse_date(row["date"]), **_fields(row, categories))


def _rule(row: dict, categories: tuple[str, ...]) -> RecurringRule:
    day = row.get("day")
    if type(day) is not int or not 1 <= day <= 31:
        raise BudgetError("반복할 날짜를 확인해 주세요.", "1일부터 31일까지 지정할 수 있어요.")
    return RecurringRule(day=day, **_fields(row, categories))


class LedgerStore:
    """한 기입장에 속한 파일 네 개를 관리합니다."""

    def __init__(self, folder: Path) -> None:
        self.folder = folder
        self.transactions = folder / "transactions.jsonl"
        self.categories = folder / "categories.jsonl"
        self.budgets = folder / "budgets.jsonl"
        self.recurring = folder / "recurring.jsonl"
        self.files = (self.transactions, self.categories, self.budgets, self.recurring)

    @contextmanager
    def session(self) -> Iterator[None]:
        """한 번에 한 명령만 실행합니다. 창이 닫혀도 운영체제가 잠금을 풀어 줍니다."""
        self.folder.mkdir(parents=True, exist_ok=True)
        lock_path = self.folder / ".budget.lock"
        if lock_path.is_symlink():
            raise BudgetError("잠금 파일이 다른 곳을 가리켜요.", "저장 폴더를 확인해 주세요.")
        with lock_path.open("a+b") as lock:
            try:
                if sys.platform == "win32":
                    import msvcrt
                    lock.seek(0)
                    msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError:
                raise BudgetError("기입장을 잠글 수 없어요.",
                                  "다른 창에서 입력을 끝내고 다시 시도해 주세요.") from None
            yield

    def initialize(self) -> tuple[str, ...]:
        self.folder.mkdir(parents=True, exist_ok=True)
        for path in self.files:
            if path.is_symlink():
                raise BudgetError(f"{path.name}이 다른 파일로 연결돼 있어요.",
                                  "일반 파일을 사용하거나 다른 저장 폴더를 선택해 주세요.")
            if not path.exists():
                path.touch(exist_ok=False)
            if not path.is_file():
                raise BudgetError(f"{path.name} 자리에 파일을 만들 수 없어요.",
                                  "같은 이름의 폴더가 있는지 확인해 주세요.")

        names = self.category_names()
        if not names:
            _write_rows(self.categories, ({"name": name} for name in DEFAULT_CATEGORIES))
            return DEFAULT_CATEGORIES
        return names

    def category_names(self) -> tuple[str, ...]:
        names: list[str] = []
        for number, row in _read_rows(self.categories):
            name = row.get("name")
            if not isinstance(name, str) or not name.strip() or name.strip() in names:
                raise BudgetError(f"categories.jsonl의 {number}번째 분류가 올바르지 않아요.",
                                  "분류 이름이 비어 있거나 중복되는지 확인해 주세요.")
            names.append(name.strip())
        return tuple(names)

    def iter_transactions(self) -> Iterator[Transaction]:
        """기록을 요청할 때마다 한 건씩 읽어 돌려줍니다."""
        categories = self.category_names()
        for number, row in _read_rows(self.transactions):
            try:
                yield _transaction(row, categories)
            except BudgetError as error:
                raise BudgetError(f"transactions.jsonl의 {number}번째 줄에서 {error}",
                                  error.hint) from None

    def write_transactions(self, records: Iterable[Transaction]) -> None:
        """모든 기록이 검사를 통과한 뒤에만 파일을 교체합니다."""
        categories = self.category_names()

        def rows() -> Iterator[dict]:
            seen: set[str] = set()
            for record in records:
                if type(record.date) is not date:
                    raise BudgetError("기록의 날짜가 올바르지 않아요.", "날짜를 다시 확인해 주세요.")
                row = asdict(record)
                row["date"] = record.date.isoformat()
                row["tags"] = list(record.tags)
                _transaction(row, categories)
                if record.id in seen:
                    raise BudgetError("같은 기록 번호가 두 번 나왔어요.",
                                      "기록마다 다른 번호를 사용해 주세요.")
                seen.add(record.id)
                yield row

        _write_rows(self.transactions, rows())

    def save_categories(self, names: Iterable[str]) -> None:
        _write_rows(self.categories, ({"name": name} for name in names))

    def read_budgets(self) -> dict[str, int]:
        amounts: dict[str, int] = {}
        for number, row in _read_rows(self.budgets):
            month, amount = row.get("month"), row.get("amount")
            if (not isinstance(month, str) or type(amount) is not int or amount <= 0
                    or parse_month(month) != month or month in amounts):
                raise BudgetError(f"budgets.jsonl의 {number}번째 줄을 확인해 주세요.",
                                  "한 달에 예산을 한 번만 적고, 1원 이상을 입력해 주세요.")
            amounts[month] = amount
        return amounts

    def set_budget(self, month: str, amount: int) -> None:
        amounts = self.read_budgets()
        amounts[parse_month(month)] = parse_amount(str(amount))
        _write_rows(self.budgets, ({"month": key, "amount": value}
                                   for key, value in sorted(amounts.items())))

    def rules(self) -> dict[str, RecurringRule]:
        categories = self.category_names()
        rules = {}
        for number, row in _read_rows(self.recurring):
            try:
                rule = _rule(row, categories)
                if rule.id in rules:
                    raise BudgetError("반복 번호가 겹쳐요.", "규칙마다 다른 번호가 필요해요.")
            except BudgetError as error:
                raise BudgetError(f"recurring.jsonl의 {number}번째 줄을 확인해 주세요. {error}",
                                  error.hint) from None
            rules[rule.id] = rule
        return rules

    def save_rules(self, rules: Iterable[RecurringRule]) -> None:
        categories = self.category_names()

        def rows() -> Iterator[dict]:
            for rule in rules:
                row = {**asdict(rule), "tags": list(rule.tags)}
                _rule(row, categories)
                yield row

        _write_rows(self.recurring, rows())
