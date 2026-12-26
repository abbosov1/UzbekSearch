import test from 'node:test'
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {memoryLimits} from './webapp/memory.mjs'
const cases=JSON.parse(readFileSync(new URL('./memory_cases.json',import.meta.url)))
for(const [q,stripped,ram,disk] of cases){
  test(q,()=>assert.deepEqual(memoryLimits(q),{stripped,ram:ram??0,disk:disk??0}))
}
test('A stricter manual filter wins',()=>{
  assert.deepEqual(memoryLimits('PC 8/256',16,512),{stripped:'PC',ram:16,disk:512})
})
