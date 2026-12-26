"""실제로 프로그램을 실행해서 첫 화면과 도움말을 확인합니다."""

import subprocess
import sys
import unittest

from budget_app.cli import COMMANDS


def run_app(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "budget_app", *args],
        capture_output=True, text=True, check=False,
    )


class CliTests(unittest.TestCase):
    def test_start(self) -> None:
        result = run_app()
        self.assertEqual(result.returncode, 0)
        self.assertIn("나만의 용돈 기입장", result.stdout)
        for name in COMMANDS:
            self.assertIn(name, result.stdout)

    def test_help_options(self) -> None:
        for flag in ("-help", "--help", "-h"):
            with self.subTest(flag=flag):
                result = run_app(flag)
                self.assertEqual(result.returncode, 0)
                self.assertIn("나만의 용돈 기입장", result.stdout)

    def test_command_help(self) -> None:
        for name, description in COMMANDS.items():
            with self.subTest(command=name):
                result = run_app(name, "-help")
                self.assertEqual(result.returncode, 0)
                self.assertIn(description, result.stdout)

    def test_unknown_command(self) -> None:
        result = run_app("oops")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("[힌트]", result.stderr)
        self.assertNotIn("Traceback", result.stderr)
