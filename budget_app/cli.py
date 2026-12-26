"""사용자가 입력한 명령을 읽고 도움말을 보여 줍니다."""

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from .decorators import handle_errors
from .models import Transaction
from .repository import LedgerStore
from .validators import parse_amount, parse_category, parse_date, parse_tags, parse_type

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
        self.exit(2, "[오류] 명령어나 옵션을 확인해 주세요.\n"
                     "[힌트] python -m budget_app -help 로 사용법을 볼 수 있어요.\n")


def add_common_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("-data-dir", "--data-dir", type=Path, metavar="폴더",
                        default=argparse.SUPPRESS, help="기록을 보관할 폴더 (기본값 data)")
    parser.add_argument("-h", "-help", "--help", action="help", help="도움말 보기")


def build_parser() -> BudgetParser:
    parser = BudgetParser(
        prog="python -m budget_app",
        description="나만의 용돈 기입장 | 3단계에서는 저장 폴더를 준비하고 입력을 연습해요.",
        usage="%(prog)s [-data-dir 폴더] [명령어] [-help]",
        add_help=False,
    )
    add_common_options(parser)
    commands = parser.add_subparsers(
        prog=parser.prog, dest="command", title="명령어 목록", metavar="명령어",
        description="지금은 check로 연습할 수 있어요. 다른 명령은 준비 중이에요.",
    )
    for name, description in COMMANDS.items():
        child = commands.add_parser(
            name, help=description, description=description, add_help=False,
            epilog=None if name == "check" else "아직 준비 중인 기능이에요.",
        )
        add_common_options(child)
    return parser


def read_transaction(record_id: str, categories: tuple[str, ...]) -> Transaction:
    day = parse_date(input("날짜 (예 2024-01-15) > "))
    kind = parse_type(input("종류 (받은 돈 income / 쓴 돈 expense) > "))
    print("사용할 수 있는 분류", ", ".join(categories))
    category = parse_category(input("분류 > "), categories)
    amount = parse_amount(input("금액 (원 단위로 숫자만) > "))
    memo = input("메모 (없으면 엔터) > ").strip()
    tags = parse_tags(input("태그 (쉼표로 구분, 없으면 엔터) > "))
    return Transaction(record_id, kind, day, amount, category, memo, tags)


@handle_errors
def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command in (None, "check"):
        store = LedgerStore(getattr(args, "data_dir", Path("data")))
        categories = store.initialize()
        if args.command == "check":
            print("입력 연습이에요. 기입장에는 기록하지 않아요.")
            record = read_transaction("연습", categories)
            kind = "받은 돈" if record.type == "income" else "쓴 돈"
            print(f"[검사 통과] {record.date} | {kind} | {record.category} | {record.amount:,}원")
            return 0
        print(f"[준비 완료] {store.folder} 폴더에 저장 파일 4개가 준비됐어요.")
        parser.print_help()
        return 0

    print(f"[준비 중] {args.command} 기능은 아직 사용할 수 없어요.", file=sys.stderr)
    print(f"[힌트] python -m budget_app {args.command} -help 로 설명을 볼 수 있어요.", file=sys.stderr)
    return 1
