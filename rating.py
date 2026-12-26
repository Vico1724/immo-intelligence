import re,math
import json
from pathlib import Path
config=json.loads(Path('work/preferences.json').read_text(encoding='utf8'))
CAP=config['cap']
EXCLUDED='|'.join(map(re.escape,config['skip']))
def rate(l):
 f=l.get('f') or {}; p=l['price']; area=l.get('surface') or 0
 fees=2.5 if l.get('neuf') else 8
 limit=math.floor(CAP*100/(100+fees))
 cost=round(p*(100+fees)/100)
 need=max(0,p-limit)
 reduction=100*need/p
 t=(l.get('trajet') or {}).get('min')
 co=l.get('reviewStatus') or ''
 n=(f.get('copro') or {}).get('lots') or l.get('lots')
 reg=l.get('copro') or {}
 if reg.get('sure',0)>=2 and not reg.get('ambiguous'):n=max(n or 0,reg.get('lots') or 0)
 desc=l.get('description','').lower()
 none=co.startswith('Sans copro') or (not n and re.search(r'(?:sans|pas de|hors) copropri[ée]t[ée]',desc))
 spots=(f.get('parking') or {}).get('spots') or 0
 ext=f.get('ext') or {}
 works=(f.get('works') or {}).get('level') or 0
 flags=' '.join(f.get('flags') or [])
 trouble=l.get('linkGone') or l.get('imageNote') or re.search(EXCLUDED,l.get('district') or '',re.I) or re.search('loué|occupé|enchères|compromis|lot de plusieurs|bail réel|viager',flags) or re.search('vente interactive|vendu loué|viager|sous compromis',desc)
 scores=[max(0,min(40,round(30+50*(1-cost/CAP)))) if not need else max(0,round(25-reduction*2)),15 if none or n and n<=5 else 12 if n and n<=10 else 7 if n and n<=20 else 0,15 if spots>=2 else 6 if spots==1 else 0,10 if ext.get('jardin') or ext.get('terrasse') else 7 if ext.get('balcon') else 0,10 if t and t<=20 else 6 if t and t<=25 else 0, (5 if area>=50 else 0)+(5 if (f.get('bedrooms') or l.get('bedrooms') or 0)>=2 else 0)]
 score=sum(scores)
 evidence=[]
 if (l.get('priceDropped') or any(e.get('t')=='prix' and e.get('b',0)<e.get('a',0) for e in l.get('events',[]))):evidence.append('baisse déjà signalée')
 dv=l.get('dvf') or {}
 if dv.get('confidence',0)>=65 and not dv.get('insufficient') and dv.get('n',0)>=5 and dv.get('medM2') and area and dv['medM2']*area<=limit:evidence.append('ventes comparables plus basses')
 if re.search(r'prix (?:est )?négociable|ouvert(?:s|e)? à (?:la )?négociation',desc):evidence.append('négociation mentionnée')
 blocked=trouble or area<50 or (l.get('rooms') or 0)<3 or works>=2 or (t and t>25) or (f.get('bedrooms') or 2)<2
 grade='M' if blocked else ('N' if reduction<=8 and len(evidence)>=2 else 'M') if need else 'A' if score>=70 and works<=0 and 'en cours de création' not in desc and (none or n and n<=10) else 'B' if score>=55 else 'M'
 why='Hors budget sans baisse suffisamment étayée' if need else 'Disponibilité ou secteur à contrôler' if trouble else 'Travaux lourds à chiffrer' if works>=2 else 'Critères incomplets ou non remplis'
 return dict(score=score,grade=grade,cost=cost,limit=limit,need=need,discount=round(reduction,1),scores=scores,reason=' + '.join(evidence) if grade=='N' else why if grade=='M' else '')
