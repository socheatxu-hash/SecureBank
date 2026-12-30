import json
import os
import tempfile
import unittest
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from fastapi.testclient import TestClient
from backend.db import Database
from backend.main import create_app
from fixtures.reconcile import reconcile

class BankTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.pg_url=os.getenv("TEST_DATABASE_URL")
        if self.pg_url:
            import psycopg
            from psycopg import sql
            from psycopg.conninfo import make_conninfo
            self.schema="test_"+uuid.uuid4().hex
            with psycopg.connect(self.pg_url,autocommit=True) as conn:
                conn.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(self.schema)))
            self.db=Database(make_conninfo(self.pg_url, options="-csearch_path="+self.schema))
        else:
            self.db=Database("sqlite:///"+str(Path(self.temp.name)/"test.sqlite"))
        self.client=TestClient(create_app(self.db,"test-kiosk"))
        self.client.__enter__()
        self.alice=self.login("Sok Dara","Dara@2027")
        self.bob=self.login("Chan Sophea","Sophea@2027")
    def tearDown(self):
        self.client.__exit__(None,None,None)
        if self.pg_url:
            import psycopg
            from psycopg import sql
            with psycopg.connect(self.pg_url,autocommit=True) as conn:
                conn.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(self.schema)))
        self.temp.cleanup()
    def login(self,user,password):
        r=self.client.post("/api/auth/login",json={"username":user,"password":password})
        self.assertEqual(r.status_code,200)
        return {"Authorization":"Bearer "+r.json()["token"]}
    def post(self,path,body,headers=None):
        return self.client.post(path,json=body,headers=headers or {})
    def review(self,riel=200000):
        r=self.post("/api/transfers/create",{"recipient":"900000102","riel":riel},self.alice)
        self.assertEqual(r.status_code,200)
        return r.json()["id"]
    def confirm(self,id,headers=None):
        return self.post("/api/transfers/confirm",{"id":id,"pin":"6274"},headers or self.alice)
    def balance(self,headers):
        return self.client.get("/api/accounts/me",headers=headers).json()["balance_riel"]
    def conserved(self):
        with self.db.transaction() as tx:
            sums=tx.all("SELECT event_id,SUM(delta) AS total FROM ledger GROUP BY event_id")
            self.assertTrue(all(r["total"]==0 for r in sums))
            self.assertEqual(tx.one("SELECT SUM(delta) AS total FROM ledger")["total"],0)
    def test_login_required_and_bad_password(self):
        self.assertEqual(self.client.get("/api/accounts/me").status_code,401)
        self.assertEqual(self.post("/api/auth/login",{"username":"Sok Dara","password":"wrong"}).status_code,401)
    def test_transfer_and_replay(self):
        id=self.review()
        self.assertEqual(self.confirm(id).status_code,200)
        self.assertEqual(self.confirm(id).status_code,200)
        self.assertEqual(self.balance(self.alice),3800000)
        self.assertEqual(self.balance(self.bob),600000)
        self.conserved()
    def test_read_only_review_match(self):
        id=self.review()
        r=self.post("/api/training/review-check",{"id":id,"recipient":"900000102","riel":200000},self.alice)
        self.assertEqual(r.status_code,200)
        self.assertEqual(r.json(),{"matches":True,"result":"REVIEW_MATCH","settled":False})
        self.assertEqual(self.balance(self.alice),4000000)
        self.assertEqual(self.balance(self.bob),400000)
        self.conserved()
    def test_read_only_review_mismatch(self):
        id=self.review()
        for recipient,riel in [("900000103",200000),("900000102",200001)]:
            r=self.post("/api/training/review-check",{"id":id,"recipient":recipient,"riel":riel},self.alice)
            self.assertEqual(r.status_code,200)
            self.assertEqual(r.json(),{"matches":False,"result":"REVIEW_MISMATCH_REJECTED","settled":False})
        self.assertEqual(self.balance(self.alice),4000000)
        self.assertEqual(self.balance(self.bob),400000)
        self.conserved()
    def test_read_only_review_ownership(self):
        id=self.review()
        body={"id":id,"recipient":"900000102","riel":200000}
        self.assertEqual(self.post("/api/training/review-check",body,self.bob).status_code,404)
        self.assertEqual(self.post("/api/training/review-check",body).status_code,401)
        self.assertEqual(self.confirm(id).status_code,200)
        self.assertEqual(self.post("/api/training/review-check",body,self.alice).status_code,409)
    def test_bound_review(self):
        id=self.review()
        r=self.post("/api/transfers/confirm",{"id":id,"pin":"6274","riel":1},self.alice)
        self.assertEqual(r.status_code,422)
        self.assertEqual(self.balance(self.alice),4000000)
    def test_ownership_and_pin(self):
        id=self.review()
        self.assertEqual(self.confirm(id,self.bob).status_code,404)
        self.assertEqual(self.post("/api/transfers/confirm",{"id":id,"pin":"0000"},self.alice).status_code,403)
        self.assertEqual(self.balance(self.alice),4000000)
    def test_account_profile_and_review_name(self):
        profile=self.client.get("/api/accounts/me",headers=self.alice).json()
        self.assertEqual(profile["account_name"],"Sok Dara")
        self.assertEqual(profile["account_id"],"900000101")
        self.assertEqual(profile["balance_riel"],4000000)
        response=self.post("/api/transfers/create",{"recipient":"900000102","riel":20000},self.alice)
        self.assertEqual(response.json()["recipient_name"],"Chan Sophea")
        self.assertEqual(response.json()["riel"],20000)
        self.assertEqual(self.balance(self.alice),4000000)
    def test_four_digit_pin_validation(self):
        id=self.review()
        for pin in ("123", "12345", "12a4"):
            self.assertEqual(self.post("/api/transfers/confirm",{"id":id,"pin":pin},self.alice).status_code,422)
        self.assertEqual(self.balance(self.alice),4000000)
    def test_pin_lock_persists_across_session_and_operation(self):
        id=self.review()
        for _ in range(4):
            self.assertEqual(self.post("/api/transfers/confirm",{"id":id,"pin":"0000"},self.alice).status_code,403)
        self.assertEqual(self.post("/api/transfers/confirm",{"id":id,"pin":"0000"},self.alice).status_code,429)
        fresh=self.login("Sok Dara","Dara@2027")
        self.assertEqual(self.confirm(id,fresh).status_code,429)
        self.assertEqual(self.post("/api/withdrawals/create",{"riel":10000,"pin":"6274"},fresh).status_code,429)
        self.assertEqual(self.balance(self.alice),4000000)
        self.assertEqual(self.balance(self.bob),400000)
        self.conserved()
        with self.db.transaction(write=True) as tx:
            tx.execute("UPDATE pin_attempts SET locked_until=1 WHERE account_id=?",("900000101",))
        self.assertEqual(self.confirm(id,fresh).status_code,200)
    def test_invalid_amounts(self):
        for amount in (0,-1,4000001,1.5,"500",True):
            r=self.post("/api/transfers/create",{"recipient":"900000102","riel":amount},self.alice)
            self.assertIn(r.status_code,(400,422))
    def test_legacy_currency_field_rejected(self):
        r=self.post("/api/transfers/create",{"recipient":"900000102","cents":5000},self.alice)
        self.assertEqual(r.status_code,422)
        self.assertEqual(self.balance(self.alice),4000000)
    def test_concurrent_settlement(self):
        ids=[self.review(2800000),self.review(2800000)]
        with ThreadPoolExecutor(max_workers=2) as pool:
            codes=list(pool.map(lambda id:self.confirm(id).status_code,ids))
        self.assertEqual(sorted(codes),[200,409])
        self.assertEqual(self.balance(self.alice),1200000)
        self.conserved()
    def test_duplicate_confirm_concurrent(self):
        id=self.review()
        with ThreadPoolExecutor(max_workers=2) as pool:
            codes=list(pool.map(lambda _:self.confirm(id).status_code,range(2)))
        self.assertEqual(codes,[200,200])
        self.assertEqual(self.balance(self.alice),3800000)
        self.conserved()
    def test_expired_review(self):
        id=self.review()
        with self.db.transaction(write=True) as tx:
            tx.execute("UPDATE transfers SET expires=0 WHERE id=?",(id,))
        self.assertEqual(self.confirm(id).status_code,409)
    def reserve(self):
        r=self.post("/api/withdrawals/create",{"riel":400000,"pin":"6274"},self.alice)
        self.assertEqual(r.status_code,200)
        return r.json()
    def test_atm_one_use_and_auth(self):
        v=self.reserve()
        self.assertEqual(self.balance(self.alice),3600000)
        self.assertEqual(self.post("/api/atm/redeem",{"code":v["code"]}).status_code,403)
        kiosk={"X-ATM-Key":"test-kiosk"}
        receipt=self.post("/api/atm/redeem",{"code":v["code"]},kiosk)
        self.assertEqual(receipt.status_code,200)
        self.assertEqual(receipt.json()["training_riel"],400000)
        self.assertEqual(self.post("/api/atm/redeem",{"code":v["code"]},kiosk).status_code,409)
        self.conserved()
    def test_cancel_expired_voucher(self):
        v=self.reserve()
        with self.db.transaction(write=True) as tx:
            tx.execute("UPDATE withdrawals SET expires=0 WHERE id=?",(v["id"],))
        self.assertEqual(self.post("/api/atm/redeem",{"code":v["code"]},{"X-ATM-Key":"test-kiosk"}).status_code,409)
        self.assertEqual(self.post("/api/withdrawals/cancel",{"id":v["id"],"pin":"6274"},self.alice).status_code,200)
        self.assertEqual(self.balance(self.alice),4000000)
        self.conserved()
    def test_rollback(self):
        from backend.bank import post
        with self.assertRaises(RuntimeError):
            with self.db.transaction(write=True) as tx:
                post(tx,"rollback","TEST",{"900000101":-500,"900000102":500})
                raise RuntimeError("simulated internal failure")
        self.assertEqual(self.balance(self.alice),4000000)
        self.conserved()
    def test_fixture_is_separate(self):
        r=self.client.get("/api/evidence",headers=self.alice)
        self.assertEqual(r.status_code,200)
        report=reconcile(r.json())
        self.assertEqual(report["warnings"],[{"reference":"T-701","imbalance_riel":2000000}])
        self.assertTrue(report["snapshot_matches"])
        self.assertEqual(self.balance(self.alice),4000000)
        self.conserved()

if __name__=="__main__": unittest.main()
