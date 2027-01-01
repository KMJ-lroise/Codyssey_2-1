"""표 형태의 CSV 파일과 기입장 사이에서 기록을 옮깁니다."""

import csv
import os
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path

from .errors import BudgetError
from .models import Transaction
from .repository import LedgerStore
from .services import add_records, new_id, select
from .validators import parse_amount, parse_category, parse_date, parse_month, parse_tags, parse_type, period

COLUMNS = ("date", "type", "category", "amount", "memo", "tags")


@dataclass(frozen=True)
class RowError:
    line: int
    reason: str
    hint: str


@dataclass
class ImportReport:
    """검사를 통과한 수와 파일 교체까지 끝난 수를 구분합니다."""

    valid: int = 0
    saved: int = 0
    errors: list[RowError] = field(default_factory=list)


class _CancelImport(Exception):
    """임시 파일을 폐기하고 원본은 유지합니다."""


def _parse_row(row: dict[str, str], categories: tuple[str, ...]) -> Transaction:
    return Transaction(
        id=new_id(), date=parse_date(row["date"]), type=parse_type(row["type"]),
        category=parse_category(row["category"], categories),
        amount=parse_amount(row["amount"]), memo=row.get("memo", ""),
        tags=parse_tags(row.get("tags", "")),
    )


def _read_csv(path: Path, categories: tuple[str, ...],
              report: ImportReport) -> Iterator[Transaction]:
    with path.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.reader(file, strict=True)
        try:
            header = next(reader, [])
            if (len(set(header)) != len(header) or not set(COLUMNS[:4]) <= set(header)
                    or set(header) - set(COLUMNS)):
                raise BudgetError("CSV 첫 줄의 항목 이름이 맞지 않아 0건을 저장했어요.",
                                  "첫 줄에 " + ",".join(COLUMNS) + " 를 적어 주세요.")
            while True:
                # 메모에 줄바꿈이 있어도 해당 기록의 첫 줄을 표시합니다.
                line = reader.line_num + 1
                values = next(reader, None)
                if values is None:
                    break
                if not values:
                    continue
                try:
                    if len(values) != len(header):
                        raise BudgetError("첫 줄과 칸 수가 달라요.",
                                          "쉼표가 들어간 내용은 큰따옴표로 감싸 주세요.")
                    item = _parse_row(dict(zip(header, values)), categories)
                except BudgetError as error:
                    report.errors.append(RowError(line, str(error), error.hint))
                    continue
                report.valid += 1
                yield item
        except UnicodeDecodeError:
            raise BudgetError("글자를 읽을 수 없어 0건을 저장했어요.",
                              "UTF-8 CSV 형식으로 저장해 주세요.") from None
        except csv.Error:
            raise BudgetError(f"CSV {reader.line_num}번째 줄 근처에서 읽기가 중단돼 0건을 저장했어요.",
                              "따옴표와 쉼표를 확인해 주세요.") from None


def import_csv(store: LedgerStore, path: Path, *, partial: bool = False) -> ImportReport:
    if not path.is_file():
        raise BudgetError("가져올 파일을 찾을 수 없어요.", "파일 이름과 위치를 확인해 주세요.")
    report = ImportReport()

    def checked() -> Iterator[Transaction]:
        yield from _read_csv(path, store.category_names(), report)
        if not report.valid or (report.errors and not partial):
            raise _CancelImport

    try:
        # 오류가 있는 행만 건너뛸 때도 마지막에 딱 한 번 교체합니다.
        add_records(store, checked())
    except _CancelImport:
        return report
    report.saved = report.valid
    return report


def export_csv(store: LedgerStore, path: Path, month: str | None,
               start: str | None, end: str | None) -> int:
    if month is not None and start is None and end is None:
        month = parse_month(month)
    elif month is not None or start is None or end is None:
        raise BudgetError("내보낼 기간을 하나 정해 주세요.",
                          "-month 2024-01 또는 -from 2024-01-01 -to 2024-01-31을 써 주세요.")
    first, last = period(start, end)
    records = select(store.iter_transactions(), month=month, start=first, end=last)
    try:
        file = path.open("x", encoding="utf-8", newline="")
    except FileExistsError:
        raise BudgetError("같은 이름의 파일이 이미 있어요.", "다른 파일 이름을 골라 주세요.") from None
    count = 0
    try:
        with file:
            writer = csv.writer(file)
            writer.writerow(COLUMNS)
            for item in records:
                writer.writerow([item.date, item.type, item.category, item.amount,
                                 item.memo, ",".join(item.tags)])
                count += 1
            file.flush()
            os.fsync(file.fileno())
    except BaseException:
        path.unlink(missing_ok=True)
        raise
    return count
