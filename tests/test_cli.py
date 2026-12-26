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

    def ok(self, *args: str, answers: str = "") -> str:
        result = self.run_app(*args, answers=answers)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def add(self, day="2024-01-15", kind="expense", category="food", amount=3000):
        answers = f"{day}\n{kind}\n{category}\n{amount}\n점심\n친구,간식\n"
        return self.ok("add", answers=answers).split("id=")[-1].strip()

    def test_create_list_update_delete(self) -> None:
        first = self.add()
        second = self.add()
        third = self.add("2023-12-31")
        self.assertNotEqual(first, second)
        self.assertIn(second, self.ok("list", "-limit", "1"))
        self.assertNotIn(third, self.ok("list", "--limit", "2"))
        self.ok("update", "-id", first, "-date", "2024-02-01", "--amount", "2000",
                "--type", "income", "-category", "allowance", "-memo", "용돈", "-tags", "")
        output = self.ok("list", "-limit", "1")
        for value in (first, "2024-02-01", "2,000원", "수입", "allowance", "용돈"):
            self.assertIn(value, output)
        self.assertNotIn("친구", output)
        self.ok("delete", "--id", first)
        self.assertNotIn(first, self.ok("list"))
        self.assertIn(second, self.ok("list"))

    def test_bad_change_leaves_file_intact(self) -> None:
        key = self.add()
        path = self.data / "transactions.jsonl"
        before = path.read_bytes()
        for command in (["update", "-id", key], ["delete", "-id", "없음"],
                        ["update", "-id", key, "-amount", "0"], ["list", "-limit", "-2"],
                        ["update", "-id", "없음", "-memo", "시험"]):
            result = self.run_app(*command)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("[힌트]", result.stderr)
            self.assertEqual(before, path.read_bytes())

    def test_search(self) -> None:
        jan = self.add("2024-01-31")
        feb = self.add("2024-02-01")
        self.add("2024-01-31", "income", "allowance")
        matches = self.ok("search", "-from", "2024-01-31", "--to", "2024-01-31",
                          "-type", "expense", "--category", "food", "-q", "점", "--tag", "간식")
        self.assertIn(jan, matches)
        self.assertNotIn(feb, matches)
        self.assertEqual(matches.count("TX-"), 1)
        all_rows = self.ok("search")
        self.assertLess(all_rows.index(feb), all_rows.index(jan))
        self.assertIn("없어요", self.ok("search", "-tag", "간"))
        self.assertNotEqual(self.run_app("search", "-from", "2024-01-31",
                                         "-to", "2024-01-01").returncode, 0)

    def test_category(self) -> None:
        self.ok("category", "add", answers="문구류\n")
        self.assertIn("문구류", self.ok("category", "list"))
        key = self.add(category="문구류")
        result = self.run_app("category", "remove", "--name", "문구류")
        self.assertIn("사용 중", result.stderr)
        self.ok("delete", "-id", key)
        self.ok("category", "remove", answers="문구류\n")
        self.assertNotIn("문구류", self.ok("category", "list"))

    def test_monthly_budget(self) -> None:
        self.add(kind="income", category="allowance", amount=10000)
        self.add()
        self.add(category="school", amount=500)
        self.add("2024-02-01")
        month = ["--month", "2024-01"]
        self.ok("budget", "set", *month, "-amount", "2800")
        self.assertIn("2,800원", self.ok("budget", "show", *month))
        report = self.ok("summary", *month, "-top", "1")
        for text in ("10,000원", "3,500원", "6,500원", "125.0%", "700원 초과", "1) food"):
            self.assertIn(text, report)
        self.assertNotIn("school", report)
        self.ok("budget", "set", *month, "--amount", "3500")
        self.assertNotIn("경고", self.ok("summary", *month))
        self.assertIn("데이터 없음", self.ok("summary", "-month", "2024-03"))
        self.assertNotEqual(self.run_app("summary", "-month", "2024-13").returncode, 0)

    def test_csv_round_trip(self) -> None:
        self.add("2024-02-01")
        key = self.add()
        self.ok("update", "-id", key, "-memo", '친구, "점심"')
        output = str(self.data / "한 달.csv")
        self.assertIn("1건", self.ok("export", "--out", output, "-month", "2024-01"))
        self.assertIn("이미", self.run_app("export", "-out", output, "-month", "2024-02").stderr)
        other = str(self.data / "새 기입장")
        self.assertIn("1건", self.ok("import", "--from", output, "-data-dir", other))
        result = self.ok("list", "--data-dir", other)
        self.assertIn('친구, "점심"', result)
        self.assertIn("간식", result)
        self.assertNotIn("2024-02-01", result)
        self.assertNotIn(key, result)
        self.assertIn("2건", self.ok("export", "--out", output + ".csv",
                                      "--from", "2024-01-15", "--to", "2024-02-01"))

    def test_csv_errors_do_not_change_records(self) -> None:
        self.add()
        path = self.data / "시험.csv"
        data = self.data / "transactions.jsonl"
        before = data.read_bytes()
        for args in ([], ["-from", "2024-01-01"], ["-from", "2024-01-01", "-month", "2024-01"]):
            self.assertNotEqual(self.run_app("export", "--out", str(path), *args).returncode, 0)
            self.assertFalse(path.exists())
        header = b"date,type,category,amount\n"
        valid = header + b"2024-01-01,income,allowance,3000\n"
        for bad in (b"", b"wrong", b"\xff", valid + b'"', valid + b"2024-01-01,expense,food,0\n",
                    valid + b"2024-02-31,expense,food,100\n", valid + b"a,b,c,d,e\n"):
            path.write_bytes(bad)
            result = self.run_app("import", "-from", str(path))
            self.assertIn("[힌트]", result.stderr)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(data.read_bytes(), before)
        path.write_bytes(b"\xef\xbb\xbf" + valid)
        self.assertIn("1건", self.ok("import", "-from", str(path)))

    def test_recurring_month_end(self) -> None:
        output = self.ok("recurring", "add", "--day", "31", "-type", "income",
                         "-category", "allowance", "-amount", "10000", "-memo", "용돈")
        rule = output.split("id=")[-1].strip()
        self.assertIn(rule, self.ok("recurring", "list"))
        self.assertIn("사용 중", self.run_app("category", "remove", "-name", "allowance").stderr)
        cmd = ["recurring", "generate", "--month", "2024-02"]
        self.assertIn("새 기록 1건", self.ok(*cmd))
        self.assertIn("새 기록 0건", self.ok(*cmd))
        self.ok("recurring", "generate", "-month", "2023-02")
        entries = self.ok("list")
        self.assertEqual(entries.count("TX-"), 2)
        self.assertIn("2024-02-29", entries)
        self.assertIn("2023-02-28", entries)
        self.ok("recurring", "remove", "-id", rule)
        self.assertIn("없어요", self.ok("recurring", "list"))
        self.assertEqual(entries, self.ok("list"))

    def test_recurring_interactive(self) -> None:
        for day in ("0", "32", "abc"):
            result = self.run_app("recurring", "add", answers=day+"\n")
            self.assertIn("31", result.stderr)
        self.ok("recurring", "add", answers="5\nexpense\nrent\n300000\n월세\n집\n")
        self.ok("recurring", "generate", "-month", "2024-05")
        self.assertIn("2024-05-05", self.ok("list"))

    def test_backup(self) -> None:
        from zipfile import ZipFile
        self.add()
        self.ok("budget", "set", "-month", "2024-01", "-amount", "4000")
        folder = self.data / "복사본"
        for _ in range(2):
            self.ok("backup", "--out-dir", str(folder))
        paths = list(folder.glob("budget-*.zip"))
        self.assertEqual(len(paths), 2)
        with ZipFile(paths[0]) as archive:
            self.assertEqual(len(archive.namelist()), 4)
            for path in self.data.glob("*.jsonl"):
                self.assertEqual(archive.read(path.name), path.read_bytes())

    def test_table_columns(self) -> None:
        from budget_app.formatter import width
        self.ok("category", "add", "-name", "학용품")
        self.add(category="학용품")
        self.add()
        rows = self.ok("list").splitlines()
        columns = [[width(cell) for cell in row.split("|")[:-1]] for row in rows if "|" in row]
        self.assertEqual(len(columns), 3)
        self.assertTrue(all(row == columns[0] for row in columns))
