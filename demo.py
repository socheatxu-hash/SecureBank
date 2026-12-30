"""Optional local smoke demo; no non-local targets or real payment methods."""
import json
from urllib.request import Request,urlopen
from urllib.error import HTTPError
BASE="http://127.0.0.1:8811"
def request(path,body=None,token=None):
    headers={"Content-Type":"application/json"}
    if token: headers["Authorization"]="Bearer "+token
    req=Request(BASE+path, data=json.dumps(body).encode() if body is not None else None, headers=headers)
    with urlopen(req,timeout=10) as r: return json.load(r)
def main():
    login=request("/api/auth/login",{"username":"Sok Dara","password":"Dara@2027"})
    token=login["token"]
    print("Opening account:",request("/api/accounts/me",token=token)["balance_riel"],"riel")
    review=request("/api/transfers/create",{"recipient":"900000102","riel":200000},token)
    print("Review:",review)
    if input("Confirm this fictional transfer? [y/N] ").lower()!="y": return
    print(request("/api/transfers/confirm",{"id":review["id"],"pin":"6274"},token))
    if input("Reserve 80,000 KHR for virtual ATM? [y/N] ").lower()=="y":
        voucher=request("/api/withdrawals/create",{"riel":80000,"pin":"6274"},token)
        print("Redeem at",BASE,"with kiosk key training-kiosk-only and voucher:",voucher["code"])
        print("Reference for cancellation:",voucher["id"])
    print("Closing available riel:",request("/api/accounts/me",token=token)["balance_riel"])
    request("/api/auth/logout",{},token)
if __name__=="__main__": main()
