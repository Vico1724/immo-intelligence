import re,math
import json
from pathlib import Path
config=json.loads(Path('work/preferences.json').read_text(encoding='utf8'))
CAP=config['cap']
EXCLUDED='|'.join(map(re.escape,config['skip']))
def constraints(l):
 f=l.get('f') or {}
 ck=f.get('copro') or {}
 reg=l.get('copro') or {}
 reg_ok=reg.get('sure',0)>=2 and not reg.get('ambiguous')
 lots=max(int(v) for v in [ck.get('lots') or 0,l.get('lots') or 0,(reg.get('lots') or 0) if reg_ok else 0])
 desc=l.get('description') or ''
 no_co=not (lots or ck.get('charges') or ck.get('isCopro') or reg.get('lots')) and bool((l.get('reviewStatus') or '').startswith('Sans copro') or re.search(r'(?:sans|pas de|hors) copropri[ée]t[ée]|bien en copropri[ée]t[ée] *: *non',desc,re.I))
 sector=' '.join(str(l.get(k) or '') for k in ('district','title','address','locLabel','avoid'))
 excluded=bool(EXCLUDED and re.search(EXCLUDED,sector+' '+desc,re.I))
 pk=f.get('parking') or {}
 spaces=0 if pk.get('shared') or pk.get('optional') else (pk.get('spots') or 0)
 reasons=[]
 if l.get('risk'):reasons.append(l['risk'])
 if l.get('warning'):reasons.append(l['warning'])
 if excluded:reasons.append('Secteur exclu')
 if lots>10:reasons.append(f'Copropriété de {lots} lots, au-delà de 10')
 if pk.get('shared'):reasons.append('Parking collectif, places privatives à confirmer')
 if l.get('id')=='48740b8a1a':reasons.append('Charges contradictoires, 320 €/mois dans le texte et 3 000 €/an dans le récapitulatif')
 return lots,no_co,excluded,spaces,' · '.join(reasons)

def rate(l):
 f=l.get('f') or {}; p=l['price']; area=l.get('surface') or 0
 fees=2.5 if l.get('neuf') else 8
 limit=math.floor(CAP*100/(100+fees))
 cost=round(p*(100+fees)/100)
 need=max(0,p-limit)
 reduction=100*need/p
 t=(l.get('trajet') or {}).get('min')
 n,none,excluded,spots,reason=constraints(l)
 desc=l.get('description','').lower()
 ext=f.get('ext') or {}
 works=(f.get('works') or {}).get('level') or 0
 flags=' '.join(f.get('flags') or [])
 trouble=l.get('linkGone') or l.get('imageNote') or excluded or re.search('loué|occupé|enchères|compromis|lot de plusieurs|bail réel|viager',flags) or re.search('vente interactive|vendu loué|viager|sous compromis',desc)
 scores=[max(0,min(40,round(30+50*(1-cost/CAP)))) if not need else max(0,round(25-reduction*2)),15 if none or n and n<=5 else 12 if n and n<=10 else 7 if n and n<=20 else 0,15 if spots>=2 else 6 if spots==1 else 0,10 if ext.get('jardin') or ext.get('terrasse') else 7 if ext.get('balcon') else 0,10 if t and t<=20 else 6 if t and t<=25 else 0, (5 if area>=50 else 0)+(5 if (f.get('bedrooms') or l.get('bedrooms') or 0)>=2 else 0)]
 score=sum(scores)
 evidence=[]
 if (l.get('priceDropped') or any(e.get('t')=='prix' and e.get('b',0)<e.get('a',0) for e in l.get('events',[]))):evidence.append('baisse déjà signalée')
 dv=l.get('dvf') or {}
 if dv.get('confidence',0)>=65 and not dv.get('insufficient') and dv.get('n',0)>=5 and dv.get('medM2') and area and dv['medM2']*area<=limit:evidence.append('ventes comparables plus basses')
 if re.search(r'prix (?:est )?négociable|ouvert(?:s|e)? à (?:la )?négociation',desc):evidence.append('négociation mentionnée')
 blocked=l.get('warning') or l.get('risk') or trouble or n>10 or area<50 or (l.get('rooms') or 0)<3 or works>=2 or (t and t>25) or (f.get('bedrooms') or 2)<2
 grade='M' if blocked else ('N' if reduction<=8 and len(evidence)>=2 else 'M') if need else 'A' if score>=70 and works<=0 and 'en cours de création' not in desc and (none or n and n<=10) else 'B' if score>=55 else 'M'
 why='Hors budget sans baisse suffisamment étayée' if need else 'Disponibilité ou secteur à contrôler' if trouble else 'Travaux lourds à chiffrer' if works>=2 else 'Critères incomplets ou non remplis'
 eligible=not blocked and (none or 1<=n<=10) and not l.get('maybeDup') and grade!='M'
 return dict(score=score,grade=grade,eligible=eligible,restriction=reason,cost=cost,limit=limit,need=need,discount=round(reduction,1),scores=scores,reason=' + '.join(evidence) if grade=='N' else (reason or why) if grade=='M' else reason)
