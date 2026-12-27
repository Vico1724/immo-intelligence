"""Pages publiques des appartements. Seules les métadonnées des biens sont retenues."""
import time,re,json,unicodedata,subprocess
from urllib.parse import urljoin,urlsplit
from urllib.robotparser import RobotFileParser
from pathlib import Path
from bs4 import BeautifulSoup
ORIGINS={'iad':'https://www.iadfrance.fr','LeSiteImmo':'https://www.lesiteimmo.com','FNAIM':'https://www.fnaim.fr'}
IMAGES={'images.iadfrance.fr','www.lesiteimmo.com','media.studio-net.fr','imagesv2.fnaim.fr'}
AGENT='ImmoPersonnel/1.0'
def slug(t):return re.sub('[^a-z0-9]+','-',unicodedata.normalize('NFKD',t.lower()).encode('ascii','ignore').decode()).strip('-')
def txt(e):return ' '.join(e.get_text(' ',strip=True).split()) if e else ''
def number(pattern,t):
 m=re.search(pattern,t,re.I)
 return int(m[1].replace(' ','')) if m else 0
def bad(t):
 return bool(re.search(r'\b(?:viager|usufruit|nue.propriété|enchères?|vente interactive|bail réel|investissement locatif occupé|vendu (?:déjà )?(?:loué|occupé)|actuellement loué|sous (?:compromis|offre|promesse)|résidence (?:étudiante|de tourisme)|locataire en place|vente à terme|bail commercial|quote.part indivise|bordereau de participation)\b',t,re.I))
def facts(row,t):
 if re.search(r'\b(?:la )?tourte[l]+e?\b|\bcharrel\b',t,re.I) and row['city']=='Aubagne':
  row['district']='Le Charrel' if 'charrel' in t.lower() else 'La Tourtelle'
 n=number(r'(?:copropri[ée]t[ée](?: (?:de|composée de|comprenant|comptant))?|nombre de lots(?: de la copropriété)? ?[:=]?)\s*(\d{1,4})\s*(?:lots?|[.,;]|$)',t)
 n=n or number(r'(?:Nb|Nombre) de lots\s*:\s*(\d{1,4})\b',t)
 monthly=number(r'charges mensuelles\s*:\s*(\d+)\s*€',t)
 if 1<=monthly<=900:row['charges']=monthly*12
 if n:row['lots']=max(n,row.get('lots',0))
 elif re.search(r'\b(?:sans|hors|pas de) copropri[ée]t[ée]\b',t,re.I) and not re.search(r'(?:sans|hors) copropriété de|en copropriété|copropriété de \d',t,re.I):row['independent']=True
 if re.search(r'\bsouplex\b|\bplateau (?:brut|à aménager)',t,re.I):row['risk']='Surface à vérifier, sous-sol ou plateau'
 if re.search(r'une chambre et .{0,95}mezzanine|alcôve (?:faisant office|en guise) de chambre|transformer le logement en T3|possibilité de (?:le )?transformer en T3',t,re.I):row['risk']='Deuxième chambre à créer ou à vérifier'
 if re.search(r'\bterrasse (?:commune|collective|partagée)',t,re.I):row['common']=True
 if re.search(r'\bloué(?:e)? (?:en direct|à |depuis|actuellement|jusqu|[0-9])|\bbail en cours|occupé par un locataire',t,re.I):row['unavailable']=True
 if re.search(r'\b(?:prévoir (?:des )?travaux|nécessite(?:ra)? une modernisation|potentiel de rénovation|nécessitant une rénovation|rénover intégralement|travaux de (?:modernisation|rafra[iî]chissement|remise en état)|travaux sont à prévoir)\b',t,re.I):row['works']=True
 if re.search(r'\b(travaux (?:importants |lourds )?à prévoir|à rénover|rénovation complète à prévoir|à réhabiliter)\b',t,re.I) and not re.search(r'(?:sans|pas de|aucuns?|ni) travaux à prévoir',t,re.I):row['works']=True
 for tag in ('terrasse','balcon','garage','jardin'):
  if re.search(r'\b'+tag+r'\b',t,re.I) and not re.search(r'(sans|pas de|aucun|possibilité de) [^.,]{0,20}'+tag,t,re.I):row[tag]=True
 if re.search('parking collectif|stationnement collectif|parking commun',t,re.I):row['shared']=True
 else:
  p=number(r'\b([12]) places? (?:de (?:parking|stationnement) )?privati(?:ves?|fs?)\b',t)
  if p:row['private']=p
 return row
def page(src,city,cp):
 s=slug(city)
 return ORIGINS[src]+{'iad':f'/annonces/{s}-{cp}/vente/appartement','LeSiteImmo':f'/acheter/appartement/{s}-{cp}','FNAIM':f'/liste-annonces-immobilieres/17-acheter-appartement-{s}-{cp}.htm'}[src]
def parse(src,card,city,cp):
 base=ORIGINS[src]
 loc=slug(city)+'-'+cp
 link=card.select_one('a[href^="'+{'iad':'/annonce/','LeSiteImmo':'/acheter/appartement','FNAIM':'/annonce-immobiliere/'}[src]+'"]')
 if not link:return
 path=link['href'].split('?')[0]
 if not re.fullmatch(r'/[a-zA-Z0-9_./-]+',path) or '..' in path:return
 info=txt(card)
 if src=='FNAIM':
  if not path.endswith('/17-acheter-appartement-'+loc+'.htm'):return
  summary=txt(card.h3)
  info=' '.join(txt(card.select_one(q)) for q in ['h3','.annonce_criteres','.description'])
  cost=txt(card.select_one('p.price'))
 elif src=='iad':
  if not re.search('/annonce/(?:appartement|duplex|triplex|loft)-vente-.+-'+re.escape(slug(city))+'-',path) or cp not in info:return
  summary=info
  cost=next((' '.join(x.split()) for x in card.stripped_strings if '€' in x),'')
 else:
  if not re.fullmatch(r'/acheter/appartement[^/]*/'+loc+r'/\d+/?',path):return
  summary=' '.join(x for x in card.stripped_strings if re.fullmatch(r'\d{1,3}(?:[.,]\d+)?\s*(?:m²|pièces?)',x,re.I))
  cost=next((' '.join(x.split()) for x in card.stripped_strings if '€' in x),'')
 price=number(r'\b(\d{1,3}(?: \d{3})+|\d{5,}) *€',cost)
 rooms=number(r'\b(\d{1,2}) *pièces?',summary)
 match=re.search(r'\b(\d{1,3}(?:[.,]\d+)?) *m²',summary)
 area=float(match[1].replace(',','.')) if match else 0
 if not(50000<=price and 38<=area<600 and 3<=rooms<=20) or bad(info):return
 photos=[]
 for img in card.select('img'):
  u=urljoin(base,img.get('data-src') or img.get('src') or '')
  if src=='iad' and u.startswith(('https://images.iadfrance.fr/photos/realestate/','https://images.iadfrance.fr/property/broadcast/')):u=re.sub('width=[0-9]+','width=800',u)
  elif src=='LeSiteImmo' and u.startswith(base+'/api/listing-image/'+path.rstrip('/').split('/')[-1]+'/'):u=u.split('?')[0]+'?w=768&h=576&q=70'
  elif src=='FNAIM' and u.startswith('https://imagesv2.fnaim.fr/images'):pass
  else:continue
  if u not in photos:photos.append(u)
 row=dict(city=city,cp=cp,price=price,surface=area,rooms=rooms,type='appartement',source=src,url=base+path,live=True,photos=photos)
 if photos:row['photo']=photos[0]
 beds=number(r'\b(\d+) chambres?',summary if src=='iad' else info)
 if 1<=beds<rooms:row['bedrooms']=beds
 return facts(row,info)
def download(url):
 p=subprocess.run(['curl','-s','-A',AGENT,'--max-filesize','7500000','--max-time','14','-w','%{http_code}',url],capture_output=True,timeout=18)
 if p.stdout[-3:] in (b'403',b'429'):raise PermissionError
 return p.stdout[:-3] if not p.returncode and p.stdout[-3:]==b'200' else b''
def pages(src,towns,local=False,known=None):
 base=ORIGINS[src]
 start=time.monotonic()
 good=0;rows={};seen=set()
 key={'iad':'iad','LeSiteImmo':'lc','FNAIM':'fna'}[src]
 try:
  rules=(Path(key+'bot').read_bytes() if local else download(base+'/robots.txt')).decode('utf8','replace')
  if 'user-agent:' not in rules.lower():raise PermissionError
  robot=RobotFileParser();robot.parse(rules.splitlines())
  for town in towns:
   city,cp=town['name'],town['cp'][0]
   root=page(src,city,cp)
   url=root
   for num in range(1,5):
    if time.monotonic()-start>275 or not robot.can_fetch(AGENT,url) or url in seen:break
    seen.add(url)
    if local:
     path=Path('cache')/(key+town['insee']+'-'+str(num))
     if not path.exists():break
     raw=path.read_bytes()
    else:
     time.sleep(max(1,robot.crawl_delay(AGENT) or 0))
     raw=download(url)
    if not raw:break
    doc=BeautifulSoup(raw,'html.parser')
    cards=doc.select('ul.liste li.item' if src=='FNAIM' else 'article')
    if not cards:break
    good+=1
    for card in cards:
     row=parse(src,card,city,cp)
     if row:rows[row['url']]=row
    n=doc.select_one('link[rel=next]') or next((a for a in doc.select('a[href]') if a.get_text(strip=True)==str(num+1) and ('?page=' in a['href'] or '-page-' in a['href'])),None)
    if not n:break
    url=urljoin(url,n['href'])
    if not url.startswith(root.split('.htm')[0]) or urlsplit(url).netloc!=urlsplit(base).netloc:break
  import hashlib
  checked=0
  for row in sorted(rows.values(),key=lambda x:x['price']):
   url=row['url']
   if row['price']>245000 or not robot.can_fetch(AGENT,url):continue
   prior=(known or {}).get(url)
   if prior and prior['price']==row['price'] and prior.get('checkedOn') and time.time()-prior['checkedOn']<86400:
    row['examined']=True
    continue
   if local:
    path=Path('cache')/('det'+hashlib.sha256(url.encode()).hexdigest()[:10])
    if not path.exists():continue
    raw=path.read_bytes()
   else:
    if checked>=24 or time.monotonic()-start>375:break
    time.sleep(max(1,robot.crawl_delay(AGENT) or 0))
    raw=download(url);checked+=1
   if raw:enrich(row,BeautifulSoup(raw,'html.parser'))
   if row.get('examined'):row['checkedOn']=int(time.time())
 except (PermissionError,subprocess.TimeoutExpired):pass
 return src,list(rows.values()),f'{good} pages · {len(rows)} offres' if good else 'Accès indisponible'


def enrich(row,doc):
 src=row['source']
 if src=='iad':
  t=txt(doc.select_one('.line-clamp-8'))
  for label in doc.select('dt'):
   if txt(label).lower()=='nombre de lots':
    n=number(r'^(\d+)',txt(label.find_next_sibling('dd')))
    if n:row['lots']=n
 elif src=='FNAIM':
  t=txt(doc.select_one('.fiche .description'))+' '+txt(doc.select_one('.copro-infos'))
  n=number(r'Nombre de lots\s*:?\s*(\d+)',t)
  if n:row['lots']=n
 elif src=='LeSiteImmo':
  t=txt(doc.select_one('.max-w-prose'))
 else:
  t=txt(doc.select_one('main') or doc)[:4500]
 if len(t)<80:return
 facts(row,t)
 row['examined']=True
 if bad(t) or re.search(r'déjà (?:vendu|loué)|ce bien est vendu|annonce (?:expirée|supprimée)|location en cours|idéal investisseur.{0,50}loué',t,re.I):row['unavailable']=True
 if re.search(r'prix (?:est )?négociable|ouvert(?:s|e)? à (?:la )?négociation',t,re.I):row['negotiable']=True
 if src=='LeSiteImmo' and row.get('photos'):
  photos=row['photos']
  keys={urlsplit(p).path.split('/')[-1] for p in photos}
  for img in doc.select('img'):
   u=img.get('src') or ''
   if not u.startswith('https://media.studio-net.fr/biens/'+row['url'].rstrip('/').split('/')[-1]+'/'):continue
   key=urlsplit(u).path.split('/')[-1]
   if key not in keys and len(photos)<12:
    keys.add(key);photos.append(u.split('?')[0]+'?w=704&h=458&q=80')

