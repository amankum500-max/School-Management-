from datetime import date


class InstallmentManager:
    def __init__(self, db_module):
        self.db = db_module

    def _conn(self):
        return self.db.get_conn()

    def _ay(self):
        if hasattr(self.db, "get_current_academic_year"):
            return self.db.get_current_academic_year()
        today = date.today()
        return f"{today.year}-{today.year + 1}" if today.month >= 4 else f"{today.year - 1}-{today.year}"

    def ensure_tables(self):
        conn = self._conn(); cur = conn.cursor()
        try:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS fee_installments (
                    id SERIAL PRIMARY KEY,
                    student_id INTEGER REFERENCES students(id) ON DELETE CASCADE,
                    academic_year VARCHAR(20) NOT NULL,
                    installment_no INTEGER NOT NULL,
                    due_date DATE NOT NULL,
                    amount NUMERIC(12,2) NOT NULL,
                    paid_amount NUMERIC(12,2) DEFAULT 0,
                    status VARCHAR(20) DEFAULT 'pending',
                    paid_at TIMESTAMP
                );
            """)
            conn.commit()
        except Exception:
            conn.rollback(); raise
        finally:
            cur.close(); conn.close()

    def create_plan(self, student_id, installments, academic_year=None):
        ay = academic_year or self._ay()
        conn = self._conn(); cur = conn.cursor()
        created_ids = []
        try:
            for idx, item in enumerate(installments, start=1):
                cur.execute(
                    """INSERT INTO fee_installments
                       (student_id, academic_year, installment_no, due_date, amount, paid_amount, status)
                       VALUES (%s, %s, %s, %s, %s, 0, 'pending')
                       RETURNING id;""",
                    (int(student_id), ay, int(item.get("installment_no", idx)), item["due_date"], float(item["amount"]))
                )
                created_ids.append(cur.fetchone()[0])
            conn.commit(); return created_ids
        except Exception:
            conn.rollback(); raise
        finally:
            cur.close(); conn.close()

    def get_plans(self, student_id=None, academic_year=None):
        ay = academic_year or self._ay()
        conn = self._conn(); cur = conn.cursor()
        try:
            q = """SELECT id, student_id, academic_year, installment_no, due_date,
                          amount, paid_amount, status, paid_at
                   FROM fee_installments WHERE academic_year=%s"""
            params = [ay]
            if student_id:
                q += " AND student_id=%s"; params.append(int(student_id))
            q += " ORDER BY installment_no, due_date;"
            cur.execute(q, tuple(params))
            keys = ["id", "student_id", "academic_year", "installment_no", "due_date", "amount", "paid_amount", "status", "paid_at"]
            out = []
            for r in cur.fetchall():
                d = dict(zip(keys, r))
                d["amount"] = float(d["amount"] or 0)
                d["paid_amount"] = float(d["paid_amount"] or 0)
                out.append(d)
            return out
        finally:
            cur.close(); conn.close()

    def pay_installment(self, installment_id, amount=None, mode="cash", receipt_no=None):
        conn = self._conn(); cur = conn.cursor()
        try:
            cur.execute("SELECT student_id, amount, paid_amount FROM fee_installments WHERE id=%s FOR UPDATE;", (int(installment_id),))
            row = cur.fetchone()
            if not row:
                raise ValueError("Installment nahi mili")
            student_id, total_amt, paid_amt = row
            total_amt, paid_amt = float(total_amt or 0), float(paid_amt or 0)
            due_amt = max(round(total_amt - paid_amt, 2), 0.0)
            pay_amt = float(amount) if amount is not None else due_amt
            if pay_amt <= 0:
                raise ValueError("Amount 0 se zyada hona chahiye")
            new_paid = round(paid_amt + pay_amt, 2)
            new_status = "paid" if new_paid >= total_amt else "partial"
            cur.execute("UPDATE fee_installments SET paid_amount=%s, status=%s, paid_at=NOW() WHERE id=%s;", (new_paid, new_status, int(installment_id)))
            cur.execute(
                """INSERT INTO fee_payments (student_id, month, fee_type, amount, mode, receipt_no, remarks)
                   VALUES (%s, %s, 'installment', %s, %s, %s, %s);""",
                (student_id, date.today().strftime("%Y-%m"), pay_amt, mode, receipt_no or f"INST-{installment_id}", f"Installment #{installment_id}")
            )
            conn.commit()
            return {"installment_id": int(installment_id), "paid_amount": new_paid, "status": new_status}
        except Exception:
            conn.rollback(); raise
        finally:
            cur.close(); conn.close()
