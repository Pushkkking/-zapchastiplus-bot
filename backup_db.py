import argparse
import os
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import NamedTemporaryFile

from config import DB_NAME


def backup_database(source: Path, destination: Path) -> None:
    source = source.resolve(strict=True)
    destination = destination.resolve()
    if destination == source or (
        destination.exists() and destination.samefile(source)
    ):
        raise ValueError('Укажите отдельный файл для резервной копии.')

    destination.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=destination.parent, prefix='.backup-', delete=False) as temporary:
        snapshot = Path(temporary.name)

    try:
        with (
            closing(sqlite3.connect(source.as_uri() + '?mode=ro', uri=True)) as live,
            closing(sqlite3.connect(snapshot)) as backup,
        ):
            live.backup(backup)
        os.replace(snapshot, destination)
    finally:
        snapshot.unlink(missing_ok=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Создать согласованную резервную копию SQLite.')
    parser.add_argument('destination', type=Path, help='Путь к файлу резервной копии')
    args = parser.parse_args()
    try:
        backup_database(Path(DB_NAME), args.destination)
    except (OSError, sqlite3.Error, ValueError) as exc:
        parser.exit(1, f'Ошибка резервного копирования: {exc}\n')
