class InventoryIssueManager:
    def __init__(self, db_module):
        self.db = db_module

    def _conn(self):
        return self.db.get_conn()

    def ensure_tables(self):
        conn = self._conn(); cur = conn.cursor()
        try:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS inventory_issues (
                    id SERIAL PRIMARY KEY,
                    item_id INTEGER REFERENCES inventory_items(id) ON DELETE CASCADE,
                    borrower_type VARCHAR(20) NOT NULL,
                    borrower_id INTEGER NOT NULL,
                    qty_issued INTEGER NOT NULL,
                    qty_returned INTEGER,
                    return_condition VARCHAR(30),
                    due_date DATE,
                    note TEXT,
                    status VARCHAR(20) DEFAULT 'issued',
                    issued_at TIMESTAMP DEFAULT NOW(),
                    returned_at TIMESTAMP
                );
            """)
            conn.commit()
        except Exception:
            conn.rollback(); raise
        finally:
            cur.close(); conn.close()

    def issue_item(self, item_id, borrower_type, borrower_id, qty, due_date=None, note=""):
        qty = int(qty)
        if qty <= 0:
            raise ValueError("Quantity 0 se zyada honi chahiye")
        conn = self._conn(); cur = conn.cursor()
        try:
            cur.execute("SELECT available_qty FROM inventory_items WHERE id=%s FOR UPDATE;", (int(item_id),))
            row = cur.fetchone()
            if not row or (row[0] or 0) < qty:
                raise ValueError("Inventory me itna available stock nahi hai")
            cur.execute("UPDATE inventory_items SET available_qty = available_qty - %s, updated_at=NOW() WHERE id=%s;", (qty, int(item_id)))
            cur.execute(
                """INSERT INTO inventory_issues (item_id, borrower_type, borrower_id, qty_issued, due_date, note, status)
                   VALUES (%s, %s, %s, %s, %s, %s, 'issued') RETURNING id;""",
                (int(item_id), borrower_type, int(borrower_id), qty, due_date or None, note or None)
            )
            iid = cur.fetchone()[0]; conn.commit(); return iid
        except Exception:
            conn.rollback(); raise
        finally:
            cur.close(); conn.close()

    def return_item(self, issue_id, returned_qty=None, condition="good"):
        conn = self._conn(); cur = conn.cursor()
        try:
            cur.execute("SELECT item_id, qty_issued, status FROM inventory_issues WHERE id=%s;", (int(issue_id),))
            row = cur.fetchone()
            if not row or row[2] != "issued":
                return False
            item_id, qty_issued, _ = row
            ret_q = int(returned_qty) if returned_qty is not None else int(qty_issued)
            cur.execute(
                "UPDATE inventory_issues SET qty_returned=%s, return_condition=%s, returned_at=NOW(), status='returned' WHERE id=%s;",
                (ret_q, condition, int(issue_id))
            )
            if condition != "damaged":
                cur.execute(
                    "UPDATE inventory_items SET available_qty = LEAST(quantity, available_qty + %s), updated_at=NOW() WHERE id=%s;",
                    (ret_q, item_id)
                )
            conn.commit(); return True
        except Exception:
            conn.rollback(); raise
        finally:
            cur.close(); conn.close()

    def get_active_issues(self):
        conn = self._conn(); cur = conn.cursor()
        try:
            cur.execute(
                """SELECT ii.id, ii.item_id, inv.name, ii.borrower_type, ii.borrower_id,
                          ii.qty_issued, ii.due_date, ii.issued_at, ii.note
                   FROM inventory_issues ii
                   JOIN inventory_items inv ON inv.id = ii.item_id
                   WHERE ii.status='issued'
                   ORDER BY ii.issued_at DESC;"""
            )
            keys = ["id", "item_id", "item_name", "borrower_type", "borrower_id", "qty_issued", "due_date", "issued_at", "note"]
            return [dict(zip(keys, r)) for r in cur.fetchall()]
        finally:
            cur.close(); conn.close()
