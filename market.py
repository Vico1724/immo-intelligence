"""Comparaison indicative. DVF géolocalisées DGFiP / Etalab, Licence Ouverte 2.0.
https://www.data.gouv.fr/datasets/demandes-de-valeurs-foncieres-geolocalisees/
Millésimes 2024, 2025 et 2026 S1, extraits le 27 décembre 2026.
ventes.csv.gz : 13 et 83, commune, mois, surface bâtie, pièces et prix/m² arrondi.
Ventes simples avec un seul appartement, annexes possibles, 25 à 250 m², 900 à 15 000 €/m².
"""
import gzip,statistics,collections,re
from datetime import date
from rating import constraints
def update(l,a,today):
 if a.get('live'):
  l['sourceCheck']=today
  if a.get('unavailable'):l['warning']='Offre occupée ou indisponible à contrôler'
 if a.get('observed'):l['indexed']=a['observed']
 if a.get('checkedOn'):
  l['checkedOn']=a['checkedOn']
  if not a.get('unavailable'):l.pop('warning',None)
 if a.get('district'):l['district']=a['district']
 f=l.setdefault('f',{})
 if a.get('lots'):
  co=f.get('copro') or {}
  co['lots']=max(a['lots'],co.get('lots') or 0)
  co['isCopro']=True;f['copro']=co
 if a.get('independent') and not l.get('lots') and not (f.get('copro') or {}).get('lots'):l['reviewStatus']='Sans copro annoncée'
 if a.get('shared'):
  pk=f.get('parking') or {};pk.update(shared=True);f['parking']=pk
 elif a.get('private'):
  pk=f.get('parking') or {};pk.update(spots=a['private']);f['parking']=pk
 if a.get('works'):
  w=f.get('works') or {};w['level']=max(w.get('level') or 0,1);f['works']=w
 if a.get('risk'):l['risk']=a['risk']
 if a.get('common') and f.get('ext'):f['ext'].pop('terrasse',None)
 if a.get('bedrooms') and not f.get('bedrooms'):f['bedrooms']=a['bedrooms']
 if a.get('charges') and not (f.get('copro') or {}).get('charges'):
  co=f.get('copro') or {};co['charges']=a['charges'];f['copro']=co
def key(l):
 return l['city'],l['type'],l['price'],l['rooms'],round(l.get('surface') or 0)
def recent(l,today,limit):
 return bool(l.get('sourceCheck')) and 0<=(date.fromisoformat(today)-date.fromisoformat(l['sourceCheck'])).days<=limit
def comparisons(d,today):
 sales=collections.defaultdict(list)
 with gzip.open('ventes.csv.gz','rt') as stream:
  for line in stream:
   city,month,a,n,price=line.strip().split(',')
   sales[(city,int(n))].append((month,int(a),int(price)))
 groups=collections.defaultdict(list)
 for l in d['listings']:
  if l['status']!='active' or l['type']!='appartement':continue
  groups[key(l)].append(l)
  l.pop('market',None)
  area=l.get('surface') or 0
  if not area:continue
  pool=sales[(str(l.get('insee')),l.get('rooms'))]
  rows=[t for t in pool if abs(t[1]-area)<=area*.20]
  if len(rows)<8:continue
  rows=sorted(rows,reverse=True)[:30]
  median=round(statistics.median(x[2] for x in rows))
  discount=(1-l['price']/area/median)*100
  l['market']=dict(median=median,n=len(rows),gap=round(discount,1),start=rows[-1][0],end=rows[0][0],sample=rows[:4])
 for group in groups.values():
  group.sort(key=lambda l:(l.get('sourceCheck')==today,bool(l.get('checkedOn')),not l.get('maybeDup'),bool(l.get('cover'))),reverse=True)
  for l in group:l.pop('comparePick',None)
  eligible=[]
  for l in group:
   n,free,area,*_=constraints(l)
   if n>10 or area or l.get('risk') or l.get('warning') or (((l.get('f') or {}).get('works') or {}).get('level') or 0)>0 or l.get('neuf'):break
   market=l.get('market')
   if not market or market['gap']<8 or l.get('linkGone') or not recent(l,today,3):continue
   if (l.get('surface') or 0)<50 or (l.get('rooms') or 0)<3 or (l.get('f',{}).get('bedrooms') or 2)<2:continue
   eligible.append(l)
  else:
   if eligible:eligible[0]['comparePick']=True
def purchases(choices):
 seen=set();count=0
 for _,l in sorted(choices,key=lambda p:p[0]):
  k=key(l)
  if k in seen:continue
  seen.add(k);count+=1
  yield count,l
  if count>=10:break

