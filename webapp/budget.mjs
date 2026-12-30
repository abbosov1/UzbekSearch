// Mirror price_language.py, so older pinned catalogs need not be rebuilt.
const value=String.raw`(?:\d{1,3}(?:[ .,\u00a0\u202f]\d{3})+|\d+)(?:[.,]\d{1,2})?`
const usd=String.raw`(?:\$|usd|dol{1,2}ar(?:s|i)?|доллар(?:ов|а)?)`
const currency=String.raw`(?:${usd}|so['‘’ʻʼ\x60]?m|uzs|с[ўу]м)`
const scale=String.raw`(?:ming|минг|тыс(?:яч)?|mln|million|миллион(?:ов|а)?|млн|k)`
const apos=String.raw`['‘’ʻʼ\x60]`
const o=String.raw`(?:o${apos}?|ö|o\u0308)`
const sh=String.raw`(?:sh|ş|s\u0327)`
const gacha=String.raw`ga(?:ç|c\u0327)a`
const upper=String.raw`(?:dan|дан)\s*(?:o${sh}masin|ошмасин|(?:qimmat|k${o}p|ortiq)\s+b${o}lmasin|(?:қиммат|кўп|ортиқ)\s+бўлмасин)`
const revisedCurrency=new RegExp(String.raw`(?<![\p{L}\p{N}_.,])(?<number>${value}\s*(?:${scale}\s*)?)s(?:ö|o\u0308)m(?=(?:gacha|${gacha}|${upper})(?![\p{L}\p{N}_])|(?![\p{L}\p{N}_]))`,'giu')
const revisedEnd=new RegExp(String.raw`(?<![\p{L}\p{N}_.,])(?<amount>(?:${usd}\s*${value}(?:\s*${scale})?|${value}(?:\s*${scale})?(?:\s*${currency})?))\s*${gacha}(?![\p{L}\p{N}_])`,'giu')
const ceiling=new RegExp(String.raw`(?<![\p{L}\p{N}_.,])(?<amount>(?:${usd}\s*${value}(?:\s*${scale})?|${value}\s*(?:${scale}(?:\s*${currency})?|${currency})))\s*${upper}(?![\p{L}\p{N}_])`,'giu')

export function normalizeBudgetCeilings(text) {
  text=text.replace(revisedCurrency,(...args)=>args.at(-1).number+'so‘m')
  text=text.replace(revisedEnd,(...args)=>args.at(-1).amount+' gacha')
  return text.replace(ceiling, (...args)=>args.at(-1).amount+' gacha')
}

// Separate, exact product/guard aliases (not arbitrary brand transliteration).
const productWords=new Map(Object.entries({"quloqçin":"quloqchin","çangyutgiç":"changyutgich","çexol":"chexol","planşet":"planshet","ğilof":"gilof","yuviş":"yuvish","maşinasi":"mashinasi","sovutgiç":"sovutgich","muzlatgiç":"muzlatgich","quvvatlagiç":"quvvatlagich","zaryadlovçi":"zaryadlovchi","zaryadlaş":"zaryadlash"}))
export function normalizeProductTerms(text) {
  return text.split(' ').map(word=>productWords.get(word)??word).join(' ')
}

// Lower/range intent must not become a hard upper cap. Run after upper
// normalization so "dan qimmat bo'lmasin" stays an explicit upper cap.
const amount=String.raw`(?:${usd}\s*${value}(?:\s*${scale})?|${value}\s*(?:${scale}(?:\s*(?:${currency}|s(?:ö|o\u0308)m))?|${currency}|s(?:ö|o\u0308)m))`
const lower=String.raw`(?:qimmat(?:roq)?|қиммат(?:роқ)?|yuqori(?:roq)?|юқори(?:роқ)?|ortiq|ортиқ|k${o}p|кўп|arzon\s+emas|арзон\s+эмас|boshlab|бошлаб)`
const lowerNegation=String.raw`(?!\s+(?:emas|эмас|b${o}lmasin|бўлмасин))(?![\p{L}\p{N}_])`
const unsupported=new RegExp(String.raw`(?<![\p{L}\p{N}_.,])(?:(?:от|kamida|камида|не\s+менее|at\s+least)\s+${amount}(?![\p{L}\p{N}_])|от\s+${value}\s+до\s+${amount}(?![\p{L}\p{N}_])|(?<!не )(?<!not )(?:дороже|больше|свыше|over)\s+${amount}(?![\p{L}\p{N}_])|${amount}\s*(?:dan|дан)\s*${lower}${lowerNegation}|(?:${amount}|${value})\s*(?:dan|дан)\s*${amount}\s*(?:gacha|гача|${gacha})(?![\p{L}\p{N}_])|${value}\s*[-–—]\s*${amount}(?![\p{L}\p{N}_]))`,'iu')
export const UNSUPPORTED_PRICE_BOUNDS="Minimal narx yoki narx oralig‘i hozircha qo‘llanmaydi. Faqat yuqori narx chegarasini (gacha) yozing."
// A periodic amount is not a cash-price ceiling; require adjacent money.
const month=String.raw`(?:oyiga|ойига|в\s+месяц)`
const monthAmount=String.raw`(?:${amount})(?:\s*(?:gacha|гача|${gacha}))?`
const monthly=new RegExp(String.raw`(?<![\p{L}\p{N}_.,])(?:${month}\s+(?:(?:до|max|under|up\s+to)\s+)?${monthAmount}(?![\p{L}\p{N}_])|${monthAmount}\s*(?:/\s*(?:oy|ой|мес\.?)|${month})(?![\p{L}\p{N}_]))`,'iu')
export const UNSUPPORTED_MONTHLY_PAYMENT="Oylik muddatli to‘lov bo‘yicha qidiruv hozircha qo‘llanmaydi. Jami narx chegarasini yozing."
export function requireSupportedPriceBounds(normalizedText) {
  const text=normalizedText.replace(/\s+/gu,' ')
  if(monthly.test(text))throw new Error(UNSUPPORTED_MONTHLY_PAYMENT)
  if(unsupported.test(text))throw new Error(UNSUPPORTED_PRICE_BOUNDS)
}
