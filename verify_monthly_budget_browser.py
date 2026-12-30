"""Actual offline Chromium, exact old/new source and frozen catalog. No seller/model requests."""
from hashlib import sha1
import json
from pathlib import Path
import subprocess
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright, expect
from verify_hosted_intent_browser import immutable, CATALOG_SHA

ROOT=Path(__file__).resolve().parent
BASE="cab6325eed8f523b847203b65ea73d2528130fee"
BOUNDS={"controls":["noutbuk 500 ming so‘mgacha","noutbuk 10 mln so‘mgacha","noutbuk 12 oyga","noutbuk muddatli to‘lov","noutbuk 512 GB 16 GB","MacBook Pro M3","noutbuk oyiga 12 GB","noutbuk 500 USD"],"unsupported":["noutbuk oyiga 500 ming so‘mgacha","noutbuk 500 ming so‘m/oy","ноутбук до 500 000 сум в месяц","noutbuk 10 mln so‘mgacha, oyiga 500 ming so‘m","ноутбук ойига 500 минг сўм","noutbuk 500 ming so‘m oyiga","noutbuk oyiga 100 dollardan oshmasin","ноутбук в месяц до 500 000 сум","noutbuk $100/oy","noutbuk 500 minggacha / oy","noutbuk 500 ming so‘m / ой","noutbuk 16 GB RAM oyiga 500 ming so‘m","noutbuk oyiga 500 ming"]}
MSG="Oylik muddatli to‘lov bo‘yicha qidiruv hozircha qo‘llanmaydi. Jami narx chegarasini yozing."
PINS={"webapp/index.html":"3d0fef63eea00796acd143336c161d4ba2eac85e","browser/index.html":"ea7e7e22652a7b035c7308a6bc1c1e0244980c55","webapp/budget.mjs":"ddda23f720348763efe42e8da26ec1775696c250"}
def old(path):
    raw=subprocess.check_output(["git","show",BASE+":"+path],cwd=ROOT)
    assert sha1(b"blob %d\0"%len(raw)+raw).hexdigest()==PINS[path]
    return raw

def run(browser,path,catalog,candidate,synthetic):
    page=browser.new_page()
    errors=[];semantic_requests=[]
    page.on("pageerror",lambda e:errors.append(str(e)))
    def source(p):return (ROOT/p).read_bytes() if candidate else old(p)
    assets={"index.html":(source(path),"text/html"),"catalog.json":(catalog,"application/json"),
      "budget.mjs":(source("webapp/budget.mjs"),"text/javascript"),
      "memory.mjs":((ROOT/"webapp/memory.mjs").read_bytes(),"text/javascript")}
    def serve(r):
        u=urlsplit(r.request.url);p=u.path.strip("/") or "index.html"
        if u.hostname!="pinned.local":return r.abort()
        if p in assets:
            b,m=assets[p];return r.fulfill(status=200,body=b,content_type=m)
        if p in ("design.css","finish.css","assist.js","favicon.ico"):
            return r.fulfill(status=200,body="",content_type="text/css" if p.endswith(".css") else "text/javascript")
        if p in ("e5.bundle.js","titles.i8.bin","e5.onnx","tokenizer.json"):semantic_requests.append(p)
        return r.abort()
    page.route("**/*",serve)
    try:
        page.goto("http://pinned.local/",wait_until="domcontentloaded")
        page.wait_for_function("document.querySelector('#status').textContent.startsWith('Tezkor')")
        def search(q,semantic=False):
            page.locator("#q").fill(q)
            if semantic:page.locator("#semantic").check()
            page.locator("#go").click()
            page.wait_for_function("!document.getElementById('go').disabled")
            status=page.locator("#status").inner_text()
            cards=page.locator("#out article").evaluate_all("""els=>els.map(el=>({
              title:el.querySelector('h2').textContent,price:el.querySelector('.price').textContent,
              key:el.querySelector('[data-offer]')?.dataset.offer||el.firstElementChild.textContent
            }))""")
            return [status,cards]
        # Real hard cap boundary (authored same-named products) and rerun after
        # rejection. All retained valid-query snapshots compared verbatim.
        q="noutbuk 500 USD"
        initial=search(q)
        if synthetic:
            assert len(initial[1])==2,initial
            assert {x["title"] for x in initial[1]}=={"noutbuk low","noutbuk equal"}
        controls={q:search(q) for q in BOUNDS["controls"]}
        targets={}
        for q in BOUNDS["unsupported"]:
            if candidate:
                result=search(q,semantic=True)
                assert result==[MSG,[]],(q,result)
                expect(page.locator("#q")).to_be_enabled()
                expect(page.locator("#semantic")).to_be_checked()
                page.locator("#semantic").uncheck()
            else:
                result=search(q)
                assert result[0].startswith("Tezkor") and "Oylik muddatli" not in result[0],(q,result)
            targets[q]=[result[0],len(result[1])]
            assert search("noutbuk 500 USD")==initial
        assert not semantic_requests,semantic_requests
        assert not errors,errors
        return controls,targets
    finally:page.close()

def main():
    raw=immutable("catalog.json",CATALOG_SHA,3_000_000)
    data=json.loads(raw);assert len(data["products"])==8671
    # Same product family, three prices bracketing pinned 500 USD cap.
    # No real listings, live FX or relevance label claims.
    limit=int(500*data["snapshot"]["usd_uzs"]+1e-6)
    tiny=dict(data,products=[{"id":str(i),"title":"noutbuk "+label,"price":limit+delta,
      "source":"fixture","date":"fixture"} for i,(label,delta) in enumerate((("low",450000-limit),("equal",0),("high",8000000-limit)))])
    small=json.dumps(tiny).encode()
    with sync_playwright() as p:
        browser=p.chromium.launch(channel="chrome",headless=True)
        try:
            for path in PINS:
                if not path.endswith(".html"):continue
                for label,cat in [("synthetic",small),("frozen8671",raw)]:
                    before,old_targets=run(browser,path,cat,False,label=="synthetic")
                    after,new_targets=run(browser,path,cat,True,label=="synthetic")
                    assert before==after,(path,label)
                    print(json.dumps({"entry":path,"catalog":label,"unchanged_control_count":len(before),
                      "old_target_status_and_visible_cards":old_targets,"new_target_status_and_visible_cards":new_targets},ensure_ascii=False))
        finally:browser.close()
    print("PASS actual both browser entrypoints; rejected explicit monthly before E5; all upper/control snapshots unchanged.")
if __name__=="__main__":main()
