"""네 개의 저장 파일을 날짜와 시각을 붙인 ZIP 한 개로 묶습니다."""

from datetime import datetime
from pathlib import Path
from zipfile import BadZipFile, ZIP_DEFLATED, ZipFile

from .errors import BudgetError
from .repository import LedgerStore


def backup(store: LedgerStore, folder: Path) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    path = folder / f"budget-{stamp}.zip"
    file = path.open("xb")
    try:
        with file, ZipFile(file, "w", compression=ZIP_DEFLATED) as archive:
            for source in store.files:
                archive.write(source, arcname=source.name)
        with ZipFile(path) as archive:
            if archive.testzip() is not None:
                raise BadZipFile
    except BadZipFile:
        path.unlink(missing_ok=True)
        raise BudgetError("복사본을 확인할 수 없어요.", "저장 공간을 확인한 뒤 다시 시도해 주세요.") from None
    except BaseException:
        path.unlink(missing_ok=True)
        raise
    return path
