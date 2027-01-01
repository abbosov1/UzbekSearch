"""Paired native ranking on pinned public catalog and existing local build."""
from collections import Counter
from hashlib import sha1, sha256
import json
from pathlib import Path
import re
import subprocess
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parent
BASE="91072e5cec45768cb643eee629ca0d772e010be4"
PINS={"webapp/index.html":"dd8d6e01a0061fd9010ac0418516ac097a2bbe56","browser/index.html":"911387eeb38bbb6996b504e592eef62ee75d4e42","webapp/budget.mjs":"8177b5c7a2a3983b5ef15c3b7864beeacee6f9ff","webapp/memory.mjs":"4a11d61e699367881e17a2e3395698e92fa834d5"}
TARGETS=[("300 minggacha simsiz quloqchin",300000,(174,82)),("до 300000 беспроводные наушники",300000,(174,82)),("симсиз қулоқчин 250 минггача",250000,(151,70)),("simsiz quloqçin 200 ming sömgacha",200000,(108,42)),("simsiz quloqchin",None,(261,115)),("simsiz quloqchinlar 300 minggacha",300000,(170,82)),("simsiz quloqchin 1 so‘mgacha",1,(0,0))]
CONTROLS=["quloqchin 300 minggacha","simli quloqchin 300 minggacha","simli va simsiz quloqchin 300 minggacha","simsiz quloqchin g‘ilof 300 minggacha","simsiz sichqoncha 300 minggacha","Samsung Galaxy A36 6 mln so‘mgacha","MacBook Air 16/512 1000 USD","mackbook 1000 dollargacha","iPhone 14 telefon g‘ilof emas 7 mln so‘mgacha","noutbuk oyiga 500 ming so‘mgacha"]

def prior(path):
    raw=subprocess.check_output(["git","show",BASE+":"+path],cwd=ROOT)
    assert sha1(b"blob %d\0"%len(raw)+raw).hexdigest()==PINS[path]
    return raw

def title_class(title):
    # Title-only proxy designed from reviewing the default result set, not
    # independent customer relevance or product-specification labels.
    t=re.sub(r"['‘’ʻʼ\x60]","",title.casefold())
    family=bool(re.search(r"\b(?:airpods|(?:redmi|galaxy|pixel)\s+buds)\b",t))
    category=family or bool(re.search(r"\b(?:quloqchin\w*|қулоқчин\w*|naushnik\w*|наушник\w*|minigarnitur\w*|earbuds|headphones)\b",t))
    category|=bool(re.search(r"\b(?:garnitur|гарнитур)\w*",t) and re.search(r"\b(?:bluetooth|headset|oyin\w*|geymer\w*|geyming\w*|gaming|mikrofon\w*|микрофон\w*)\b",t))
    if category and re.search(r"^(?:silikon\w*\s+)?(?:gilof|chexol|chehol|чехол|case|adapter|kabel)\b",t):return "accessory"
    if not category:return "other product"
    if re.search(r"\b(?:quloqchin\w*|airpods)\s+uchun\s",t) or (family and re.search(r"\b(?:gilof|chexol|чехол|case)\b",t) and not re.search(r"\b(?:bilan|with|в комплекте)\b",t)):return "accessory"
    if family or re.search(r"\b(?:simsiz|симсиз|bluetooth|tws|wireless|беспроводн\w*)\b",t):return "wireless title evidence"
    if re.search(r"\b(?:simli|симли|wired|проводн\w*)\b",t):return "explicit wired"
    return "connectivity unconfirmed"

def run(browser,path,catalog,candidate,hosted):
    def source(p):return (ROOT/p).read_bytes() if candidate else prior(p)
    assets={"index.html":(source(path),"text/html"),"catalog.json":(catalog,"application/json"),"budget.mjs":(source("webapp/budget.mjs"),"text/javascript"),"memory.mjs":(source("webapp/memory.mjs"),"text/javascript")}
    page=browser.new_page(viewport={"width":390 if candidate else 1280,"height":844})
    errors=[];models=[];results={}
    page.on("pageerror",lambda e:errors.append(str(e)))
    def serve(r):
        u=urlsplit(r.request.url);n=u.path.strip("/") or "index.html"
        if u.hostname!="pinned.local":return r.abort()
        if n in assets:
            b,m=assets[n];return r.fulfill(status=200,body=b,content_type=m)
        if n in ("design.css","finish.css","assist.js","favicon.ico"):return r.fulfill(status=200,body="",content_type="text/css" if n.endswith(".css") else "text/javascript")
        if n in ("e5.bundle.js","e5.onnx","titles.i8.bin","tokenizer.json","vision.onnx"):models.append(n)
        return r.abort()
    page.route("**/*",serve)
    try:
        page.goto("http://pinned.local/",wait_until="domcontentloaded")
        page.wait_for_function("document.getElementById('status').textContent.startsWith('Tezkor')")
        if hosted:page.locator("#filters summary").click()
        def search(q,sort=""):
            if hosted:page.locator("#sort").select_option(sort)
            page.locator("#q").fill(q);page.locator("#go").click()
            page.wait_for_function("!document.getElementById('go').disabled")
            status=page.locator("#status").inner_text()
            more=page.locator("#out > button")
            for _ in range(100):
                if not more.count():break
                more.click()
            else:raise AssertionError("pagination")
            cards=page.locator("#out article").evaluate_all("""els=>els.map(el=>({title:el.querySelector('h2').textContent,price:el.querySelector('.price').textContent,id:el.querySelector('[data-offer]')?.dataset.offer||el.firstElementChild.textContent}))""")
            return status,cards
        for q,cap,_ in TARGETS:
            for sort in ("","low","high") if hosted else ("",):
                status,cards=search(q,sort)
                assert ("Simsiz ulanish:" in status)==candidate
                values=[int(re.sub(r"\D","",c["price"])) for c in cards]
                if cap is not None:assert all(v<=cap for v in values)
                if sort:assert values==sorted(values,reverse=sort=="high")
                results[q,sort]=cards
        if hosted:
            page.locator("#store").select_option("olcha.uz");results["store",""]=search(TARGETS[0][0])[1]
            page.locator("#store").select_option("")
            page.locator("#ram").select_option("16");page.locator("#disk").select_option("512")
            results["memory",""]=search(TARGETS[0][0])[1]
            page.locator("#ram").select_option("0");page.locator("#disk").select_option("0")
        for q in CONTROLS:results[q,"control"]=search(q)
        assert not page.locator("#semantic").is_checked() and not models and not errors,(models,errors)
    finally:page.close()
    return results

def main():
    url="https://huggingface.co/spaces/abbosov/uzbeksearch/resolve/7780e811ab6509911ec79aad5d43ff1f6fc9b2ca/catalog.json"
    with urlopen(Request(url,headers={"User-Agent":"ReadOnlyCatalogAudit/1.0"}),timeout=60) as r:
        assert urlsplit(r.url).hostname=="huggingface.co"
        raw=r.read(3000001)
    assert len(raw)<=3000000 and sha256(raw).hexdigest()=="37ef15e34101dd68a291697fa770895d230b5b44babaa56e3f6f839d779235ba"
    assert len(json.loads(raw)["products"])==8671
    local=(ROOT/"data/site/catalog.json").read_bytes()
    assert len(json.loads(local)["products"])==6061
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel="chrome",headless=True)
        try:
            for path,cat,hosted in (("webapp/index.html",raw,True),("browser/index.html",local,False)):
                old=run(browser,path,cat,False,hosted);new=run(browser,path,cat,True,hosted)
                for q in CONTROLS:assert old[q,"control"]==new[q,"control"],(path,q)
                for q,_,counts in TARGETS:
                    for sort in ("","low","high") if hosted else ("",):
                        a,b=old[q,sort],new[q,sort]
                        expected=[x for x in a if title_class(x["title"])=="wireless title evidence"]
                        assert b==expected,(path,q,sort,len(a),len(b),len(expected),[x["title"] for x in b if x not in expected][:4],[x["title"] for x in expected if x not in b][:4])
                        if hosted:assert (len(a),len(b))==counts,(q,sort,len(a),len(b))
                        print(path,q,sort or "relevance",len(a),"->",len(b),"top10 title evidence",sum(title_class(x["title"])=="wireless title evidence" for x in a[:10]),"->",min(10,len(b)),flush=True)
                if hosted:
                    a=old[TARGETS[0][0],""];b=new[TARGETS[0][0],""]
                    audit=Counter(title_class(x["title"]) for x in a)
                    assert audit=={"wireless title evidence":82,"explicit wired":37,"connectivity unconfirmed":15,"accessory":1,"other product":39},audit
                    assert all(any(p.casefold() in x["title"].casefold() for x in b) for p in ("RB-750HB","REDMI Buds 8 Active","Pods 3 Premium","YESIDO YB07","Borofone BW89"))
                    cheapest=new[TARGETS[0][0],"low"][0]
                    assert "YESIDO YB07" in cheapest["title"] and int(re.sub(r"\D","",cheapest["price"]))==87000
                    for k in ("store","memory"):
                        assert new[k,""]==[x for x in old[k,""] if title_class(x["title"])=="wireless title evidence"],k
                    assert all(json.loads(x["id"])[0]=="olcha.uz" for x in new["store",""])
                    print("Default title classes",dict(audit),"cheapest",cheapest["title"],cheapest["price"],flush=True)
        finally:browser.close()
    print("PASS paired native browser title evidence; no new seller/model requests or overall recall claim.")
if __name__=="__main__":main()
