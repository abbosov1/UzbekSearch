const assets={"e5.onnx": {"url": "https://huggingface.co/Xenova/multilingual-e5-small/resolve/761b726dd34fb83930e26aab4e9ac3899aa1fa78/onnx/model_quantized.onnx", "sha256": "f80102d3f2a1229f387d3c81909990d8945513e347b0eab049f7de3c6f98c193", "bytes": 118308185}, "tokenizer.json": {"url": "https://huggingface.co/Xenova/multilingual-e5-small/resolve/761b726dd34fb83930e26aab4e9ac3899aa1fa78/tokenizer.json", "sha256": "0b44a9d7b51c3c62626640cda0e2c2f70fdacdc25bbbd68038369d14ebdf4c39", "bytes": 17082730}};
import * as ort from 'onnxruntime-web/wasm';
import {Tokenizer} from '@huggingface/tokenizers';

ort.env.wasm.numThreads=1;
ort.env.wasm.wasmPaths=new URL('./',location.href).href;
let loading;
async function data(name,method) {
  let config=assets[name.slice(2)];
  if (location.hostname==='localhost'||location.hostname==='127.0.0.1') config=null;
  const r=await fetch(config?.url||name,{signal:AbortSignal.timeout(240000)});
  if(!r.ok) throw Error(name+' yuklanmadi');
  const buf=await r.arrayBuffer();
  if(config){
    const hash=Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",buf)),n=>n.toString(16).padStart(2,'0')).join('');
    if(hash!==config.sha256) throw Error("Model reviziyasi mos kelmadi");
  }
  return method==='json'?JSON.parse(new TextDecoder().decode(buf)):buf;
}
async function init() {
  const [json,bytes]=await Promise.all([data('./tokenizer.json','json'),data('./e5.onnx','arrayBuffer')]);
  const tokenizer=new Tokenizer(json,{});
  const model=await ort.InferenceSession.create(new Uint8Array(bytes),{executionProviders:['wasm']});
  return {tokenizer,model};
}
export async function encode(text,isQuery=false) {
  loading??=init().catch(e=>{loading=undefined;throw e;});
  const {tokenizer,model}=await loading;
  let ids=tokenizer.encode((isQuery?'query: ':'passage: ')+text).ids;
  if(ids.length>512) ids=[...ids.slice(0,511),ids.at(-1)];
  const tensor=arr=>new ort.Tensor('int64',BigInt64Array.from(arr,BigInt),[1,ids.length]);
  const inputs={input_ids:tensor(ids),attention_mask:tensor(ids.map(()=>1)),token_type_ids:tensor(ids.map(()=>0))};
  const result=await model.run(inputs);
  const states=result[model.outputNames[0]].data;
  const v=new Float32Array(384);
  for(let i=0;i<states.length;i++) v[i%384]+=states[i];
  const norm=Math.hypot(...v)||1;
  return v.map(x=>x/norm);
}
export function dot(x,y){
  let s=0;
  for(let j=0;j<x.length;j++)s+=x[j]*y[j];
  return s;
}
