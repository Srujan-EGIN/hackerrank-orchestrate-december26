"""Read-only evidence tools. Keep dated observations separate from decisions."""
import csv
import re
import sqlite3
from contextlib import closing
from datetime import date
from pathlib import Path


DATA = Path(__file__).resolve().parents[1] / "dataset"
TABLES = ("case_scopes", "ads", "delivery_report", "ad_limits",
          "outcome_reports", "secondary_reports", "ab_tests", "video_segment_metrics")


class EvidenceStore:
    def __init__(self, root=DATA):
        self.root = Path(root).resolve()
        self.requests = {}
        for name in ("marketing_requests", "sample_marketing_requests"):
            with (self.root / f"{name}.csv").open(encoding="utf-8-sig", newline="") as file:
                for row in csv.DictReader(file):
                    date.fromisoformat(row["as_of"])
                    if row["case_id"] in self.requests:
                        raise ValueError("Duplicate case ID")
                    self.requests[row["case_id"]] = row
        self.briefs = {}
        for path in (self.root / "campaign_briefs").glob("*.md"):
            body = path.read_text(encoding="utf-8-sig")
            campaign = re.search(r"campaign_\d+", body).group()
            if campaign in self.briefs:
                raise ValueError(f"Duplicate brief for {campaign}")
            self.briefs[campaign] = body

        # Index local copies so no writes or indexes touch the kickoff files.
        self.db = sqlite3.connect(":memory:")
        self.db.row_factory = sqlite3.Row
        for table in TABLES:
            uri = (self.root / f"{table}.sqlite").as_uri() + "?mode=ro"
            with closing(sqlite3.connect(uri, uri=True)) as source:
                rows = source.execute(f"SELECT * FROM {table}")
                columns = ", ".join(col[0] for col in rows.description)
                self.db.execute(f"CREATE TABLE {table} ({columns})")
                marks = ",".join("?" for _ in rows.description)
                self.db.executemany(f"INSERT INTO {table} VALUES ({marks})", rows)
        for table, column in zip(TABLES, ("case_id", "ad_id", "scope_id", "scope_id",
                                          "delivery_id", "delivery_id", "delivery_id", "delivery_id")):
            self.db.execute(f"CREATE INDEX idx_{table} ON {table} ({column})")
        self.db.commit()
        self.db.execute("PRAGMA query_only=ON")

    def close(self):
        self.db.close()

    def _rows(self, sql, *args):
        return [dict(row) for row in self.db.execute(sql, args)]

    def retrieve(self, case_id, *, peers=False):
        request = self.requests[case_id].copy()
        cutoff, campaign = request["as_of"], request["campaign_id"]
        scopes = self._rows("SELECT * FROM case_scopes WHERE case_id=?", case_id)
        if peers:
            scopes.extend(self._rows("""
                SELECT DISTINCT s.* FROM case_scopes s JOIN delivery_report d USING(scope_id)
                JOIN ads a USING(ad_id) WHERE s.case_id IS NULL AND a.ad_source='peer'
                AND a.campaign_id=? AND d.delivery_date<=?""", campaign, cutoff))
        for scope in scopes:
            peer = scope["case_id"] is None
            scope["fundable_scope"] = not peer and scope["eligible"] == 1
            sid = scope["scope_id"]
            scope["limits"] = self._rows("""
                SELECT * FROM ad_limits WHERE scope_id=? AND reported_on<=?
                AND effective_on<=? ORDER BY effective_on, reported_on, limit_id""",
                sid, cutoff, cutoff)
            scope["deliveries"] = self._rows("""
                SELECT d.*, a.ad_source, a.brand, a.ad_copy, a.cta, a.media_path
                FROM delivery_report d JOIN ads a USING(ad_id)
                WHERE d.scope_id=? AND d.delivery_date<=? AND a.campaign_id=?
                AND a.ad_source=? ORDER BY delivery_date, delivery_id""",
                sid, cutoff, campaign, "peer" if peer else "campaign")
            for delivery in scope["deliveries"]:
                delivery["media"] = (delivery.pop("media_path") or "").splitlines()
                for table in TABLES[4:]:
                    delivery[table] = self._rows(
                        f"SELECT * FROM {table} WHERE delivery_id=? AND reported_on<=? "
                        "ORDER BY reported_on, rowid", delivery["delivery_id"], cutoff)
        return {"request": request, "brief": self.briefs[campaign], "scopes": scopes}
