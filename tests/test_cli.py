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

    def test_busy_ledger_blocks_second_writer(self) -> None:
        from budget_app.repository import LedgerStore

        first = self.add()
        path = self.data / "transactions.jsonl"
        before = path.read_bytes()
        with LedgerStore(self.data).session():
            result = self.run_app("add", answers="2024-01-01\nincome\nallowance\n500\n\n\n")
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("다른 창", result.stderr)
            self.assertNotIn("저장 완료", result.stdout)
            self.assertEqual(before, path.read_bytes())
        second = self.add()
        output = self.ok("list")
        self.assertIn(first, output)
        self.assertIn(second, output)

    def test_invalid_stored_text_keeps_file(self) -> None:
        key = self.add()
        path = self.data / "transactions.jsonl"
        good = path.read_bytes()
        for extra in (b'"memo":"\\ud800"', b'"amount":1'):
            damaged = good.rstrip()[:-1] + b',' + extra + b'}\n'
            if b"memo" in extra:
                damaged = damaged.replace(b'"memo":', b'"old":', 1)
            path.write_bytes(damaged)
            result = self.run_app("update", "-id", key, "-amount", "2000")
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("1번째 줄", result.stderr)
            self.assertNotIn("Traceback", result.stderr)
            self.assertEqual(path.read_bytes(), damaged)

    def test_all_subcommand_help(self) -> None:
        for command, actions in (("budget", ("show", "set")),
                                 ("category", ("list", "add", "remove")),
                                 ("recurring", ("add", "remove", "list", "generate"))):
            for action in actions:
                with self.subTest(command=command, action=action):
                    self.assertIn("도움말", self.ok(command, action, "-help"))
        self.assertFalse(self.data.exists())

    def test_short_option_does_not_delete(self) -> None:
        key = self.add()
        for args in (["--i", key], ["-id"], []):
            result = self.run_app("delete", *args)
            self.assertEqual(result.returncode, 2)
            self.assertIn("delete -help", result.stderr)
        self.assertIn(key, self.ok("list"))

    def test_streaming_search_across_batches(self) -> None:
        import csv

        source = self.data.parent / "여러 달.csv"
        with source.open("w", encoding="utf-8", newline="") as file:
            writer = csv.writer(file)
            writer.writerow(["date", "type", "category", "amount", "memo"])
            for index in range(5100):
                writer.writerow([f"2024-02-{index % 29 + 1:02d}", "expense", "food",
                                 1, f"순서{index}"])
        self.assertIn("5100건", self.ok("import", "--from", str(source)))
        expected = sorted(range(5100), key=lambda i: (i % 29, i), reverse=True)
        for args, count in ((["search", "-q", "순서"], 5100), (["list"], 10)):
            lines = self.ok(*args).splitlines()
            numbers = [int(line.split("|")[5].strip()[2:]) for line in lines if line.startswith("TX-")]
            self.assertEqual(numbers, expected[:count])

    def test_restore_whole_ledger(self) -> None:
        from zipfile import ZipFile

        self.ok("category", "add", "-name", "버스")
        self.add("2024-02-09", category="버스", amount=1500)
        self.ok("recurring", "add", "-day", "31", "-category", "allowance",
                "-amount", "50000", "-type", "income")
        self.ok("recurring", "generate", "-month", "2024-02")
        self.ok("budget", "set", "-month", "2024-02", "-amount", "10000")
        folder = self.data.parent / "백업"
        restored = self.data.parent / "복원"
        self.ok("backup", "--out-dir", str(folder))
        with ZipFile(next(folder.glob("*.zip"))) as archive:
            archive.extractall(restored)
        args = ["summary", "-month", "2024-02"]
        report = self.ok(*args, "-data-dir", str(restored))
        self.assertEqual(report, self.ok(*args))
        self.assertIn("잔액 48,500원", report)
        self.assertIn("15.0%", report)
        self.assertIn("새 기록 0건", self.ok("recurring", "generate", "-month", "2024-02",
                                          "-data-dir", str(restored)))

    def test_all_four_files_survive_restart(self) -> None:
        self.ok("category", "add", "-name", "여행")
        key = self.add(category="여행")
        self.ok("budget", "set", "-month", "2024-01", "-amount", "50000")
        self.ok("recurring", "add", "-day", "15", "-type", "income",
                "-category", "allowance", "-amount", "30000")
        paths = [self.data / f"{name}.jsonl" for name in
                 ("transactions", "categories", "budgets", "recurring")]
        before = [path.read_bytes() for path in paths]
        self.assertTrue(all(before))
        self.ok()
        self.assertIn(key, self.ok("list"))
        self.assertIn("여행", self.ok("category", "list"))
        self.assertIn("50,000원", self.ok("budget", "show", "-month", "2024-01"))
        self.assertIn("30,000원", self.ok("recurring", "list"))
        self.assertEqual(before, [path.read_bytes() for path in paths])

    def test_import_report_and_partial_success(self) -> None:
        original = self.add()
        path = self.data / "transactions.jsonl"
        before = path.read_bytes()
        args = ["import", "--from", "examples/mixed.csv"]
        result = self.run_app(*args)
        self.assertEqual(result.returncode, 1)
        self.assertIn("저장 성공 0건 | 검사 실패 2건 | 저장 취소 2건", result.stdout)
        self.assertEqual(before, path.read_bytes())
        result = self.run_app(*args, "--partial")
        self.assertEqual(result.returncode, 1)
        self.assertIn("[부분 성공] 전체 4건 | 저장 성공 2건 | 검사 실패 2건", result.stdout)
        self.assertIn("3번째 줄 · 금액", result.stderr)
        self.assertIn("5번째 줄 · 날짜", result.stderr)
        self.assertIn("고친 행만", result.stderr)
        records = self.ok("list")
        self.assertEqual(records.count("TX-"), 3)
        self.assertIn(original, records)
        self.assertIn("공책", records)
        self.assertIn("용돈", records)

    def test_partial_import_errors_and_multiline_memo(self) -> None:
        source = self.data.parent / "여러줄.csv"
        source.write_text(
            'date,type,category,amount,memo\n'
            '2024-01-01,expense,food,2000,"점심\n간식"\n'
            '2024-01-02,expense,food,1000\n'
            '2024-01-03,expense,없는분류,1000,시험\n'
            '2024-01-04,other,food,1000,시험\n'
            '2024-01-05,expense,food,1500,저녁\n', encoding="utf-8")
        result = self.run_app("import", "-partial", "-from", str(source))
        self.assertEqual(result.returncode, 1)
        self.assertIn("저장 성공 2건 | 검사 실패 3건", result.stdout)
        for line in (4, 5, 6):
            self.assertIn(f"CSV {line}번째 줄", result.stderr)
        self.assertIn("저녁", self.ok("list"))

    def test_partial_no_commit_on_fatal_error_or_all_invalid(self) -> None:
        self.add()
        path = self.data / "transactions.jsonl"
        before = path.read_bytes()
        source = self.data / "broken.csv"
        header = b"date,type,category,amount\n"
        valid = header + b"2024-01-01,income,allowance,100\n"
        for data in (b"wrong\n", valid + b'"bad', valid + b"\xff",
                     header + b"bad,expense,food,1\nbad,expense,food,2\n"):
            source.write_bytes(data)
            result = self.run_app("import", "-from", str(source), "--partial")
            self.assertEqual(result.returncode, 1)
            self.assertIn("[힌트]", result.stderr)
            self.assertNotIn("부분 성공", result.stdout)
            self.assertEqual(path.read_bytes(), before)
        self.assertIn("저장 성공 0건 | 검사 실패 2건", result.stdout)
        source.write_bytes(valid)
        self.assertIn("저장 성공 1건 | 검사 실패 0건",
                      self.ok("import", "-from", str(source), "--partial"))

    def test_limited_search_matches_full_order(self) -> None:
        self.add("2024-01-02")
        self.add("2024-02-01", category="transport")
        self.add("2024-01-02")
        self.add("2024-01-01")
        args = ["search", "-category", "food"]
        all_rows = self.ok(*args)
        short = self.ok(*args, "--limit", "2")
        self.assertEqual(short.splitlines(), all_rows.splitlines()[:4])
        self.assertNotEqual(self.run_app(*args, "-limit", "0").returncode, 0)
