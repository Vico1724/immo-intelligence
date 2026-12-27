"""Public listing covers only. No account, tracking link or form submission."""
import base64,io,json,re,subprocess,time,shutil
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from urllib.parse import urlparse,urljoin
from urllib.request import build_opener,HTTPRedirectHandler,Request
from urllib.error import HTTPError
sites={'www.leboncoin.fr':r'/ad/ventes_immobilieres/\d+','www.orpi.com':r'/annonce-vente-[a-zA-Z0-9._/-]+','www.century21.fr':r'/trouver_logement/detail/\d+/','www.pap.fr':r'/annonces/[a-zA-Z0-9_-]+'}
from apartments import IMAGES
photos=IMAGES|{'file.bienici.com','lh3.googleusercontent.com','img.paruvendu.fr','storage.gra.cloud.ovh.net','img.leboncoin.fr','www.century21.fr','cutjhqvjma.cloudimg.io','cdnihddipa.cloudimg.io','www.orpi.com','cdn.pap.fr','static.pap.fr'}
def approved(url,hosts):
 p=urlparse(url)
 return p.scheme=='https' and p.netloc in hosts and not any(ord(c)<32 for c in url)
class Direct(HTTPRedirectHandler):
 def redirect_request(self,*args):return None
def read(url,hosts):
 for n in range(4):
  if not approved(url,hosts):return b''
  if shutil.which('curl'):
   c=subprocess.run(['curl','-q','-fs','--proto','=https','--max-time','7','--max-filesize','7000000','-w','\n%{http_code}\n%{redirect_url}','--',url],capture_output=True,timeout=9)
   if c.returncode:return b''
   raw,status,nexturl=c.stdout.rsplit(b'\n',2)
   if status==b'200':return raw
   if status not in (b'301',b'302',b'303',b'307',b'308'):return b''
   url=nexturl.decode()
  else:
   try:
    with build_opener(Direct).open(Request(url),timeout=7) as r:return r.read(7000001)
   except HTTPError as err:
    if err.code not in (301,302,303,307,308):return b''
    url=urljoin(url,err.headers['Location'])
 return b''
class Tags(HTMLParser):
 def __init__(self):
  super().__init__();self.meta={}
 def handle_starttag(self,t,a):
  a=dict(a)
  if t=='meta':self.meta[a.get('property')]=a.get('content','')
def discover(l):
 url=l['sources'][0]['url'];p=urlparse(url)
 if p.netloc=='www.leboncoin.fr':return []
 if p.netloc not in sites or not re.fullmatch(sites[p.netloc],p.path):return []
 raw=read(url,{p.netloc})
 if not raw or len(raw)>7000000:return []
 text=raw.decode('utf8','replace')
 meta=Tags();meta.feed(text)
 canon=urlparse(meta.meta.get('og:url',''))
 if canon.netloc!=p.netloc or canon.path.rstrip('/')!=p.path.rstrip('/'):return []
 pic=meta.meta.get('og:image','')
 if not approved(pic,photos):return []
 if p.netloc=='www.century21.fr' and '/imagesBien/' not in pic:return []
 if p.netloc=='www.leboncoin.fr':
  if urlparse(pic).netloc!='img.leboncoin.fr':return []
  match=re.search(r'id="__NEXT_DATA__"[^>]*>(.*?)</script>',text)
  if match:
   ad=json.loads(match[1])['props']['pageProps']['ad']
   if str(ad['list_id'])!=p.path.split('/')[-1]:return []
   urls=[x for x in ad['images'].get('urls_large',[]) if approved(x,{'img.leboncoin.fr'})]
   if urls:return urls[:9]
 return [pic]
def fetch(l):
 try:
  from PIL import Image,ImageOps,features
  if not l.get('photoSrc'):
   l['photoSrc']=discover(l)
   l['photoN']=len(l['photoSrc'])
  for url in l['photoSrc'][:2]:
   try:
    raw=read(url,photos)
    if not raw or len(raw)>7000000:continue
    with Image.open(io.BytesIO(raw)) as im:
     if im.format not in ('JPEG','PNG','WEBP') or im.width*im.height>20000000 or im.width<200 or im.height<130:continue
     im.draft('RGB',(480,300))
     im=ImageOps.exif_transpose(im).convert('RGB')
     if im.height>im.width*1.35:
      im.thumbnail((380,285));l['plan']=True
     else:im=ImageOps.fit(im,(380,234),method=Image.Resampling.LANCZOS)
     f=io.BytesIO()
     fmt='webp' if features.check('webp') else 'jpeg'
     im.save(f,fmt.upper(),quality=58 if fmt=='webp' else 68)
     if f.tell()>55000:continue
     if url!=l['photoSrc'][0]:
      l['photoSrc'].remove(url);l['photoSrc'].insert(0,url)
     return 'data:image/'+fmt+';base64,'+base64.b64encode(f.getvalue()).decode()
   except Exception:continue
 except Exception:return
def cache(d):
 try:import PIL
 except ImportError:
  print('Miniatures indisponibles pour les nouvelles fiches, cache conservé')
  return
 items=[l for l in d['listings'] if l['status']=='active' and not l.get('cover') and not l.get('noVisual') and (l.get('photoSrc') or urlparse(l['sources'][0]['url']).netloc in (set(sites)-{'www.leboncoin.fr'}))]
 items.sort(key=lambda x:x['firstSeen'],reverse=True)
 items.sort(key=lambda x:(x.get('tried',''),x['type']!='appartement',x['price']>245000,x['price']))
 start=time.monotonic();total=0
 with ThreadPoolExecutor(max_workers=4) as pool:
  for i in range(0,min(72,len(items)),4):
   if time.monotonic()-start>90:break
   part=items[i:i+4]
   for l,b in zip(part,pool.map(fetch,part)):
    l['tried']=d['watchDate']
    if b:
     l['cover']=b
     total+=1
 print('Nouvelles miniatures intégrées',total)
