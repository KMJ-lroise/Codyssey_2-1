"""실제 용돈 기록과 섞이지 않도록 임시 폴더에서 검사합니다."""

import unittest
from dataclasses import replace
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from budget_app.errors import BudgetError
from budget_app.models import Transaction
from budget_app.repository import DEFAULT_CATEGORIES, LedgerStore
from budget_app.validators import parse_amount, parse_date, parse_tags


class StorageTests(unittest.TestCase):
    def setUp(self) -> None:
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.store = LedgerStore(Path(folder.name) / "data")
        self.store.initialize()
        self.record = Transaction("TX-1", "expense", date(2024, 2, 29), 3000,
                                  "food", "점심", ("친구", "간식"))

    def test_files_and_default_categories(self) -> None:
        self.assertEqual({p.name for p in self.store.folder.iterdir()}, {
            "transactions.jsonl", "categories.jsonl", "budgets.jsonl", "recurring.jsonl",
        })
        self.assertEqual(self.store.category_names(), DEFAULT_CATEGORIES)
        self.store.categories.write_text("  \n", encoding="utf-8")
        self.assertEqual(self.store.initialize(), DEFAULT_CATEGORIES)
        self.assertEqual(self.store.category_names(), DEFAULT_CATEGORIES)

    def test_round_trip(self) -> None:
        self.store.write_transactions([self.record])
        reopened = LedgerStore(self.store.folder)
        reopened.initialize()
        self.assertEqual(list(reopened.iter_transactions()), [self.record])
        self.assertIn("점심", reopened.transactions.read_text(encoding="utf-8"))

    def test_invalid_record_preserves_original(self) -> None:
        self.store.write_transactions([self.record])
        original = self.store.transactions.read_bytes()
        for bad in (replace(self.record, id="TX-2", amount=-1),
                    replace(self.record, id="TX-2", category="미등록"), self.record):
            with self.subTest(record=bad), self.assertRaises(BudgetError):
                self.store.write_transactions([self.record, bad])
            self.assertEqual(self.store.transactions.read_bytes(), original)
            self.assertEqual(len(list(self.store.folder.iterdir())), 4)

    def test_failure_during_save(self) -> None:
        self.store.write_transactions([self.record])
        with patch("budget_app.repository.os.fsync", side_effect=OSError("저장 공간 부족")):
            with self.assertRaises(OSError):
                self.store.write_transactions([replace(self.record, amount=9000)])
        self.assertEqual(list(self.store.iter_transactions()), [self.record])
        self.assertEqual(len(list(self.store.folder.iterdir())), 4)

    def test_streaming_and_bad_line(self) -> None:
        self.store.write_transactions([self.record])
        with self.store.transactions.open("ab") as file:
            file.write(b"{bad data}\n")
        records = self.store.iter_transactions()
        self.assertEqual(next(records), self.record)
        with self.assertRaisesRegex(BudgetError, "2번째"):
            next(records)

    def test_corrupt_categories_not_overwritten(self) -> None:
        for data in (b"broken", b"{}", b"\xff", b'{"name":"a"}\n{"name":"a"}'):
            self.store.categories.write_bytes(data)
            with self.assertRaises(BudgetError):
                self.store.initialize()
            self.assertEqual(self.store.categories.read_bytes(), data)


class ValidatorTests(unittest.TestCase):
    def test_date(self) -> None:
        self.assertEqual(parse_date("2024-02-29"), date(2024, 2, 29))
        for text in ("2024-13-40", "2023-02-29", "2024-2-1", "20240229", ""):
            with self.subTest(text=text), self.assertRaises(BudgetError):
                parse_date(text)

    def test_amount(self) -> None:
        self.assertEqual(parse_amount(" 3000 "), 3000)
        for text in ("", "0", "-10", "1.5", "2,000", "1_000", "천 원"):
            with self.subTest(text=text), self.assertRaises(BudgetError):
                parse_amount(text)

    def test_tags(self) -> None:
        self.assertEqual(parse_tags("친구, 간식,,"), ("친구", "간식"))
        self.assertEqual(parse_tags(""), ())


class AtomicChangeTests(unittest.TestCase):
    def test_failed_update_and_delete_keep_original(self) -> None:
        from budget_app.services import change_record

        with TemporaryDirectory() as folder:
            store = LedgerStore(Path(folder))
            store.initialize()
            store.write_transactions([
                Transaction("TX-1", "income", date(2024, 5, 1), 20000, "allowance"),
                Transaction("TX-2", "expense", date(2024, 5, 2), 3500, "food"),
            ])
            before = store.transactions.read_bytes()
            for changes in ({"amount": 4000}, None):
                with self.subTest(changes=changes):
                    with patch("pathlib.Path.replace", side_effect=OSError("교체 실패")):
                        with self.assertRaises(OSError):
                            change_record(store, "TX-2", changes)
                    self.assertEqual(store.transactions.read_bytes(), before)
                    self.assertEqual(set(store.folder.iterdir()), set(store.files))

    def test_partial_import_write_failure_keeps_original(self) -> None:
        from budget_app.csv_io import import_csv

        with TemporaryDirectory() as folder:
            store = LedgerStore(Path(folder))
            store.initialize()
            store.write_transactions([
                Transaction("TX-1", "income", date(2024, 1, 1), 2000, "allowance"),
            ])
            before = store.transactions.read_bytes()
            with patch("pathlib.Path.replace", side_effect=OSError("교체 실패")):
                with self.assertRaises(OSError):
                    import_csv(store, Path("examples/mixed.csv"), partial=True)
            self.assertEqual(store.transactions.read_bytes(), before)
            self.assertEqual(set(store.folder.iterdir()), set(store.files))
