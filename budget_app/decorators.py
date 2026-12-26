"""명령을 실행하다 생긴 문제를 알아보기 쉬운 두 줄로 보여 줍니다."""

import sys
from collections.abc import Callable
from functools import wraps
from typing import ParamSpec

from .errors import BudgetError

P = ParamSpec("P")


def handle_errors(command: Callable[P, int]) -> Callable[P, int]:
    @wraps(command)
    def run(*args: P.args, **kwargs: P.kwargs) -> int:
        try:
            return command(*args, **kwargs)
        except BudgetError as error:
            reason, hint = str(error), error.hint
        except UnicodeError:
            reason = "입력하거나 출력하는 글자를 읽을 수 없어요."
            hint = "파일의 한글이 깨졌는지 확인하고 UTF-8 환경에서 다시 실행해 주세요."
        except ValueError:
            reason = "값을 읽거나 계산하는 중 문제가 생겼어요."
            hint = "숫자가 너무 길거나 형식이 잘못됐는지 확인해 주세요."
        except OSError as error:
            reason = f"저장할 폴더나 파일을 사용할 수 없어요. {error.filename or ''}"
            hint = "폴더 경로와 쓰기 권한, 남은 저장 공간을 확인해 주세요."
        except (EOFError, KeyboardInterrupt):
            reason = "입력이 중간에 멈췄어요."
            hint = "다시 실행한 뒤 각 질문에 답하고 엔터를 눌러 주세요."
        print(f"[오류] {reason}\n[힌트] {hint}", file=sys.stderr)
        return 1

    return run
