import json
import sqlite3
import unittest
from pathlib import Path

import build

HERE = Path(__file__).resolve().parent


class RecordDateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.conn = build.open_db(":memory:")
        cls.data = build.build(cls.conn)

    @classmethod
    def tearDownClass(cls):
        cls.conn.close()

    def test_inclusive_cutoff(self):
        self.assertEqual(build.snapshot([("CA", "B", 0, 480, 1, 17), ("CA","B",0,481,2,18)],480)[5],17)

    def test_future_effective_is_not_eligible(self):
        self.assertIsNone(build.snapshot([("CA","B",1,100,1,800)],720))

    def test_latest_effective_date_precedes_knowledge_time(self):
        self.assertEqual(build.snapshot([("CA","B",0,410,1,50),("CA","B",-1,500,2,400)],720)[5],50)

    def test_sequence_breaks_knowledge_tie(self):
        low=("CA","B",0,600,1,5)
        high=("CA","B",0,600,2,7)
        self.assertEqual(build.snapshot([high,low],720),high)

    def test_integer_cents_and_per_book_floor(self):
        self.assertEqual(build.entitlement(125,"cash",22,1),(2750,0))
        self.assertEqual(build.entitlement(125,"stock",3,4),(93,3))
        self.assertEqual(sum(build.entitlement(1,"stock",3,4)[0] for _ in range(2)),0)
        self.assertEqual(build.entitlement(2,"stock",3,4),(1,2))

    def test_sql_parity_all_events(self):
        self.assertEqual(self.conn.execute("SELECT count(*) FROM event").fetchone()[0],36)
        query=(HERE / "audit.sql").read_text()
        for e in self.data["aggregate"]:
            self.assertEqual(self.conn.execute(query,{"id":e["id"], "as_of":720}).fetchone(),
              tuple(e[k] for k in ("base","revision","positive","negative","amended","remainderBase","remainderRevision")))

    def test_scale_and_source_hash(self):
        self.assertEqual(self.conn.execute("SELECT count(*) FROM position_version").fetchone()[0],self.data["positions"])
        self.assertGreaterEqual(self.data["positions"],250_000)
        self.assertEqual(len(self.data["source_hash"]),64)

    def test_net_and_gross(self):
        for e in self.data["aggregate"]:
            self.assertEqual(e["revision"]-e["base"],e["positive"]-e["negative"])
            self.assertGreaterEqual(e["positive"]+e["negative"],abs(e["revision"]-e["base"]))
            self.assertGreaterEqual(e["amended"],len(e["sample"]))

    def test_shipped_evidence_matches_fresh_build(self):
        js=(HERE/"evidence.js").read_text()
        self.assertEqual(json.loads(js.rstrip().removeprefix("window.RECORD_DATE_EVIDENCE=").removesuffix(";")),json.loads(json.dumps(self.data)))

    def test_checkpoint_baseline_and_late_arrival(self):
        cash = self.data["aggregate"][0]
        first = cash["checkpoints"][480]
        self.assertEqual((first["revision"], first["positive"], first["negative"], first["amended"]),
                         (cash["base"], 0, 0, 0))
        self.assertEqual(cash["checkpoints"][960]["sample"][0]["q1"],95)
        self.assertEqual(cash["checkpoints"][960]["sample"][0]["delta"],-110)
        self.assertGreater(cash["deferred"], cash["checkpoints"][960]["deferred"])

    def test_cash_and_stock_witness_cases(self):
        cash,_,stock=self.data["aggregate"][:3]
        self.assertEqual((cash["sample"][0]["q0"],cash["sample"][0]["q1"],cash["sample"][0]["delta"]),(100,125,550))
        self.assertEqual((stock["sample"][0]["a0"],stock["sample"][0]["a1"],stock["sample"][0]["r1"]),(75,93,3))


if __name__ == "__main__":
    unittest.main()
