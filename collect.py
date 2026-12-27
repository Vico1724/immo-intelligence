"""Lecture publique limitée, sans connexion aux plateformes ni envoi de messages."""
import json,re,time,unicodedata,os,email,email.policy,imaplib
from email.utils import parseaddr
from datetime import datetime,timedelta
from pathlib import Path
from urllib.parse import urljoin,urlsplit
from urllib.robotparser import RobotFileParser
from concurrent.futures import ThreadPoolExecutor
import requests,apartments
from bs4 import BeautifulSoup
from pictures import approved,photos,sites
from zoneinfo import ZoneInfo
AGENT='ImmoPersonnel/1.0'
C='Century 21'
O='Orpi'
L='Leboncoin'
def slug(t):
 return re.sub('[^a-z0-9]+','-',unicodedata.normalize('NFKD',t.lower()).encode('ascii','ignore').decode()).strip('-')
def clean(s):return ' '.join(s.split())
def one(pattern,t):
 m=re.search(pattern,t,re.I)
 return m[1] if m else ''
def listing(source,link,t,city,cp,kind,pic=None,detail=''):
 u=urlsplit(link)
 host={O:'www.orpi.com',C:'www.century21.fr',L:'www.leboncoin.fr'}[source]
 if u.hostname!=host or not re.fullmatch(sites[host],u.path):return
 if re.search(r'viager|enchères|nue.propriété|vente interactive|bail réel solidaire|vendu loué|sous compromis',t+' '+detail,re.I):return
 price=int(one(r'(?<!\d)(\d{1,3}(?: \d{3})+|\d{5,}) *€',t).replace(' ','') or 0)
 area=float((one(r'(\d{1,3}(?:[.,]\d+)?) *m(?:²| *2)\b',t) or '0').replace(',','.'))
 rooms=int(one(r'(\d{1,2}) *pi[eè]ces?',t) or one(r'\b[TF](\d)\b',t) or 0)
 if not (50000<=price and 38<=area<600 and 3<=rooms<=20):return
 row=dict(city=city,cp=cp,price=price,surface=area,rooms=rooms,type=kind,source=source,url='https://'+host+u.path,live=source!=L)
 if pic and approved(pic,photos):row['photo']=pic
 if source in (O,C):
  apartments.facts(row,detail)
  if apartments.bad(detail):return
  beds=one(r'(\d+) chambres?',detail)
  if beds:row['bedrooms']=int(beds)
  for tag in ('terrasse','balcon','garage','jardin'):
   if re.search(r'\b'+tag+r'\b',detail,re.I) and not re.search(r'(sans|pas de|aucun) [^.,]{0,20}'+tag,detail,re.I):row[tag]=True
 return row
def parse(src,raw,city,cp,kind):
 doc=BeautifulSoup(raw,'html.parser')
 base='https://www.orpi.com' if src==O else 'https://www.century21.fr'
 for card in doc.select('article.c-estate-thumb' if src==O else '.c-the-property-thumbnail-with-content'):
  a=card.select_one('a[href*="annonce-vente-"]' if src==O else 'a[href*="/trouver_logement/detail/"]')
  if not a:continue
  if src==O:
   loc=card.select_one('.c-estate-thumb__infos__location')
   if not loc or slug(clean(loc.get_text()).split(' - ')[0].split(' (')[0])!=slug(city):continue
   price=card.select_one('.c-estate-thumb__price span.h4')
   if not price:continue
   t=clean(a.get_text()+' '+price.get_text())
  else:
   h=card.select_one('h3')
   if not h:continue
   t=clean(h.get_text())
   if not slug(t).startswith(slug(city)+'-'+cp[:2]+'-'):continue
  if kind not in t.lower():continue
  img=card.select_one('img')
  pic=urljoin(base,img.get('data-src') or img.get('src') or '') if img else ''
  if pic==base:pic=''
  row=listing(src,urljoin(base,a['href']),t,city,cp,kind,pic,clean(card.get_text(' ',strip=True)))
  if row:
   row['photos']=[row['photo']] if row.get('photo') else []
   yield row
def pages(src,towns,cached):
 rows=[]; good=attempts=0
 base='https://www.orpi.com' if src==O else 'https://www.century21.fr'
 session=requests.Session()
 session.headers['User-Agent']=AGENT
 def get(path):
  r=session.get(base+path,allow_redirects=False,timeout=(6,12))
  if r.status_code in (403,429):raise PermissionError
  return r.content.decode('utf8','replace') if r.status_code==200 else ''
 try:
  rules=get('/robots.txt')
  if 'user-agent:' not in rules.lower():raise PermissionError
  robot=RobotFileParser();robot.parse(rules.splitlines())
  for town in towns:
   city=town['name'];cp=town['cp'][0];name=slug(city)
   for kind in ('appartement','maison'):
    path=f'/annonces-immobilieres-{name}/vente-{kind}/' if src==O else f'/annonces/achat-{kind}/cpv-{cp}_{name}/'
    attempts+=1
    if not robot.can_fetch(AGENT,base+path):continue
    time.sleep(max(1,robot.crawl_delay(AGENT) or 0))
    try:
     raw=get(path)
     if src==C and 'c-the-property-thumbnail-with-content__col-right' not in raw:
      alt=f'/annonces/achat-{kind}/v-'+name.replace('-','+')+'/'
      if robot.can_fetch(AGENT,base+alt):
       time.sleep(max(1,robot.crawl_delay(AGENT) or 0));raw=get(alt)
     if not raw:continue
     result=list(parse(src,raw,city,cp,kind))
     if result or ('c-estate-thumb__infos' if src==O else 'c-the-property-thumbnail-with-content__col-right') in raw:good+=1
     rows.extend(result)
    except requests.RequestException:continue
  if src==O:
   todo=[r for r in rows if '--' in r.get('photo','') and r['url'] not in cached]
   todo.sort(key=lambda r:r['price'])
   if todo:
    pos=(int(time.time()//14400)*6)%len(todo)
    for row in (todo[:6]+(todo[6+pos:]+todo[6:6+pos])[:10]):
     if not robot.can_fetch(AGENT,row['url']):continue
     try:
      time.sleep(max(1,robot.crawl_delay(AGENT) or 0))
      doc=BeautifulSoup(get(urlsplit(row['url']).path),'html.parser')
      apartments.enrich(row,doc)
      prefix=row['photo'].split('--')[0]+'--'
      seen={row['photo'].split('?')[0]}
      for img in doc.select('img'):
       u=img.get('data-src') or img.get('src') or ''
       k=u.split('?')[0]
       if u.startswith(prefix) and approved(u,photos) and k not in seen:
        seen.add(k);row['photos'].append(u)
        if len(seen)>=18:break
     except requests.RequestException:continue
 except (PermissionError,requests.RequestException):pass
 return src,rows,f'{good}/{len(towns)*2} pages lues' if good else 'Accès indisponible'
def mailrows(raw,towns):
 doc=BeautifulSoup(raw,'html.parser')
 for a in doc.select('a[href]'):
  link=a['href'].replace('https://leboncoin.fr/','https://www.leboncoin.fr/')
  if not re.match(r'https://www\.leboncoin\.fr/ad/ventes_immobilieres/\d+',link):continue
  for box in [a]+list(a.parents)[:6]:
   if len({s['href'].split('?')[0] for s in box.select('a[href*="/ad/ventes_immobilieres/"]')})>1:break
   t=clean(box.get_text(' ',strip=True))
   if len(t)>700:break
   kind=one(r'\b(maison|appartement)\b',t).lower()
   if not kind:continue
   places=[c for c in towns if '-'+slug(c['name'])+'-' in '-'+slug(t)+'-']
   if len(places)!=1:continue
   place=places[0];img=box.select_one('img[src^="https://img.leboncoin.fr/"]')
   row=listing(L,link,t,place['name'],place['cp'][0],kind,img['src'] if img else '')
   if row:
    yield row
    break
def alerts(towns):
 user=os.getenv('IMMO_MAIL');pw=os.getenv('IMMO_MAIL_PASSWORD')
 if not user or not pw:return L,[],'Alertes e-mail non configurées'
 rows=[]
 try:
  with imaplib.IMAP4_SSL('imap.gmail.com',timeout=18) as m:
   m.login(user,pw)
   if m.select('INBOX',readonly=True)[0]!='OK':raise ValueError()
   since=(datetime.now()-timedelta(days=7)).strftime('%d-%b-%Y')
   status,ids=m.search(None,'SINCE',since,'FROM','"leboncoin.fr"')
   if status!='OK':raise ValueError()
   for n in ids[0].split()[-50:]:
    status,r=m.fetch(n,'(BODY.PEEK[]<0.1500000>)')
    if status!='OK':continue
    msg=email.message_from_bytes(r[0][1],policy=email.policy.default)
    if not re.fullmatch(r'(?:[\w-]+\.)*leboncoin\.fr',parseaddr(msg['From'])[1].split('@')[-1].lower()):continue
    for part in msg.walk():
     if part.get_content_type()=='text/html':rows.extend(mailrows(part.get_content(),towns))
  return L,rows,'Alertes lues · '+str(len(rows))+' fiches exploitables'
 except Exception:return L,[],'Lecture des alertes impossible'
def collect(d):
 with ThreadPoolExecutor(6) as pool:
  cached={s['url'] for x in d['listings'] if len(x.get('photoSrc') or [])>1 for s in x['sources']}
  jobs=[pool.submit(pages,s,d['communes'],cached) for s in (O,C)]+[pool.submit(alerts,d['communes'])]
  known={s['url']:x for x in d['listings'] for s in x['sources']}
  jobs.extend(pool.submit(apartments.pages,src,d['communes'],False,known) for src in apartments.ORIGINS)
  results=[job.result() for job in jobs]
 status={src:msg for src,_,msg in results}
 rows={x['url']:x for _,entries,_ in results for x in entries}
 print(status,len(rows),flush=True)
 if not rows:raise RuntimeError('Aucune fiche exploitable. Dernière publication conservée.')
 return dict(rows=list(rows.values()),ok=[s for s,r,_ in results if r],status=status)
if __name__=='__main__':
 html=Path('outputs/Immo-Intelligence-V3.html').read_text()
 d=json.loads(html.split('window.INITIAL=',1)[1].split(';window.REGISTRY=',1)[0])
 Path('work/daily.json').write_text(json.dumps(collect(d),ensure_ascii=False),encoding='utf8')
