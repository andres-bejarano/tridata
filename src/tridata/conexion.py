"""How every repository of TriData opens its SQLite file (unit 193). Standard library only: nothing of `tridata`."""
from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path


class BaseSQLite:
    """A repository over the SQLite file `_db_path`, which each class sets.

    Each class keeps its own way of opening the base: turning on the foreign keys of one that does not watch them
    changes what its deletes do.
    """

    _db_path: Path
    _FILAS_POR_NOMBRE = True  # `sqlite3.Row`; False: plain tuples
    _CLAVES_AJENAS = False  # `PRAGMA foreign_keys = ON`

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        """Saves at the end, or nothing at all if something fails; always closes."""
        conn = sqlite3.connect(self._db_path)
        if self._FILAS_POR_NOMBRE:
            conn.row_factory = sqlite3.Row
        if self._CLAVES_AJENAS:
            conn.execute("PRAGMA foreign_keys = ON")
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()
