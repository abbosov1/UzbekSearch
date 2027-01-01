import test from 'node:test'
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {normalizeBudgetCeilings,normalizeProductTerms,requireSupportedPriceBounds,UNSUPPORTED_PRICE_BOUNDS,UNSUPPORTED_MONTHLY_PAYMENT,explicitWirelessHeadphones,wirelessHeadphoneTitle} from './webapp/budget.mjs'
const {cases,legacy_pattern,legacy_usd}=JSON.parse(readFileSync(new URL('./price_language_cases.json',import.meta.url)))
const bounds=JSON.parse(readFileSync(new URL('./price_bounds_cases.json',import.meta.url)))
for(const [q,normalized] of cases) test(q,()=>assert.equal(normalizeBudgetCeilings(q),normalized))

// Exercise the actual embedded parse entry point (without DOM or model), with
// the legacy catalog pattern. Both browser versions must accept the same rule.
for(const path of ['browser/index.html','webapp/index.html']){
  const source=readFileSync(new URL('./'+path,import.meta.url),'utf8')
  const start=source.indexOf('function parse(q){'),end=source.indexOf('function eligible(',start)
  const rules={amount:new RegExp(legacy_pattern,'giu'),usd:legacy_usd,currency:new RegExp('^(?:'+legacy_usd+')$','iu')}
  const data={snapshot:{usd_uzs:12000}}
  const parse=new Function('rules','data','normalizeBudgetCeilings','requireSupportedPriceBounds',source.slice(start,end)+';return parse')(rules,data,normalizeBudgetCeilings,requireSupportedPriceBounds)
  const cleanLine=source.split('\n').find(line=>line.startsWith('const clean='))
  const lexical=new Function('normalizeProductTerms',cleanLine+';return clean')(normalizeProductTerms)
  test(path+' exact revised product aliases',()=>{
    assert.equal(lexical('QUloqçin Planşet Ğilof Çangyutgiç'),'quloqchin planshet gilof changyutgich')
    assert.equal(lexical('quloqc\u0327in plans\u0327et g\u0306ilof'),'quloqchin planshet gilof')
    assert.equal(lexical('Şahin Çelik Bösch Güler'),'şahin çelik bösch güler')
  })
  for(const [q,,clean,cap,usd] of cases){
    test(path+' '+q,()=>{
      if(bounds.unsupported.includes(q)){assert.throws(()=>parse(q),{message:UNSUPPORTED_PRICE_BOUNDS});return}
      const [text,limit,currency]=parse(q)
      assert.equal(text.replace(/\s+/g,' ').trim(),clean)
      assert.equal(Number.isFinite(limit)?limit:null,cap)
      assert.equal(currency,usd)
      if(cap===200000 && /^(simsiz|симсиз)/.test(q)){
        assert.deepEqual([150000,200000,250000].filter(price=>price<=limit),[150000,200000])
      }
    })
  }
  for(const q of bounds.unsupported) test(path+' unsupported '+q,()=>assert.throws(()=>parse(q),{message:UNSUPPORTED_PRICE_BOUNDS}))
  for(const q of ['noutbuk 500 USD','ноутбук до 500 USD','noutbuk 500 dollargacha','noutbuk 500 dollardan qimmat bo‘lmasin']){
    test(path+' hard cap retained '+q,()=>{
      const [,cap,usd]=parse(q)
      assert.equal(cap,6000000);assert.equal(usd,true)
      assert.deepEqual([5999999,6000000,6000001].filter(x=>x<=cap),[5999999,6000000])
    })
  }
  for(const q of ["noutbuk oyiga 500 ming so‘mgacha","noutbuk 500 ming so‘m/oy","ноутбук до 500 000 сум в месяц","noutbuk 10 mln so‘mgacha, oyiga 500 ming so‘m","ноутбук ойига 500 минг сўм","noutbuk 500 ming so‘m oyiga","noutbuk oyiga 100 dollardan oshmasin","ноутбук в месяц до 500 000 сум","noutbuk $100/oy","noutbuk 500 minggacha / oy","noutbuk 500 ming so‘m / ой","noutbuk 16 GB RAM oyiga 500 ming so‘m","noutbuk oyiga 500 ming"]) test(path+' monthly '+q,()=>assert.throws(()=>parse(q),{message:UNSUPPORTED_MONTHLY_PAYMENT}))
  for(const [q,expected] of [["noutbuk 500 ming so‘mgacha",500000],["noutbuk 10 mln so‘mgacha",10000000],["noutbuk 12 oyga",null],["noutbuk muddatli to‘lov",null],["noutbuk 512 GB 16 GB",null],["MacBook Pro M3",null],["noutbuk oyiga 12 GB",null],["noutbuk 500 USD",6000000]]) test(path+' monthly control '+q,()=>{
    const [,cap]=parse(q)
    assert.equal(Number.isFinite(cap)?cap:null,expected)
  })
  // Exercise the full embedded intent + eligibility helper in both browser templates.
  const normSource=source.slice(source.indexOf('function norm(q){'),source.indexOf('let rules;'))
  const guardStart=source.indexOf('// Explicit Galaxy model codes only')
  const guards=source.slice(guardStart,source.indexOf('const dollars=uzs',guardStart))
  const focus=['iphone','galaxy','samsung','redmi','pixel']
  const testRules={focus,models:['pro','max','mini'],accessories:['gilof','chexol','case','kabel','uchun'],stop:['uchun','menga','kerak']}
  const testData={aliases:{'айфон':'iphone','самсунг':'samsung','чехол':'chexol','телефон':'telefon'},alphabet:{'а':'a','э':'e','м':'m','с':'s','ч':'ch','е':'e','х':'x','о':'o','л':'l'}}
  const {norm,withoutNegatedCover,eligible}=new Function('rules','data','normalizeProductTerms','explicitWirelessHeadphones','wirelessHeadphoneTitle',cleanLine+';'+normSource+guards+';return {norm,withoutNegatedCover,eligible}')(testRules,testData,normalizeProductTerms,explicitWirelessHeadphones,wirelessHeadphoneTitle)
  function accepts(q,t){
    const query=norm(withoutNegatedCover(q))
    return eligible(query.split(' ').filter(x=>x.length>1&&!testRules.stop.includes(x)),query)({clean:lexical(t),words:lexical(t).split(' ')})
  }
  test(path+' exact adjacent Galaxy model only',()=>{
    assert.equal(accepts('Samsung Galaxy A34 telefon','Samsung Galaxy A34 Smartfon'),true)
    assert.equal(accepts('Samsung Galaxy А34 telefon','Samsung Galaxy А34 Smartfon'),true)
    assert.equal(accepts('Samsung Galaxy A34 telefon','Samsung Galaxy A33 Smartfon'),false)
    assert.equal(accepts('Samsung Galaxy A34 telefon','Samsung Galaxy A34s Smartfon'),false)
    assert.equal(accepts('Samsung televizor A34','Samsung televizor A33'),true)
    assert.equal(accepts('Samsung Galaxy Tab S24','Samsung Galaxy Tab S25'),true)
  })
  test(path+' explicit negative covers and affirmative controls',()=>{
    for(const q of ['iPhone 12 telefon g‘ilof emas','айфон 12 чехол эмас','iPhone 12 ğilof emas']){
      assert.equal(accepts(q,'iPhone 12 Smartfon'),true)
      assert.equal(accepts(q,"iPhone 12 g'ilof"),false)
    }
    assert.equal(accepts('iPhone 12 gilof',"iPhone 12 g'ilof"),true)
    assert.equal(accepts('iPhone 12 gilof emas kabel','iPhone 12 kabel'),true)
    assert.equal(withoutNegatedCover("gilof emas kabel"),"gilof emas kabel")
    assert.equal(accepts('Samsung Galaxy A34 gilof','Samsung Galaxy A34 gilof'),true)
    assert.equal(accepts('Samsung Galaxy A34 gilof','Samsung Galaxy A33 gilof'),false)
  })

  test(path+' explicit generic wireless title evidence',()=>{
    for(const title of ['Simsiz quloqchin','Remax simsiz quloqchin simli va simsiz ulanish','Bluetooth garniturasi YESIDO','Apple AirPods Pro','REDMI Buds 8 Active quloqchinlari','Pods 3 simsiz minigarnitura gilof bilan','Беспроводные наушники','Wireless headphones for gaming'])assert.equal(accepts('simsiz quloqchin',title),true,title)
    for(const title of ['simli quloqchin','quloqchin USB 3.5 mm','Simsiz sichqoncha','Bluetooth aqlli soat','Silikonli gilof quloqchinlar uchun AirPods PRO','AirPods Pro uchun gilof','AirPods Pro case','Anker adapter for Bluetooth headphones','Apple AirPods simli quloqchin']){
      assert.equal(accepts('simsiz quloqchin',title),false,title)
      assert.equal(accepts('simsiz quloqchinlar',title),false,title)
    }
    assert.equal(accepts('quloqchin','simli quloqchin'),true)
    assert.equal(accepts('simsiz quloqchin gilof','Simsiz quloqchin gilof'),true)
    assert.equal(accepts('simli va simsiz quloqchin','simli quloqchin'),true)
  })
}
