"""Secure, server-owned transaction state. All values are whole simulated Khmer riel (KHR)."""
import time
import uuid
from .security import hash_secret, verify_secret, token, fingerprint

class BankError(Exception):
    def __init__(self, message, status=400):
        self.message, self.status = message, status

def now(): return int(time.time())
def uid(): return uuid.uuid4().hex

def balance(tx, pocket):
    return int(tx.one("SELECT COALESCE(SUM(delta),0) AS total FROM ledger WHERE pocket=?", (pocket,))["total"])

def post(tx, event, kind, entries):
    if len(entries) < 2 or sum(entries.values()) != 0 or any(not x for x in entries.values()):
        raise BankError("Unbalanced ledger event", 500)
    for pocket, delta in entries.items():
        tx.execute("INSERT INTO ledger VALUES (?,?,?,?,?)", (event,pocket,delta,kind,now()))

def audit(tx, event, actor, object_id):
    tx.execute("INSERT INTO audit VALUES (?,?,?,?,?)", (uid(),event,actor,object_id,now()))

def require_amount(riel):
    if type(riel) is not int or not 1 <= riel <= 4000000:
        raise BankError("Amount must be 1–4000000 simulated KHR")

def seed(db):
    db.initialize()
    with db.transaction(write=True) as tx:
        for account, user, password, pin, riel in [
            ("900000101","Sok Dara","Dara@2027","6274",4000000),
            ("900000102","Chan Sophea","Sophea@2027","3816",400000),
            ("900000103","Lim Vicheka","Vicheka@2027","9052",1000000),
        ]:
            if tx.one("SELECT id FROM accounts WHERE id=?", (account,)):
                continue
            tx.execute("INSERT INTO accounts VALUES (?,?,?,?)",(account,user,hash_secret(password),hash_secret(pin)))
            post(tx,"seed-"+account,"OPENING",{account:riel,"TRAINING_ISSUANCE":-riel})

class Bank:
    def __init__(self, db): self.db = db

    def login(self, username, password):
        with self.db.transaction(write=True) as tx:
            row=tx.one("SELECT * FROM accounts WHERE username=?", (username,))
            if not row or not verify_secret(password,row["password_hash"]):
                raise BankError("Invalid credentials",401)
            raw=token()
            tx.execute("INSERT INTO sessions VALUES (?,?,?)",(fingerprint(raw),row["id"],now()+3600))
            audit(tx,"LOGIN",row["id"],"-")
            return {"token":raw,"account_id":row["id"],"account_name":row["username"]}

    def authenticate(self, raw):
        with self.db.transaction() as tx:
            r=tx.one("SELECT account_id,expires FROM sessions WHERE token_hash=?",(fingerprint(raw),))
            if not r or r["expires"] <= now(): raise BankError("Session expired or invalid",401)
            return r["account_id"]

    def logout(self, raw):
        with self.db.transaction(write=True) as tx:
            tx.execute("DELETE FROM sessions WHERE token_hash=?",(fingerprint(raw),))

    def account(self, account):
        with self.db.transaction() as tx:
            rows=tx.all("SELECT event_id,delta,kind,created FROM ledger WHERE pocket=? ORDER BY created DESC,event_id DESC",(account,))
            name=tx.one("SELECT username FROM accounts WHERE id=?",(account,))["username"]
            return {"account_id":account,"account_name":name,"balance_riel":balance(tx,account),"history":[dict(r) for r in rows]}

    def pin(self, account, pin):
        """Persist per-account failed attempts independently of financial rollback."""
        error = None
        with self.db.transaction(write=True) as tx:
            attempt=tx.one("SELECT failures,locked_until FROM pin_attempts WHERE account_id=?",(account,))
            current=now()
            if attempt and attempt["locked_until"]>current:
                error=BankError("Confirmation temporarily locked",429)
            else:
                failures=attempt["failures"] if attempt and not attempt["locked_until"] else 0
                row=tx.one("SELECT pin_hash FROM accounts WHERE id=?",(account,))
                if not row:
                    error=BankError("Invalid confirmation PIN",403)
                elif verify_secret(pin,row["pin_hash"]):
                    tx.execute("DELETE FROM pin_attempts WHERE account_id=?",(account,))
                else:
                    failures+=1
                    locked_until=current+900 if failures>=5 else 0
                    tx.execute("INSERT INTO pin_attempts VALUES (?,?,?) ON CONFLICT(account_id) DO UPDATE SET failures=excluded.failures,locked_until=excluded.locked_until",
                               (account,failures,locked_until))
                    audit(tx,"PIN_LOCKED" if locked_until else "PIN_FAILED",account,"-")
                    error=BankError("Confirmation temporarily locked",429) if locked_until else BankError("Invalid confirmation PIN",403)
        if error:
            raise error

    def review(self, sender, recipient, riel):
        require_amount(riel)
        with self.db.transaction(write=True) as tx:
            recipient_row=tx.one("SELECT username FROM accounts WHERE id=?",(recipient,))
            if sender==recipient or not recipient_row:
                raise BankError("Invalid recipient")
            if balance(tx,sender)<riel: raise BankError("Insufficient training funds",409)
            transfer=uid()
            tx.execute("INSERT INTO transfers VALUES (?,?,?,?,?,?)",(transfer,sender,recipient,riel,"REVIEW",now()+300))
            audit(tx,"TRANSFER_REVIEW",sender,transfer)
            return {"id":transfer,"sender":sender,"recipient":recipient,"riel":riel,"recipient_name":recipient_row["username"],"state":"REVIEW"}

    def check_review(self, sender, transfer, recipient, riel):
        """Read-only training comparison: never authorizes, debits or credits."""
        require_amount(riel)
        with self.db.transaction() as tx:
            r=tx.one("SELECT * FROM transfers WHERE id=? AND sender=?",(transfer,sender))
            if not r: raise BankError("Transfer not found",404)
            if r["state"]!="REVIEW" or r["expires"]<=now():
                raise BankError("Review is not active",409)
            matched = r["recipient"] == recipient and r["riel"] == riel
            return {"matches":matched,
                    "result":"REVIEW_MATCH" if matched else "REVIEW_MISMATCH_REJECTED",
                    "settled":False}

    def confirm(self, sender, transfer, pin):
        with self.db.transaction() as tx:
            if not tx.one("SELECT id FROM transfers WHERE id=? AND sender=?",(transfer,sender)):
                raise BankError("Transfer not found",404)
        self.pin(sender,pin)
        with self.db.transaction(write=True) as tx:
            r=tx.one("SELECT * FROM transfers WHERE id=? AND sender=?",(transfer,sender))
            if not r: raise BankError("Transfer not found",404)
            if r["state"]=="SETTLED": return {"id":transfer,"state":"SETTLED"}
            if r["expires"]<=now(): raise BankError("Review expired",409)
            if balance(tx,sender)<r["riel"]: raise BankError("Insufficient training funds",409)
            post(tx,transfer,"TRANSFER",{sender:-r["riel"],r["recipient"]:r["riel"]})
            tx.execute("UPDATE transfers SET state='SETTLED' WHERE id=?",(transfer,))
            audit(tx,"TRANSFER_SETTLED",sender,transfer)
            return {"id":transfer,"state":"SETTLED"}

    def reserve(self, account, riel, pin):
        require_amount(riel)
        self.pin(account,pin)
        with self.db.transaction(write=True) as tx:
            if balance(tx,account)<riel: raise BankError("Insufficient training funds",409)
            w=uid(); code=token()
            post(tx,w,"ATM_RESERVE",{account:-riel,"ATM_ESCROW":riel})
            tx.execute("INSERT INTO withdrawals VALUES (?,?,?,?,?,?)",(w,account,riel,fingerprint(code),"RESERVED",now()+600))
            audit(tx,"ATM_RESERVED",account,w)
            return {"id":w,"code":code,"riel":riel,"expires_in":600}

    def cancel(self, account, withdrawal, pin):
        self.pin(account,pin)
        with self.db.transaction(write=True) as tx:
            r=tx.one("SELECT * FROM withdrawals WHERE id=? AND account_id=?",(withdrawal,account))
            if not r: raise BankError("Withdrawal not found",404)
            if r["state"]!="RESERVED": raise BankError("Withdrawal is not reserved",409)
            post(tx,withdrawal+"-cancel","ATM_CANCEL",{"ATM_ESCROW":-r["riel"],account:r["riel"]})
            tx.execute("UPDATE withdrawals SET state='CANCELLED' WHERE id=?",(withdrawal,))
            audit(tx,"ATM_CANCELLED",account,withdrawal)
            return {"state":"CANCELLED"}

    def redeem(self, code):
        with self.db.transaction(write=True) as tx:
            r=tx.one("SELECT * FROM withdrawals WHERE code_hash=?",(fingerprint(code),))
            if not r: raise BankError("Voucher not found",404)
            if r["state"]!="RESERVED" or r["expires"]<=now(): raise BankError("Voucher not redeemable",409)
            post(tx,r["id"]+"-dispense","ATM_DISPENSE",{"ATM_ESCROW":-r["riel"],"ATM_DISPENSED":r["riel"]})
            tx.execute("UPDATE withdrawals SET state='DISPENSED' WHERE id=?",(r["id"],))
            audit(tx,"ATM_DISPENSED","VIRTUAL_KIOSK",r["id"])
            return {"state":"DISPENSED","training_riel":r["riel"],"receipt":r["id"]}
