const fs=require('fs'),html=fs.readFileSync('work/candidate.html','utf8')
class E{
 constructor(){this.nodeType=1;this.style={};this.dataset={};this.classList={toggle(){},add(){},remove(){}}}
 setAttribute(k,v){this[k]=v}addEventListener(){}append(){}replaceChildren(){}querySelectorAll(){return []}
}
global.window=global;global.location={hash:''};global.addEventListener=()=>{};global.localStorage={}
global.document={createElement:()=>new E,createTextNode:()=>new E,querySelectorAll:()=>[],addEventListener(){},querySelector:k=>{if(k.startsWith('#')&&!k.includes(' ')&&!html.includes('id="'+k.slice(1)+'"')&&!['#fin','#cmpck','#note','#stsel'].includes(k))throw Error(k);return new E}}
for(let [,s] of html.matchAll(/<script>([\s\S]*?)<\/script>/g))eval(s.replace('catch (e) { $(\'#upd\')','catch (e) {throw e; $(\'#upd\')').replace("if (typeof document !== 'undefined') boot();",`if(true)boot().then(async()=>{
let ids=new Set()
for(let p of ['appart','maison']){
 setProfile(p);console.log(p,visible().length)
 for(let l of active()){let r=EV[l.id]; if(!(r.fTarget.acq<=S.budget+.001&&r.target<=l.price&&r.offer<=r.target))throw Error(l.id)
 card(l);openDetail(l.id);ids.add(l.id)}
 renderCrit();renderSrc();renderCmp();await renderCop()
}
console.log(ids.size)
});`))
