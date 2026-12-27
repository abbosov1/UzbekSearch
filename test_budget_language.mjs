import test from 'node:test'
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {normalizeBudgetCeilings,normalizeProductTerms} from './webapp/budget.mjs'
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
  const cleanLine=source.split('\n').find(line=>line.startsWith('const clean='))
  const lexical=new Function('normalizeProductTerms',cleanLine+';return clean')(normalizeProductTerms)
  test(path+' exact revised product aliases',()=>{
    assert.equal(lexical('QUloqçin Planşet Ğilof Çangyutgiç'),'quloqchin planshet gilof changyutgich')
    assert.equal(lexical('quloqc\u0327in plans\u0327et g\u0306ilof'),'quloqchin planshet gilof')
    assert.equal(lexical('Şahin Çelik Bösch Güler'),'şahin çelik bösch güler')
  })
  for(const [q,,clean,cap,usd] of cases){
    test(path+' '+q,()=>{
      const [text,limit,currency]=parse(q)
      assert.equal(text.replace(/\s+/g,' ').trim(),clean)
      assert.equal(Number.isFinite(limit)?limit:null,cap)
      assert.equal(currency,usd)
      if(cap===200000 && /^(simsiz|симсиз)/.test(q)){
        assert.deepEqual([150000,200000,250000].filter(price=>price<=limit),[150000,200000])
      }
    })
  }
}
