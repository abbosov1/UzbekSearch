// Same examples as memory_limits.py. Retain model identifiers and price terms.
const pair = /(?<![\p{L}\p{N}_.,])(3|4|6|8|12|16|18|24|32|36|48|64|96|128)\s*(?:gb|гб)?\s*[\/+]\s*(?:(32|64|128|256|512|1024|2048|4096)\s*(?:gb|гб)?|([1248])\s*(?:tb|тб))(?![\p{L}\p{N}_])/giu
const memory = /(?<![\p{L}\p{N}_.,])(?:(\d{1,3})\s*(?:gb|гб)\s*(?:ram|operativ|озу)|(?:ram|operativ|озу)\s*(\d{1,3})\s*(?:gb|гб))(?![\p{L}\p{N}_])/giu
const storage = /(?<![\p{L}\p{N}_.,])(?:ssd\s*|hdd\s*)?(\d{1,4})\s*(gb|tb|гб|тб)(?:\s*(?:ssd|hdd|xotira))?(?![\p{L}\p{N}_])/giu

export function memoryLimits(query, ram=0, disk=0) {
  const stripped=query.replace(pair,(_,r,g,t)=>{
    ram=Math.max(ram,+r)
    disk=Math.max(disk,g?+g:+t*1024)
    return ' '
  }).replace(memory,(_,a,b)=>{
    ram=Math.max(ram,+(a||b))
    return ' '
  }).replace(storage,(_,value,unit)=>{
    disk=Math.max(disk,+value*(/tb|тб/i.test(unit)?1024:1))
    return ' '
  }).replace(/\s+/g,' ').trim()
  return {stripped,ram,disk}
}
