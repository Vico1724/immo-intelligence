"""Instantanés chiffrés. Une photo inchangée n'est pas réécrite dans Git."""
import os,base64,gzip,hashlib,json,re,sys,io
from pathlib import Path
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from PIL import Image


site=Path('site')
target=Path('outputs/Immo-Intelligence-V3.html')
pattern=re.compile(r'(<img data-cover="[a-zA-Z0-9_-]+" src=")(data:image/(?:jpeg|webp);base64,[A-Za-z0-9+/=]+)(")')
def cipher():
 key=base64.urlsafe_b64decode(os.environ['IMMO_KEY'].strip()+'==')
 assert len(key)==32
 return AESGCM(key)
def encrypt(x):
 raw=gzip.compress(json.dumps(x,ensure_ascii=False,separators=(',',':')).encode(),compresslevel=5)
 iv=os.urandom(12)
 return iv+cipher().encrypt(iv,raw,None)
def read(raw):
 return json.loads(gzip.decompress(cipher().decrypt(raw[:12],raw[12:],None)))
def digest(b):return hashlib.sha256(b).hexdigest()
def unpack():
 raw=(site/'app.bin').read_bytes()
 assert digest(raw)==(site/'version.txt').read_text().strip()
 db=read(raw);imgs={}
 for f in db['packs']:
  assert re.fullmatch('[a-f0-9]{64}',f)
  block=(site/(f+'.bin')).read_bytes()
  assert digest(block)==f
  imgs.update(read(block))
 html=re.sub(r'@@PHOTO([a-f0-9]{64})@@',lambda m:imgs[m[1]],db['html'])
 return html,imgs,db['packs']
def pack(html):
 _,prev,files=unpack() if (site/'app.bin').exists() else ('',{},[])
 extra={}
 def extract(m):
  name=digest(m[2].encode())
  if name not in prev:extra[name]=m[2]
  return m[1]+'@@PHOTO'+name+'@@'+m[3]
 body=pattern.sub(extract,html)
 if extra:
  blob=encrypt(extra);f=digest(blob)
  (site/(f+'.bin')).write_bytes(blob)
  files.append(f)
 blob=encrypt(dict(html=body,packs=files,imports=['index-20261228'] if Path('index-20261228.bin').exists() else [],preferences=json.loads(Path('work/preferences.json').read_text())))
 (site/'app.bin').write_bytes(blob)
 (site/'version.txt').write_text(digest(blob))
 assert html==unpack()[0]
def check(html,legacy=False):
 from rating import rate
 from mobile import hydrate
 d=json.loads(html.split('window.INITIAL=')[1].split(';window.REGISTRY=')[0]);hydrate(html,d)
 rows=[l for l in d['listings'] if l['status']=='active']
 covers={x['id']:x['cover'] for x in rows if x.get('cover')}
 for pic in covers.values():Image.open(io.BytesIO(base64.b64decode(pic.split(',')[1]))).load()
 articles={k:c.split() for c,k in re.findall(r'<article class="([^"]+)" data-immo="([^"]+)"',html)}
 assert set(articles)=={x['id'] for x in rows}
 from datetime import date,timedelta
 day=d['watchDate'][:10];start=(date.fromisoformat(day)-timedelta(days=6)).isoformat()
 assert '<time datetime="'+day+'">' in html
 for k,label,fn in [('day','Du jour',lambda x:x['firstSeen'][:10]==day),('week','7 jours',lambda x:start<=x['firstSeen'][:10]<=day),('picks','Sélection',lambda x:x.get('rankPick') and (legacy or rate(x)['grade']!='M')),('smallhome','Maisons',lambda x:x['type']=='maison')]:
  assert f'<label for="ii{k}">{label}' in html and f'#ii{k}:checked~.results article:not(.{k})' in html
  assert {x['id'] for x in rows if fn(x)}=={i for i,c in articles.items() if k in c}
 print(day,len(rows),len(covers))
 return covers,{(l['id'],a['url']) for l in rows for a in l['sources']}
# Vue de lecture indépendante. Elle ne contient ni clé principale ni préférences.
def view_key():
 import hmac
 master=base64.urlsafe_b64decode(os.environ['IMMO_KEY'].strip()+'==')
 return hmac.digest(master,b'immo/partage/catalogue-v1','sha256')

def view_html(html):
 import mobile,rating
 prev=mobile.CAP,rating.CAP,mobile.EXCLUDED,rating.EXCLUDED
 try:
  mobile.CAP=rating.CAP=200000
  # Les exclusions s’appliquent aussi aux recommandations partagées.
  return filtered_view(html)
 finally:
  mobile.CAP,rating.CAP,mobile.EXCLUDED,rating.EXCLUDED=prev

def filtered_view(html):
 from mobile import hydrate,serialize,mobile
 from rating import rate
 from urllib.parse import urlsplit
 prior,tail=html.split('window.INITIAL=',1)
 payload,after=tail.split(';window.REGISTRY=',1)
 original=json.loads(payload)
 hydrate(html,original)
 d={k:original[k] for k in ('generatedAt','watchDate','communes','addedToday')}
 d.update(destination={},searches=[],sources=[],notes={'dvf':'Comparaisons selon les données DVF disponibles.','trajet':'Trajets personnels masqués.'},listings=[],dailyStatus={k:v for k,v in original.get('dailyStatus',{}).items() if k in ('iad','LeSiteImmo','FNAIM','Century 21','Orpi')})
 from apartments import IMAGES
 fields='market indexed sourceCheck risk warning comparePick checkNote verifiedSource id title type price priceMax surface land rooms bedrooms floor floors city cp insee district address lat lon locPrecision locRadius locMethod description seller published modified dpe ges energy charges lots coproProcedure year feesTo priceDropped neuf declared profiles priceHigh status lastSeen firstSeen priceHistory events f copro dvf photoCount photoN cover plan area stale locLabel maybeDup watch locFromDistrict linkGone noVisual unchecked'.split()
 for item in original['listings']:
  if item['status']!='active':continue
  l={k:item[k] for k in fields if k in item}
  if item.get('reviewStatus')=='Sans copro annoncée':l['reviewStatus']='Sans copro annoncée'
  if l.get('description'):
   l['description']=re.sub(r'https?://\S+|[\w.%+-]+@[\w.-]+\.[a-z]{2,}|(?<!\d)(?:(?:\+33|0033)\s*\(?(?:0\)?)?|0)[1-9](?:[. -]?\d{2}){4}(?!\d)','',l['description'],flags=re.I)
  l['photoSrc']=[p for p in (item.get('photoSrc') or []) if p.startswith('https://') and urlsplit(p).netloc in IMAGES|{'file.bienici.com','lh3.googleusercontent.com','img.leboncoin.fr','img.paruvendu.fr','cdnihddipa.cloudimg.io','cutjhqvjma.cloudimg.io','www.century21.fr'}]
  l['sources']=[]
  for s in item['sources']:
   u=urlsplit(s['url'])
   if u.scheme!='https' or u.username or u.query or u.fragment or u.netloc.startswith('click.') or not re.fullmatch('[a-z0-9.-]+',u.netloc):continue
   l['sources'].append(dict(src=s['src'].split(' (')[0],url=s['url'],price=s.get('price') or l['price']))
  if not l['sources']:
   l['sources']=[dict(src='Recherche SeLoger',url='https://www.seloger.com/',price=l['price'])]
   l['imageNote']='Lien personnel retiré, disponibilité à vérifier'
  d['listings'].append(l)
 candidates=[]
 for x in d['listings']:
  r=rate(x)
  if r['restriction']:x['pickNote']=r['restriction']
  import market
  if r['eligible'] and market.recent(x,d['watchDate'][:10],14):candidates.append(('ABN'.index(r['grade']),-r['score'],(x.get('f',{}).get('works') or {}).get('level') or 0,x['price'],x['id'],x))
 import market
 for i,l in market.purchases([(t[:-1],t[-1]) for t in candidates]):
  l.update(rankPick=i,pickTitle='Selon le barème ABNM',pickNote='Contrôler le prix, les travaux et les charges.')
 clean=mobile(prior+'window.INITIAL='+serialize(d)+';window.REGISTRY='+after,d)
 clean=re.sub(r'^\s*L\.marker\(\[dst\.lat, dst\.lon\].*$', '',clean,flags=re.M)
 clean=re.sub(r'<div><span class="dot" style="background:#0c1a21[^<]*</span>[^<]+</div>','',clean)
 clean=re.sub(r'const prompt = `Tu es un chasseur.*','const prompt = `Analyse ce bien sur la base de ses caractéristiques et des ventes disponibles. ${JSON.stringify(facts)}`;',clean)
 clean=re.sub(r'await sample\(`Acheteur : .*?Compare ces biens','await sample(`Compare ces biens',clean)
 employer=original['destination']['label'].split()[0]
 if len(employer)>3:clean=clean.replace(employer,'la destination')
 clean=clean.replace('du travail*','de trajet*')
 clean=clean.replace('localStorage.getItem(k)',"localStorage.getItem('partage/'+k)").replace('localStorage.setItem(k,',"localStorage.setItem('partage/'+k,")
 clean=clean.replace("Object.keys(localStorage)","Object.keys(localStorage).filter(k=>k.startsWith('partage/')).map(k=>k.slice(8))")
 clean=re.sub(r'budget: [0-9]{6},','budget: 200000,',clean).replace('Repère fixe de sélection','Barème commun. Repère fixe de sélection')
 clean=re.sub(r'<label[^>]*for="iicloseby"[^>]*>[^<]*</label>','',clean)
 clean=clean.replace("text: 'Voir l\\'annonce sur ' + srcName(sr.src)","text: (sr.src==='Recherche SeLoger'?'Accès au site · ':'Voir l\\'annonce sur ') + srcName(sr.src)")
 clean=clean.replace('Sélection recalculée à chaque collecte.','Vue partagée. Les favoris et les notes restent dans ce navigateur.').replace('Trajet 10,','Trajet non partagé (0/10),')
 assert not re.search(r'click\.by\.seloger|@(?:gmail|outlook|hotmail)\.',clean,re.I)
 assert original['destination']['label'] not in clean
 assert not original['destination']['label'].split(',')[0] in clean
 assert all('trajet' not in x for x in d['listings'])
 return clean
def share(html):
 box=AESGCM(view_key())
 def seal(obj):
  iv=os.urandom(12)
  return iv+box.encrypt(iv,gzip.compress(json.dumps(obj,ensure_ascii=False,separators=(',',':')).encode(),compresslevel=5),None)
 def unseal(raw):
  return json.loads(gzip.decompress(box.decrypt(raw[:12],raw[12:],None)))
 path=site/'partage.bin'
 packs=[]
 known=set()
 if path.exists():
  try:
   for name in unseal(path.read_bytes())['packs']:
    assert re.fullmatch('[0-9a-f]{64}',name)
    blob=(site/(name+'.bin')).read_bytes()
    assert digest(blob)==name
    known.update(unseal(blob))
    packs.append(name)
  except Exception:
   known.clear()
   packs=[]
 extra={}
 def extract(m):
  name=digest(m[2].encode())
  if name not in known:extra[name]=m[2]
  return m[1]+'@@PHOTO'+name+'@@'+m[3]
 source=view_html(html)
 body=pattern.sub(extract,source)
 if extra:
  blob=seal(extra)
  name=digest(blob)
  (site/(name+'.bin')).write_bytes(blob)
  packs.append(name)
 assert set(re.findall(r'@@PHOTO([a-f0-9]{64})@@',body))<=known|set(extra)
 data=dict(html=body,packs=packs,version=(site/'version.txt').read_text().strip())
 path.write_bytes(seal(data))
 assert unseal(path.read_bytes())==data
 print('Vue de lecture contrôlée',body.count('data-immo="'),len(packs))

if __name__=='__main__':
 if sys.argv[1]=='restore':
  Path('work/preferences.json').write_text(json.dumps(read((site/'app.bin').read_bytes())['preferences']))
  seed=Path('index-20261228.bin')
  if seed.exists() and 'index-20261228' not in read((site/'app.bin').read_bytes()).get('imports',[]):
   Path('work/index.json').write_text(json.dumps(read(seed.read_bytes())))
  checks=Path('review-20261228.bin')
  if checks.exists():
   Path('work/review.json').write_text(json.dumps(read(checks.read_bytes())))
  target.parent.mkdir(exist_ok=True)
  target.write_text(unpack()[0],encoding='utf8')
 elif sys.argv[1]=='save':
  html=target.read_text(encoding='utf8');pics,urls=check(html)
  if (site/'app.bin').exists():
   old,links=check(unpack()[0],True)
   assert old.items()<=pics.items() and links<=urls
  pack(html)
  share(html)
 else:raise ValueError()
