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
 blob=encrypt(dict(html=body,packs=files,preferences=json.loads(Path('work/preferences.json').read_text())))
 (site/'app.bin').write_bytes(blob)
 (site/'version.txt').write_text(digest(blob))
 assert html==unpack()[0]
def check(html):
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
 for k,label,fn in [('day','Du jour',lambda x:x['firstSeen'][:10]==day),('week','7 jours',lambda x:start<=x['firstSeen'][:10]<=day),('picks','Sélection',lambda x:x.get('rankPick') and rate(x)['grade']!='M'),('smallhome','Maisons',lambda x:x['type']=='maison')]:
  assert f'<label for="ii{k}">{label}' in html and f'#ii{k}:checked~.results article:not(.{k})' in html
  assert {x['id'] for x in rows if fn(x)}=={i for i,c in articles.items() if k in c}
 print(day,len(rows),len(covers))
 return covers,{(l['id'],a['url']) for l in rows for a in l['sources']}
if __name__=='__main__':
 if sys.argv[1]=='restore':
  Path('work/preferences.json').write_text(json.dumps(read((site/'app.bin').read_bytes())['preferences']))
  target.parent.mkdir(exist_ok=True)
  target.write_text(unpack()[0],encoding='utf8')
 elif sys.argv[1]=='save':
  html=target.read_text(encoding='utf8');pics,urls=check(html)
  if (site/'app.bin').exists():
   old,links=check(unpack()[0])
   assert old.items()<=pics.items() and links<=urls
  pack(html)
 else:raise ValueError()
