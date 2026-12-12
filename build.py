"""Build deterministic synthetic entitlement evidence and optional row-level SQLite."""
import argparse
from collections import Counter
from datetime import date, timedelta
import hashlib
import json
from pathlib import Path
import random
import sqlite3

EVENTS = 36
BOOKS = 8_000
CHECKPOINTS = (480, 600, 720, 840, 960, 1080)
SEED = 193817
ROOT = Path(__file__).resolve().parent
NAMES = ("North Beck", "Red Ledger", "Briar Works", "Far Shoal", "Cinder Hill", "Clay Exchange")


def events():
    """Event rates: cents/share for cash; numerator and denominator for units."""
    for i in range(EVENTS):
        yield (f"CA-{i + 101}", f"{NAMES[i % len(NAMES)]} {1 + i // len(NAMES)}",
               "cash" if i % 3 != 2 else "stock", (13 + 11 * i) % 73 + 9 if i % 3 != 2 else 1 + i % 3,
               1 if i % 3 != 2 else (4, 7, 10)[(i // 3) % 3],
               (date(2025, 1, 8) + timedelta(days=i * 8)).isoformat())


def rows(event, rng):
    """Relative event-time day and knowledge minute from end of record day.

    At exact tie, version sequence resolves. Rows are replacement balances, not deltas.
    Positive effective_day indicates a position not eligible at record day.
    """
    eid = event[0]
    for j in range(BOOKS):
        key = f"B{j + 1:05}"
        base = 100 if j == 0 else rng.randrange(0, 2400)
        yield (eid, key, 0, 0, 1, base)
        if j == 0:  # witnessed amendment, future-effective version and later arrival
            yield (eid, key, 0, 670, 2, 125)
            yield (eid, key, 1, 690, 3, 900)
            yield (eid, key, 0, 960, 4, 95)
        elif rng.random() < (0.045 + (int(eid[-1]) * 0.009)):
            m = rng.choice((320, 479, 480, 481, 500, 570, 720, 721, 880))
            q = max(0, base + rng.randrange(-225, 241))
            ed = rng.choices((0, 1), weights=(91, 9))[0]
            yield (eid, key, ed, m, 2, q)
            if rng.random() < .13:
                yield (eid, key, ed, m + rng.choice((0, 90)), 3, max(0, q + rng.randrange(-30, 45)))


def snapshot(versions, as_of):
    """Filter date before rank, then pick latest eligible known version."""
    eligible = [r for r in versions if r[2] <= 0 and r[3] <= as_of]
    return max(eligible, key=lambda r: (r[2], r[3], r[4]), default=None)


def entitlement(q, kind, rate, denominator):
    """Integer cents or whole shares. Remainders are not paid in this model."""
    numerator = q * rate
    return (numerator, 0) if kind == "cash" else divmod(numerator, denominator)


def open_db(out):
    conn = sqlite3.connect(out)
    conn.executescript('''
        DROP TABLE IF EXISTS event;
        DROP TABLE IF EXISTS position_version;
        CREATE TABLE event (
          event_id TEXT PRIMARY KEY, issuer TEXT NOT NULL, kind TEXT NOT NULL CHECK(kind IN ('cash','stock')),
          rate INTEGER NOT NULL CHECK(rate>0), denominator INTEGER NOT NULL CHECK(denominator>0), record_date TEXT NOT NULL
        );
        CREATE TABLE position_version(
          event_id TEXT NOT NULL REFERENCES event(event_id), book TEXT NOT NULL,
          effective_day INTEGER NOT NULL, known_minute INTEGER NOT NULL, seq INTEGER NOT NULL,
          quantity INTEGER NOT NULL CHECK(quantity>=0), PRIMARY KEY(event_id,book,seq)
        ) WITHOUT ROWID;
        PRAGMA foreign_keys = ON;
    ''')
    return conn


def build(db=None, sql_path=ROOT / "audit.sql"):
    rng = random.Random(SEED)
    output = dict(seed=SEED, aggregate=[], positions=0, source_hash="")
    digest = hashlib.sha256()
    for event in events():
        eid, issuer, kind, rate, den, event_date = event
        versions = {}
        if db:
            db.execute("INSERT INTO event VALUES (?,?,?,?,?,?)", event)
        for row in rows(event, rng):
            digest.update(("|".join(map(str, row)) + "\n").encode())
            versions.setdefault(row[1], []).append(row)
        batch = [r for v in versions.values() for r in v]
        output["positions"] += len(batch)
        if db:
            db.executemany("INSERT INTO position_version VALUES (?,?,?,?,?,?)", batch)
        snapshots = {}
        for as_of in CHECKPOINTS:
            evidence = []
            totals = Counter(base=0, revision=0, positive=0, negative=0, amended=0, remainderBase=0, remainderRevision=0,
                             excludedFuture=0, deferred=0)
            for key, ledger in versions.items():
                initial, final = snapshot(ledger, 480), snapshot(ledger, as_of)
                before, r0 = entitlement(initial[5], kind, rate, den)
                after, r1 = entitlement(final[5], kind, rate, den)
                delta = after - before
                totals.update(base=before, revision=after, positive=max(0, delta), negative=max(0, -delta),
                              amended=int(delta != 0), remainderBase=r0, remainderRevision=r1,
                              excludedFuture=int(any(r[2] > 0 and r[3] <= as_of for r in ledger)),
                              deferred=int(any(r[2] <= 0 and r[3] > as_of for r in ledger)))
                if delta or key == "B00001":
                    evidence.append(dict(book=key, q0=initial[5], q1=final[5], a0=before, a1=after, delta=delta, r0=r0, r1=r1,
                                         versions=[[r[2],r[3],r[4],r[5]] for r in ledger]))
            if db:
                measured = db.execute(sql_path.read_text(), {"id": eid, "as_of": as_of}).fetchone()
                fields = ("base", "revision", "positive", "negative", "amended", "remainderBase", "remainderRevision")
                expected = tuple(totals[k] for k in fields)
                if expected != measured:
                    raise ValueError(f"SQL mismatch {eid} @ {as_of}: {expected} != {measured}")
            sample = evidence[:1] + sorted(evidence[1:], key=lambda r: (-abs(r["delta"]), r["book"]))[:7]
            snapshots[as_of] = dict(**dict(totals), sample=sample)
        # Keep the original noon snapshot as the default view. Do not duplicate its witness data.
        noon = snapshots.pop(720)
        output["aggregate"].append(dict(id=eid, issuer=issuer, kind=kind, rate=rate, denominator=den, date=event_date,
                                       books=BOOKS, raw=len(batch), **noon, checkpoints=snapshots))
    output["source_hash"] = digest.hexdigest()
    if db:
        db.commit()
    return output


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", type=Path, help="Optional destination for the full synthetic SQLite database")
    parser.add_argument("--out", type=Path, default=ROOT / "evidence.js", help="Compact browser data module")
    args = parser.parse_args()
    conn = open_db(args.db) if args.db else None
    try:
        result = build(conn)
    finally:
        if conn:
            conn.close()
    args.out.write_text("window.RECORD_DATE_EVIDENCE=" + json.dumps(result, separators=(",", ":")) + ";\n")
    print(f'{result["positions"]:,} records, {EVENTS} events, SHA-256 {result["source_hash"]}')


if __name__ == "__main__":
    main()
