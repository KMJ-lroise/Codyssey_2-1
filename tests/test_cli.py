"""실제로 프로그램을 실행해서 첫 화면과 도움말을 확인합니다."""

import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from budget_app.cli import COMMANDS


class CliTests(unittest.TestCase):
    def setUp(self) -> None:
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data = Path(folder.name) / "연습 폴더"

    def run_app(self, *args: str, answers: str = "") -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, "-m", "budget_app", "-data-dir", str(self.data), *args],
            input=answers, capture_output=True, text=True, check=False,
        )

    def test_start(self) -> None:
        result = self.run_app()
        self.assertEqual(result.returncode, 0)
        self.assertIn("나만의 용돈 기입장", result.stdout)
        for name in COMMANDS:
            self.assertIn(name, result.stdout)

    def test_help_options(self) -> None:
        for flag in ("-help", "--help", "-h"):
            with self.subTest(flag=flag):
                result = self.run_app(flag)
                self.assertEqual(result.returncode, 0)
                self.assertIn("나만의 용돈 기입장", result.stdout)

    def test_command_help(self) -> None:
        for name, description in COMMANDS.items():
            with self.subTest(command=name):
                result = self.run_app(name, "-help")
                self.assertEqual(result.returncode, 0)
                self.assertIn(description, result.stdout)

    def test_unknown_command(self) -> None:
        result = self.run_app("oops")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("[힌트]", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_practice_never_saves(self) -> None:
        other = self.data / "다른 폴더"
        result = self.run_app("check", "--data-dir", str(other),
                              answers="2024-02-29\nexpense\nfood\n3000\n점심\n친구,간식\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("[검사 통과]", result.stdout)
        self.assertIn("3,000원", result.stdout)
        self.assertEqual((other / "transactions.jsonl").read_bytes(), b"")
        self.assertFalse((self.data / "transactions.jsonl").exists())

    def test_invalid_input(self) -> None:
        for answers, message in [
            ("2023-02-29", "날짜"),
            ("2024-02-29\nother", "income"),
            ("2024-02-29\nexpense\n미등록", "분류"),
            ("2024-02-29\nexpense\nfood\n0", "금액"),
            ("", "입력이 중간에"),
        ]:
            with self.subTest(answers=answers):
                result = self.run_app("check", answers=answers)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(message, result.stderr)
                self.assertIn("[힌트]", result.stderr)
                self.assertNotIn("Traceback", result.stderr)
                self.assertEqual((self.data / "transactions.jsonl").read_bytes(), b"")

    def test_unusable_directory(self) -> None:
        self.data.write_bytes(b"original")
        result = self.run_app()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("[힌트]", result.stderr)
        self.assertEqual(self.data.read_bytes(), b"original")

    def test_restart_preserves_files(self) -> None:
        self.assertEqual(self.run_app().returncode, 0)
        path = self.data / "categories.jsonl"
        path.write_text('{"name": "간식"}\n', encoding="utf-8")
        result = self.run_app("check", answers="2024-01-01\nexpense\n간식\n1000\n\n\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("간식", result.stdout)
        self.assertEqual(path.read_text(encoding="utf-8"), '{"name": "간식"}\n')
