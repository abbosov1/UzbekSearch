import test from 'node:test'
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {normalizeBudgetCeilings} from './webapp/budget.mjs'
const {cases,legacy_pattern,legacy_usd}=JSON.parse(readFileSync(new URL('./price_language_cases.json',import.meta.url)))
for(const [q,normalized] of cases) test(q,()=>assert.equal(normalizeBudgetCeilings(q),normalized))

// Exercise the actual embedded parse entry point (without DOM or model), with
// the legacy catalog pattern. Both browser versions must accept the same rule.
for(const path of ['browser/index.html','webapp/index.html']){
  const source=readFileSync(new URL('./'+path,import.meta.url),'utf8')
  const start=source.indexOf('function parse(q){'),end=source.indexOf('function eligible(',start)
  const rules={amount:new RegExp(legacy_pattern,'giu'),usd:legacy_usd,currency:new RegExp('^(?:'+legacy_usd+')$','iu')}
  const data={snapshot:{usd_uzs:12000}}
  const parse=new Function('rules','data','normalizeBudgetCeilings',source.slice(start,end)+';return parse')(rules,data,normalizeBudgetCeilings)
  for(const [q,,clean,cap,usd] of cases){
    test(path+' '+q,()=>{
      const [text,limit,currency]=parse(q)
      assert.equal(text.replace(/\s+/g,' ').trim(),clean)
      assert.equal(Number.isFinite(limit)?limit:null,cap)
      assert.equal(currency,usd)
    })
  }
}
