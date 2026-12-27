script=r"""
(()=>{
function photoRail(box,urls,initial=0,onMove=null){
 const image=box.querySelector('img')
 if(!image||box.hasAttribute('data-album'))return
 const clean=[...new Set(urls.filter(u=>typeof u==='string'&&u.startsWith('https://')))]
 const cover=image.getAttribute('src')
 const photos=[cover,...clean.slice(1)]
 if(photos.length<2)return
 if(!document.getElementById('album-css')){
  const style=document.createElement('style');style.id='album-css'
  style.textContent=`[data-album]{position:relative;touch-action:pan-y pinch-zoom;user-select:none;-webkit-user-select:none;isolation:isolate}
 [data-album] img{pointer-events:none}
 [data-album]>a{touch-action:pan-y pinch-zoom!important;-webkit-touch-callout:none}
 #reading [data-album] .turn,[data-album] button.turn{position:absolute;z-index:5;top:50%;transform:translateY(-50%);width:44px;height:48px;display:grid;place-items:center;min-height:44px;background:transparent;padding:0;border:0;color:white;cursor:pointer;touch-action:manipulation}
 [data-album] .turn svg{box-sizing:border-box;width:32px;height:32px;border-radius:50%;background:#0b141f99;padding:6px;box-shadow:0 1px 5px #14213022}
 [data-album] .turn:hover svg{background:#0b141fe6}
 [data-album] .turn:first-of-type{left:4px}
 [data-album] .turn.prev{left:4px}
 [data-album] .turn.next{right:4px;left:auto}
 [data-album] .count{position:absolute;right:11px;bottom:11px;background:#0b141fcc;color:white;font:600 12px/1.3 system-ui,sans-serif;letter-spacing:.01em;font-variant-numeric:tabular-nums;padding:4px 9px;border-radius:20px;pointer-events:none;z-index:4}
 [data-album] .turn[hidden],[data-album] .count[hidden]{display:none!important}
 [data-album].loading-photo .count{background:#124e93}
 article:has([data-album]) .money:after{top:auto;bottom:0;height:34%}
 [data-album]~.flag{pointer-events:none;z-index:1}
 [data-album] .heart,[data-album] .stamp,[data-album] .rank{z-index:3}
 @media(prefers-reduced-motion:no-preference){[data-album] img.arrive{animation:appearPic .21s ease-out}@keyframes appearPic{from{opacity:.6;transform:translateX(var(--travel,0px))}to{opacity:1;transform:none}}}`
  document.head.append(style)
 }
 box.dataset.album='yes'
 const count=document.createElement('span')
 count.className='count';count.setAttribute('role','status')
 let current=0,wanted=0,nonce=0,pointer=null,ignoreUntil=0
 const buttons=[-1,1].map(step=>{
  const b=document.createElement('button')
  b.type='button';b.className='turn '+(step>0?'next':'prev')
  b.setAttribute('aria-label',step>0?'Photo suivante':'Photo précédente')
  b.innerHTML=`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${step>0?'M9 5l7 7-7 7':'M15 5l-7 7 7 7'}"/></svg>`
  b.onclick=e=>{e.preventDefault();e.stopPropagation();move(step)}
  box.append(b);return b
 })
 box.append(count)
 function show(){
  count.textContent=(current+1)+' / '+photos.length
  box.dataset.position=current
  box.classList.remove('loading-photo')
  if(photos.length<2){buttons.forEach(b=>b.hidden=true);count.textContent='Photo unique'}
 }
 function move(step){
  if(photos.length<2)return
  wanted=(wanted+step+photos.length)%photos.length
  const serial=++nonce,index=wanted,url=photos[index]
  if(current===index){show();return}
  box.classList.add('loading-photo')
  count.textContent='… / '+photos.length
  function select(){
   if(serial!==nonce)return
   current=index;image.src=url;image.loading='eager'
   image.classList.remove('arrive')
   image.style.setProperty('--travel',step>0?'10px':'-10px')
   requestAnimationFrame(()=>image.classList.add('arrive'))
   if(onMove)onMove(url)
   show()
  }
  if(index===0&&cover.startsWith('data:')){select();return}
  const probe=new Image()
  probe.referrerPolicy='no-referrer'
  const timer=setTimeout(()=>failed(),8500)
  function failed(){
   clearTimeout(timer)
   if(serial!==nonce)return
   nonce++;probe.onload=probe.onerror=null
   if(index===0){wanted=current;show();return}
   photos.splice(index,1)
   if(current>index)current--
   wanted=step>0?index-1:index;show()
   if(photos.length>1)move(step)
  }
  probe.onload=()=>{clearTimeout(timer);select()}
  probe.onerror=failed
  probe.src=url
 }
 box.addEventListener('keydown',e=>{
  if(e.key==='ArrowRight'||e.key==='ArrowLeft'){e.preventDefault();e.stopPropagation();move(e.key==='ArrowRight'?1:-1)}
 })
 box.addEventListener('pointerdown',e=>{
  if(!e.isPrimary||e.button!==0||e.target.closest('button')){pointer=null;return}
  pointer={id:e.pointerId,x:e.clientX,y:e.clientY}
  if(e.pointerType==='mouse')e.target.setPointerCapture?.(e.pointerId)
 })
 box.addEventListener('dragstart',e=>e.preventDefault())
 box.addEventListener('pointercancel',()=>pointer=null)
 box.addEventListener('pointerup',e=>{
  if(!pointer||e.pointerId!==pointer.id)return
  const dx=e.clientX-pointer.x,dy=e.clientY-pointer.y;pointer=null
  if(Math.abs(dx)>32&&Math.abs(dx)>Math.abs(dy)*1.3){
   ignoreUntil=performance.now()+430;move(dx<0?1:-1)
  }
 })
 box.addEventListener('click',e=>{
  if(performance.now()<ignoreUntil&&!e.target.closest('button')){e.stopImmediatePropagation();e.preventDefault()}
 },true)
 show()
 if(initial>0&&initial<photos.length){wanted=initial-1;move(1)}
}

document.addEventListener('DOMContentLoaded',()=>{
 const list=window.INITIAL?.listings||[]
 const index=new Map(list.map(l=>[l.id,l]))
 for(const row of document.querySelectorAll('#reading article[data-immo]')){
  const l=index.get(row.dataset.immo)
  if(!l)continue
  const box=row.querySelector('.heroimg')
  if(box&&l.photoSrc?.length>1)photoRail(box,l.photoSrc)
 }
})

})()
"""
