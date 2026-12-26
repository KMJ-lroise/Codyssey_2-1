"""많은 검색 결과를 작은 묶음으로 정렬한 다음 최신 날짜부터 합칩니다."""

import json
from collections.abc import Iterable, Iterator
from dataclasses import asdict
from datetime import date
from heapq import merge
from itertools import islice
from pathlib import Path
from tempfile import TemporaryDirectory

from .models import Transaction


def _chunk(path: Path) -> Iterator[tuple[date, int, Transaction]]:
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            order, row = json.loads(line)
            row["date"] = date.fromisoformat(row["date"])
            row["tags"] = tuple(row["tags"])
            yield row["date"], order, Transaction(**row)


def newest_first(records: Iterable[Transaction], size: int = 2048) -> Iterator[Transaction]:
    # 날짜가 같은 경우 입력한 순서까지 비교합니다.
    ranked = ((item.date, order, item) for order, item in enumerate(records))
    with TemporaryDirectory() as folder:
        chunks = []
        while True:
            group = sorted(islice(ranked, size), reverse=True)
            if len(group) < size:
                break
            path = Path(folder) / f"{len(chunks)}.jsonl"
            with path.open("w", encoding="utf-8") as file:
                for day, order, item in group:
                    row = {**asdict(item), "date": day.isoformat()}
                    file.write(json.dumps([order, row], ensure_ascii=False) + "\n")
            chunks.append(_chunk(path))
        try:
            for _, _, item in merge(group, *chunks, reverse=True):
                yield item
        finally:
            for chunk in chunks:
                chunk.close()
