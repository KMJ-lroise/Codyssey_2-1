"""사용자가 입력한 명령을 읽고 도움말을 보여 줍니다."""

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from .backup import backup
from .csv_io import ImportReport, export_csv, import_csv
from .decorators import handle_errors
from .errors import BudgetError
from .formatter import print_records
from .ordering import newest_first
from .services import add_records, change_category, change_record, latest, new_id, select, summary
from .models import RecurringRule, Transaction
from .recurring import generate, remove_rule, save_rule
from .repository import LedgerStore
from .validators import (
    parse_amount, parse_category, parse_count, parse_date, parse_day,
    parse_month, parse_tags, parse_type, period,
)

COMMANDS = {
    "check": "연습으로 입력한 내용이 맞는지 검사해요. 기록은 저장하지 않아요.",
    "add": "받은 돈이나 쓴 돈을 기록해요.",
    "list": "최근 기록부터 차례로 보여 줘요.",
    "search": "날짜, 분류, 메모 등으로 기록을 찾아요.",
    "summary": "한 달 동안 받은 돈, 쓴 돈, 남은 돈을 계산해요.",
    "budget": "한 달에 얼마까지 쓸지 정하고 확인해요.",
    "category": "식비, 교통비 같은 분류를 관리해요.",
    "update": "잘못 적은 기록을 고쳐요.",
    "delete": "선택한 기록을 지워요.",
    "import": "CSV 파일에서 기록을 가져와요.",
    "export": "선택한 기간의 기록을 CSV 파일로 내보내요.",
    "backup": "기입장의 복사본을 만들어요.",
    "recurring": "매달 반복되는 용돈이나 지출을 관리해요.",
}


class BudgetParser(argparse.ArgumentParser):
    """입력 실수가 있을 때 다시 시도할 방법을 알려 줍니다."""

    def format_help(self) -> str:
        text = super().format_help()
        return text.replace("usage: ", "사용법  ", 1).replace("\noptions:", "\n선택 사항")

    def error(self, message: str) -> None:
        reason = "명령어나 옵션을 확인해 주세요."
        if "required:" in message:
            names = message.split("required:", 1)[1].strip()
            reason = f"필수 항목이 빠졌어요. {names}" if names != "action" else "할 일을 선택해 주세요."
        elif "expected one argument" in message:
            reason = f"{message.split(':', 1)[0].removeprefix('argument ')} 뒤에 값이 필요해요."
        self.exit(2, f"[오류] {reason}\n[힌트] {self.prog} -help 로 사용법을 볼 수 있어요.\n")


def add_common_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("-data-dir", "--data-dir", type=Path, metavar="폴더",
                        default=argparse.SUPPRESS, help="기록을 보관할 폴더 (기본값 data)")
    parser.add_argument("-h", "-help", "--help", action="help", help="도움말 보기")


def option(parser: argparse.ArgumentParser, name: str, label: str, **kwargs) -> None:
    parser.add_argument("-" + name, "--" + name, metavar=label, help=label, **kwargs)


def transaction_options(parser: argparse.ArgumentParser, name: str) -> None:
    if name == "list":
        option(parser, "limit", "개수", default="10")
    if name in ("update", "delete"):
        option(parser, "id", "기록번호", required=True)
    if name == "update":
        for key, label in (("date", "날짜"), ("type", "종류"), ("category", "분류"),
                           ("amount", "금액"), ("memo", "메모"), ("tags", "태그")):
            option(parser, key, label)


def actions(parser: argparse.ArgumentParser, labels: dict[str, str]) -> dict:
    choices = parser.add_subparsers(dest="action", required=True, title="할 일")
    result = {}
    for name, description in labels.items():
        child = choices.add_parser(name, description=description, help=description, add_help=False, allow_abbrev=False)
        add_common_options(child)
        result[name] = child
    return result


def report_options(parser: argparse.ArgumentParser, name: str) -> None:
    if name == "search":
        option(parser, "from", "시작일", dest="start")
        option(parser, "to", "종료일", dest="end")
        option(parser, "category", "분류")
        option(parser, "type", "종류")
        option(parser, "q", "메모에_들어간_말")
        option(parser, "tag", "태그")
        option(parser, "limit", "최신_몇_건")
    elif name == "summary":
        option(parser, "month", "연도-월", required=True)
        option(parser, "top", "순위", default="3")
    elif name == "budget":
        choices = actions(parser, {"set": "예산 정하기", "show": "예산 확인하기"})
        for child in choices.values():
            option(child, "month", "연도-월", required=True)
        option(choices["set"], "amount", "금액", required=True)
    elif name == "category":
        choices = actions(parser, {"add": "분류 추가", "list": "분류 보기", "remove": "분류 삭제"})
        choices["remove"].epilog = (
            "거래 또는 반복 규칙에서 쓰는 분류와 마지막 하나 남은 분류는 지울 수 없어요."
        )
        for action in ("add", "remove"):
            option(choices[action], "name", "분류명")


def recurring_options(parser: argparse.ArgumentParser) -> None:
    choices = actions(parser, {
        "add": "반복 규칙을 등록해요. 아무 옵션도 없으면 순서대로 물어봐요.",
        "list": "반복 규칙을 확인해요.",
        "generate": "선택한 달에 반복 기록을 만들어요.",
        "remove": "반복 규칙만 지워요. 이미 만든 거래는 남아요.",
    })
    for key, label in (("day", "매달_며칠"), ("type", "종류"), ("category", "분류"),
                       ("amount", "금액"), ("memo", "메모"), ("tags", "태그")):
        option(choices["add"], key, label)
    option(choices["generate"], "month", "연도-월", required=True)
    option(choices["remove"], "id", "반복번호", required=True)


def build_parser() -> BudgetParser:
    parser = BudgetParser(
        prog="python -m budget_app",
        description="나만의 용돈 기입장",
        usage="%(prog)s [-data-dir 폴더] [명령어] [-help]",
        add_help=False,
    )
    add_common_options(parser)
    commands = parser.add_subparsers(
        prog=parser.prog, dest="command", title="명령어 목록", metavar="명령어",
        description="각 명령어 뒤에 -help를 붙이면 사용법을 볼 수 있어요.",
    )
    for name, description in COMMANDS.items():
        child = commands.add_parser(
            name, help=description, description=description, add_help=False, allow_abbrev=False,
        )
        add_common_options(child)
        transaction_options(child, name)
        report_options(child, name)
        if name == "backup":
            option(child, "out-dir", "백업폴더", type=Path, default=Path("backups"))
        elif name == "recurring":
            recurring_options(child)
        elif name == "import":
            option(child, "from", "CSV파일", dest="source", required=True, type=Path)
            child.add_argument("-partial", "--partial", action="store_true",
                               help="오류 행을 건너뛰고 정상 행만 저장")
            child.epilog = "기본은 한 행이라도 잘못되면 전체 취소예요. 오류 줄과 원인을 표시해요."
        elif name == "export":
            option(child, "out", "CSV파일", required=True, type=Path)
            option(child, "month", "연도-월")
            option(child, "from", "시작일", dest="start")
            option(child, "to", "종료일", dest="end")
            child.epilog = "한 달(-month) 또는 기간(-from과 -to)을 선택해 주세요."
    return parser


def read_fields(categories: tuple[str, ...]) -> dict:
    kind = parse_type(input("종류 (받은 돈 income / 쓴 돈 expense) > "))
    print("사용할 수 있는 분류", ", ".join(categories))
    category = parse_category(input("분류 > "), categories)
    amount = parse_amount(input("금액 (원 단위로 숫자만) > "))
    memo = input("메모 (없으면 엔터) > ").strip()
    tags = parse_tags(input("태그 (쉼표로 구분, 없으면 엔터) > "))
    return dict(type=kind, amount=amount, category=category, memo=memo, tags=tags)


def read_transaction(record_id: str, categories: tuple[str, ...]) -> Transaction:
    day = parse_date(input("날짜 (예 2024-01-15) > "))
    return Transaction(id=record_id, date=day, **read_fields(categories))


def manage_recurring(store: LedgerStore, args: argparse.Namespace) -> None:
    if args.action == "list":
        print_records(store.rules().values())
    elif args.action == "remove":
        remove_rule(store, args.id)
        print(f"[반복 규칙 삭제 완료] id={args.id}")
    elif args.action == "generate":
        count, skipped = generate(store, args.month)
        print(f"[{args.month}] 새 기록 {count}건, 이미 만든 기록 {skipped}건")
    elif args.action == "add":
        categories = store.category_names()
        required = (args.day, args.type, args.category, args.amount)
        if all(value is None for value in (*required, args.memo, args.tags)):
            day = parse_day(input("매달 며칠에 기록할까요? (1~31) > "))
            fields = read_fields(categories)
        elif any(value is None for value in required):
            raise BudgetError("반복 규칙에 빠진 항목이 있어요.",
                              "-day, -type, -category, -amount를 함께 적어 주세요.")
        else:
            day = parse_day(args.day)
            fields = dict(type=parse_type(args.type), amount=parse_amount(args.amount),
                          category=parse_category(args.category, categories),
                          memo=args.memo or "", tags=parse_tags(args.tags or ""))
        rule = RecurringRule(id="R-" + new_id()[3:], day=day, **fields)
        save_rule(store, rule)
        print(f"[반복 규칙 저장 완료] id={rule.id}")


def update_fields(args: argparse.Namespace, categories: tuple[str, ...]) -> dict:
    parsers = {
        "date": parse_date, "type": parse_type, "amount": parse_amount,
        "category": lambda name: parse_category(name, categories),
        "memo": str.strip, "tags": parse_tags,
    }
    fields = {key: parse(getattr(args, key)) for key, parse in parsers.items()
              if getattr(args, key) is not None}
    if not fields:
        raise BudgetError("고칠 항목이 없어요.", "예를 들어 --amount 3000을 붙여 주세요.")
    return fields


def show_search(store: LedgerStore, args: argparse.Namespace) -> None:
    start, end = period(args.start, args.end)
    kind = parse_type(args.type) if args.type is not None else None
    category = None
    if args.category is not None:
        category = parse_category(args.category, store.category_names())
    matches = select(store.iter_transactions(), start=start, end=end, category=category,
                     kind=kind, query=args.q, tag=args.tag)
    if args.limit is None:
        print_records(newest_first(matches))
    else:
        print_records(latest(matches, parse_count(args.limit)))


def show_import(report: ImportReport) -> int:
    failed = len(report.errors)
    canceled = report.valid - report.saved
    status = "가져오기 완료" if not failed else ("부분 성공" if report.saved else "가져오기 취소")
    print(f"[{status}] 전체 {report.valid + failed}건 | 저장 성공 {report.saved}건 | "
          f"검사 실패 {failed}건 | 저장 취소 {canceled}건", flush=True)
    if not failed:
        return 0
    for error in report.errors:
        print(f"[오류] CSV {error.line}번째 줄 · {error.reason}", file=sys.stderr)
        print(f"[힌트] {error.hint}", file=sys.stderr)
    if report.saved:
        print("[힌트] 이미 저장된 행은 빼고 고친 행만 다시 가져오세요.", file=sys.stderr)
    elif canceled:
        print("[힌트] 모두 고쳐서 다시 시도하거나 --partial로 정상 행만 저장하세요.", file=sys.stderr)
    return 1


def manage_budget(store: LedgerStore, args: argparse.Namespace) -> None:
    month = parse_month(args.month)
    if args.action == "set":
        amount = parse_amount(args.amount)
        store.set_budget(month, amount)
        print(f"[저장 완료] {month} 예산 {amount:,}원")
    else:
        amount = store.read_budgets().get(month)
        print(f"{month} 예산 {amount:,}원" if amount else f"{month} 예산을 아직 정하지 않았어요.")


@handle_errors
def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    store = LedgerStore(getattr(args, "data_dir", Path("data")))
    with store.session():
        return execute(parser, args, store)


def execute(parser: BudgetParser, args: argparse.Namespace, store: LedgerStore) -> int:
    categories = store.initialize()
    if args.command is None:
        print(f"[준비 완료] {store.folder} 폴더에 저장 파일 4개가 준비됐어요.")
        parser.print_help()
    elif args.command == "check":
        print("입력 연습이에요. 기입장에는 기록하지 않아요.")
        record = read_transaction("연습", categories)
        kind = "받은 돈" if record.type == "income" else "쓴 돈"
        print(f"[검사 통과] {record.date} | {kind} | {record.category} | {record.amount:,}원")
    elif args.command == "add":
        record = read_transaction(new_id(), categories)
        add_records(store, [record])
        print(f"[저장 완료] id={record.id}")
    elif args.command == "list":
        print_records(latest(store.iter_transactions(), parse_count(args.limit)))
    elif args.command == "import":
        return show_import(import_csv(store, args.source, partial=args.partial))
    elif args.command == "export":
        count = export_csv(store, args.out, args.month, args.start, args.end)
        print(f"[내보내기 완료] {args.out} ({count}건)")
    elif args.command == "search":
        show_search(store, args)
    elif args.command == "summary":
        print(*summary(store, parse_month(args.month), parse_count(args.top)), sep="\n")
    elif args.command == "budget":
        manage_budget(store, args)
    elif args.command == "category":
        if args.action == "list":
            print(*categories, sep="\n")
        else:
            name = args.name if args.name is not None else input("분류 이름 > ")
            change_category(store, args.action, name)
            action = "추가" if args.action == "add" else "삭제"
            print(f"[분류 {action} 완료] {name.strip()}")
    elif args.command == "update":
        change_record(store, args.id, update_fields(args, categories))
        print(f"[수정 완료] id={args.id}")
    elif args.command == "delete":
        change_record(store, args.id, None)
        print(f"[삭제 완료] id={args.id}")
    elif args.command == "recurring":
        manage_recurring(store, args)
    elif args.command == "backup":
        path = backup(store, args.out_dir)
        print(f"[백업 완료] {path}")
    return 0
