// Mirror price_language.py, so older pinned catalogs need not be rebuilt.
const value=String.raw`(?:\d{1,3}(?:[ .,\u00a0\u202f]\d{3})+|\d+)(?:[.,]\d{1,2})?`
const usd=String.raw`(?:\$|usd|dol{1,2}ar(?:s|i)?|доллар(?:ов|а)?)`
const currency=String.raw`(?:${usd}|so['‘’ʻʼ\x60]?m|uzs|с[ўу]м)`
const scale=String.raw`(?:ming|минг|тыс(?:яч)?|mln|million|миллион(?:ов|а)?|млн|k)`
const apos=String.raw`['‘’ʻʼ\x60]`
const upper=String.raw`(?:dan|дан)\s*(?:oshmasin|ошмасин|(?:qimmat|ko${apos}?p|ortiq)\s+bo${apos}?lmasin|(?:қиммат|кўп|ортиқ)\s+бўлмасин)`
const ceiling=new RegExp(String.raw`(?<![\p{L}\p{N}_.,])(?<amount>(?:${usd}\s*${value}(?:\s*${scale})?|${value}\s*(?:${scale}(?:\s*${currency})?|${currency})))\s*${upper}(?![\p{L}\p{N}_])`,'giu')

export function normalizeBudgetCeilings(text) {
  return text.replace(ceiling, (...args)=>args.at(-1).amount+' gacha')
}
