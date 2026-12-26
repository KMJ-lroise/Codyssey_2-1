"""기입장에서 문제가 생겼을 때 이유와 해결 방법을 함께 전달합니다."""


class BudgetError(Exception):
    def __init__(self, reason: str, hint: str) -> None:
        super().__init__(reason)
        self.hint = hint
