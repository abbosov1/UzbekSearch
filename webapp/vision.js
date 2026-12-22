import * as ort from './ort.wasm.min.mjs'
ort.env.wasm.numThreads=1
ort.env.wasm.wasmPaths=new URL('./',location.href).href
let model
async function setup(){
 const url=['localhost','127.0.0.1'].includes(location.hostname)?'./vision.onnx':'https://huggingface.co/Xenova/clip-vit-base-patch32/resolve/6b7c523703ae26e39be4b03774966f8571c7f523/onnx/vision_model_quantized.onnx'
 const r=await fetch(url,{signal:AbortSignal.timeout(200000)})
 if(!r.ok)throw Error('CLIP yuklanmadi')
 const buf=await r.arrayBuffer()
 const hash=Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",buf)),n=>n.toString(16).padStart(2,'0')).join('')
 if(hash!=='583fd1110a514667812fee7d684952aaf82a99b959760c8d7dca7e0ab9839299')throw Error('CLIP versiyasini tekshiring')
 return ort.InferenceSession.create(new Uint8Array(buf),{executionProviders:['wasm']})
}
export async function classify(f){
 if(!f||f.size>12e6)throw Error('12 MB gacha rasm tanlang')
 const im=await createImageBitmap(f),s=Math.min(im.width,im.height),c=document.createElement('canvas')
 c.width=c.height=224
 const g=c.getContext('2d');g.imageSmoothingQuality='high';g.drawImage(im,(im.width-s)/2,(im.height-s)/2,s,s,0,0,224,224);im.close()
 const data=g.getImageData(0,0,224,224).data,L=224*224,x=new Float32Array(L*3)
 for(let j=0;j<3;j++)for(let i=0;i<L;i++)x[j*L+i]=(data[i*4+j]/255-[.48145466,.4578275,.40821073][j])/[.26862954,.26130258,.27577711][j]
 const m=await(model??=setup().catch(e=>{model=null;throw e}))
 const v=(await m.run({pixel_values:new ort.Tensor('float32',x,[1,3,224,224])}))[m.outputNames[0]].data
 const labels=await (await fetch('clip.json')).json(),norm=Math.hypot(...v)
 return Object.entries(labels).map(([label,a])=>({label,score:a.reduce((sum,n,j)=>sum+n*v[j],0)/norm})).sort((a,b)=>b.score-a.score)
}
