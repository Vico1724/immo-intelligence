from pathlib import Path
import market
import datetime,json,re,hashlib,sys,os,subprocess
root=Path(__file__).resolve().parent
os.chdir(root)
target=Path('outputs/Immo-Intelligence-V3.html')
first=not target.exists()
base=Path('outputs/Immo-Intelligence-V2.html') if first else target
html=base.read_text(encoding='utf8')
pre,data=html.split('window.INITIAL=',1)
data,post=data.split(';window.REGISTRY=',1)
d=json.loads(data)
from mobile import hydrate,serialize
saved=hydrate(html,d)
assert saved==html.count('<img data-cover=') and saved>0, 'Vérifier la version de la V3 et les miniatures' 
batch=json.loads(Path('work/daily.json').read_text(encoding='utf8'))
rows=batch['rows']
if Path('work/index.json').exists():
 rows.extend(json.loads(Path('work/index.json').read_text(encoding='utf8')))
assert not first
assert batch['ok'] and rows and batch['status']
from zoneinfo import ZoneInfo
try: tz=ZoneInfo('Europe/Paris')
except KeyError: tz=datetime.datetime.now().astimezone().tzinfo
now=datetime.datetime.now(tz).isoformat(timespec='minutes')
today=now[:10]
urls={s['url']:l for l in d['listings'] for s in l['sources']}
before=len(d['listings'])
for a in rows:
 url=a['url']
 assert re.fullmatch(r'https://www\.(?:leboncoin\.fr/ad/ventes_immobilieres/\d+|orpi\.com/annonce-vente-[a-zA-Z0-9._/-]+|century21\.fr/trouver_logement/detail/\d+/|iadfrance\.fr/annonce/[a-zA-Z0-9._/-]+|lesiteimmo\.com/acheter/appartement[a-zA-Z0-9._/-]+|fnaim\.fr/annonce-immobiliere/[a-zA-Z0-9._/-]+)',url)
 city=a['city']
 com=next(c for c in d['communes'] if c['name']==city)
 price=a['price']
 assert 50000<=price and a['surface']>=38 and a['rooms']>=3
 if url in urls:
  l=urls[url]
  if a.get('observed'):continue
  market.update(l,a,today)
  if a.get('photo') and not l.get('photoSrc'):l['photoSrc']=[a['photo']]
  if len(a.get('photos',[]))>len(l.get('photoSrc') or []) and a['photos'][0].split('?')[0]==(l.get('photoSrc') or [''])[0].split('?')[0]:
   l['photoSrc']=a['photos']
   l['photoN']=len(l['photoSrc'])
  if l.get('watch'):
   l['lastSeen']=today
   if price!=l['price'] and a.get('live'):
    l['events'].append(dict(t='prix',d=today,a=l['price'],b=price))
    l['priceHistory'].append([today,price])
    l['price']=l['sources'][0]['price']=price
  continue
 if a.get('unavailable'):continue
 id='w'+hashlib.sha256(url.encode()).hexdigest()[:14]
 source=a['source']
 l=dict(id=id,watch=source,title=f"{a['type'].capitalize()} {a['rooms']} pièces à {city}",city=city,cp=a.get('cp'),insee=com['insee'],district=a.get('district'),surface=a['surface'],rooms=a['rooms'],bedrooms=a.get('bedrooms'),type=a['type'],price=price,profiles=['maison' if a['type']=='maison' else 'appart'],sources=[dict(src=source,url=url,id=id,price=price)],status='active',firstSeen=today,lastSeen=today,priceHistory=[[today,price]],events=[dict(d=today,t='repérée')],locPrecision='city',locMethod='Commune uniquement',lat=None,lon=None,photoSrc=a.get('photos') or ([a['photo']] if a.get('photo') else []),photoN=len(a.get('photos') or []) or int(bool(a.get('photo'))),description='Fiche issue de la veille. Vérifier la disponibilité, les caractéristiques et le prix auprès de la source.',f=dict(ext={k:True for k in ['balcon','terrasse','jardin'] if a.get(k)},parking={'closed':True} if a.get('garage') else {},bedrooms=a.get('bedrooms'),floor={'floor':a.get('floor')},works={},flags=[]))
 market.update(l,a,today)
 matches=[x['id'] for x in d['listings'] if x['status']=='active' and x['city']==city and x['price']==price and x['type']==l['type'] and x['rooms']==l['rooms'] and abs((x['surface'] or 0)-l['surface'])<1]
 if matches:l['maybeDup']=matches
 d['listings'].append(l)
 urls[url]=l
d['watchDate']=now
checks=Path('work/review.json')
observations=json.loads(checks.read_text()) if checks.exists() else {}
for l in d['listings']:
 entry=observations.get(l['id'])
 if not entry or l.get('sourceCheck','')>'2026-12-28':continue
 if entry.get('works'):
  market.update(l,dict(works=True),today)
 for k in ('sourceCheck','checkNote','verifiedSource','linkGone','warning','risk'):
  if k in entry:l[k]=entry[k]
market.comparisons(d,today)
for name in batch['status']:
 count=sum(l.get('watch')==name for l in d['listings'])
 d['sources']=[s for s in d['sources'] if s['name']!=name]
 d['sources'].append(dict(name=name,count=count,ok=name in batch['ok'] or first,method=batch['status'][name],lastRun=now))
from rating import rate
d['dailyStatus']=batch['status']
d['addedToday']=sum(x['firstSeen'][:10]==today for x in d['listings'])
choices=[]
for x in d['listings']:
 old=x.pop('rankPick',None)
 if old and x.get('pickNote') and not x.get('autoPick'):x['manualPick']=True
 if x['status']!='active':continue
 rr=rate(x)
 if rr['restriction']:x['pickNote']=rr['restriction']
 if not market.recent(x,today,14) or not rr['eligible'] or (not x.get('manualPick') and rr['grade']=='B' and rr['score']<65):continue
 choices.append((('ABN'.index(rr['grade']),not x.get('manualPick'),-rr['score'],x['price']),x))
for n,x in market.purchases(choices):
 x['rankPick']=n
 if not x.get('manualPick'):
  x.update(autoPick=True,pickTitle='Selon tes critères',pickNote='Vérifier la disponibilité, les charges et les places privatives.')
from pictures import cache
cache(d)
html=pre+'window.INITIAL='+serialize(d)+';window.REGISTRY='+post
from mobile import mobile
html=mobile(html,d)
assert html.count('<img data-cover=')>=saved
print('Visuels conservés',saved,'total',html.count('<img data-cover='))
tmp=Path('work/candidate.html')
tmp.write_text(html,encoding='utf8')
assert len({x['id'] for x in d['listings']})==len(d['listings'])
qa=subprocess.run(['node','work/check.js'],capture_output=True,encoding='utf8')
if qa.returncode:raise ValueError(qa.stderr[-1100:])
assert int(qa.stdout.strip().splitlines()[-1])==sum(l['status']=='active' for l in d['listings']),qa.stdout
os.replace(tmp,target)
assert target.read_text(encoding='utf8')==html
print('OK',now,len(d['listings'])-before,'ajouts',qa.stdout.strip(),sum(bool(x.get('maybeDup')) for x in d['listings'] if x.get('watch')),'doublons possibles')