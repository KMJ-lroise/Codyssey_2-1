"""사용자가 입력한 명령을 읽고 도움말을 보여 줍니다."""

import argparse
import sys
from collections.abc import Sequence

COMMANDS = {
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


def add_help_option(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("-h", "-help", "--help", action="help", help="도움말 보기")


def build_parser() -> BudgetParser:
    parser = BudgetParser(
        prog="python -m budget_app",
        description="나만의 용돈 기입장 | 2단계에서는 도움말만 볼 수 있어요.",
        usage="%(prog)s [명령어] [-help]",
        add_help=False,
    )
    add_help_option(parser)
    commands = parser.add_subparsers(prog=parser.prog, dest="command", title="만들 예정인 기능", metavar="명령어")
    for name, description in COMMANDS.items():
        child = commands.add_parser(
            name, help=description, description=description, add_help=False,
            epilog="아직 준비 중인 기능이에요. 지금은 도움말만 볼 수 있어요.",
        )
        add_help_option(child)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command is None:
        parser.print_help()
        return 0

    print(f"[준비 중] {args.command} 기능은 아직 사용할 수 없어요.", file=sys.stderr)
    print(f"[힌트] python -m budget_app {args.command} -help 로 설명을 볼 수 있어요.", file=sys.stderr)
    return 1
