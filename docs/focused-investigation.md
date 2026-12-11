# Can two connections write to one SQLite database at the same time in WAL mode?

**Summary.** SQLite's write-ahead log (WAL) lets a reader and a writer overlap.
Each database still allows only one active write transaction at a time. [[1]](https://www.sqlite.org/wal.html) [[2]](https://www.sqlite.org/lang_transaction.html)

## Findings

The word “concurrent” could describe two different behaviors. A second connection
might be able to start a write while the first holds a write transaction. Or it
might only be able to read the last committed data during that write.

The SQLite documentation distinguishes the two. Section 2.2 of *Write-Ahead
Logging* says “writers and readers can run at the same time” and “there can
only be one writer at a time.” The transaction reference describes how a
second `BEGIN IMMEDIATE` can return `SQLITE_BUSY`. [[1]](https://www.sqlite.org/wal.html) [[2]](https://www.sqlite.org/lang_transaction.html)

| Operation on the second connection | Observed result |
| --- | --- |
| Read while the first connection holds an uncommitted insert | The read returned zero rows. |
| Start a write with a zero-second busy timeout | SQLite returned `SQLITE_BUSY`. |
| Start a write after the first connection commits | The write transaction started. |

## Method

The investigation used one track and two official SQLite pages, both cited.
On 2026-12-11 the self-check covered 2 selected pairs, 2 assessed, 2 supported
and 0 unverified. Citation integrity passed and both URLs responded.
The local check ran on SQLite 3.54.1 with Python 3.11 and 3.14.

<details>
<summary>Reproduce the three observations with Python 3.11+</summary>

```python
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

with TemporaryDirectory() as folder:
    database = Path(folder) / "test.db"
    with closing(sqlite3.connect(database)) as first, closing(sqlite3.connect(database, timeout=0)) as second:
        print("SQLite", sqlite3.sqlite_version)
        mode = first.execute("PRAGMA journal_mode=WAL").fetchone()[0]
        if mode != "wal":
            raise RuntimeError("This filesystem or SQLite build did not enable WAL")
        first.execute("CREATE TABLE events (id INTEGER)")
        first.commit()
        first.execute("BEGIN IMMEDIATE")
        first.execute("INSERT INTO events VALUES (1)")
        print("Rows visible:", second.execute("SELECT COUNT(*) FROM events").fetchone()[0])
        try:
            second.execute("BEGIN IMMEDIATE")
        except sqlite3.OperationalError as error:
            if error.sqlite_errorcode != sqlite3.SQLITE_BUSY:
                raise
            print("Concurrent write:", error.sqlite_errorname)
        else:
            raise AssertionError("Both connections started a write transaction")
        first.commit()
        second.execute("BEGIN IMMEDIATE")
        print("Write after commit:", second.in_transaction)
```

</details>

## Unresolved

This check covers a single database and a zero-second busy timeout. It leaves
open how long writes would wait under a production workload. The two reference
pages share one origin.

## Sources

[1] SQLite — Write-Ahead Logging, §2.2 — https://www.sqlite.org/wal.html — Accessed 2026-12-11 — Tier 1

[2] SQLite — Transaction, §§2.1–2.2 — https://www.sqlite.org/lang_transaction.html — Accessed 2026-12-11 — Tier 1
