from html import escape as e
from datetime import datetime
import re
def name(x):
 return {'bienici':'Bien’ici','figaro':'Figaro Immobilier','paruvendu':'ParuVendu','pap':'PAP','seloger':'SeLoger'}.get(x.split()[0],x)
def money(n):return f'{round(n):,}'.replace(',',' ')+' €'
def stats(l):
 f=l.get('f') or {}
 ex=f.get('ext') or {}
 pk=f.get('parking') or {}
 floor=(f.get('floor') or {}).get('floor')
 t=(l.get('trajet') or {}).get('min')
 tags=[z for k,z in [('terrasse','Terrasse'),('balcon','Balcon'),('jardin','Jardin')] if ex.get(k)]
 if pk.get('shared'):tags.append('Parking collectif')
 elif pk.get('closed'):tags.append('Garage')
 elif pk.get('spots'):tags.append('Parking')

 if t:tags.append(f'{round(t)} min du travail*')
 if floor is not None and l['type']!='maison':tags.append('RDC' if floor==0 else f'Étage {floor}')
 if l.get('dpe'):tags.append('DPE '+l['dpe'])
 return tags
from datetime import timedelta
from pathlib import Path
import json
def hydrate(html,d):
 covers=dict(re.findall(r'<img data-cover="([a-zA-Z0-9_-]+)" src="(data:image/(?:jpeg|webp);base64,[A-Za-z0-9+/=]+)"',html))
 for l in d['listings']:
  if l['id'] in covers:l['cover']=covers[l['id']]
 return len(covers)
def status(l):
 co=l['f'].get('copro') or {}
 reg=l.get('copro') or {}
 t=l.get('description','').lower()
 n=co.get('lots') or l.get('lots')
 if l.get('reviewStatus'):return l['reviewStatus']
 if re.search(r'(?:sans|hors|pas de) copropri[ée]t[ée]|bien en copropri[ée]t[ée] *: *non',t) and not n and not reg.get('lots') and not co.get('charges'):return 'Sans copro annoncée'
 if reg.get('lots') and not reg.get('ambiguous') and reg.get('sure',0)>=2:
  if n and n<reg['lots']:return 'Chiffres à vérifier'
  if not n:return str(reg['lots'])+' logements au registre'
 if n:return str(n)+' lots annoncés'
 return 'Copro à vérifier'
from rating import rate,CAP,EXCLUDED,constraints
def build(html,d):
 a,b='<!--MOBILE-->','<!--/MOBILE-->'
 pre=html.split(a)[0]
 post=html.split(b)[1]
 date=datetime.fromisoformat(d['watchDate'])
 today=date.date().isoformat()
 start=(date.date()-timedelta(days=6)).isoformat()
 data=sorted([l for l in d['listings'] if l['status']=='active'],key=lambda x:(x.get('firstSeen','')[:10],bool(x.get('cover')),not x.get('maybeDup'),-x['price']),reverse=True)
 data.sort(key=lambda x:(x.get('rankPick',999),bool(x.get('warning') or x.get('risk') or constraints(x)[2] or constraints(x)[0]>10),not x.get('comparePick'),x['price'] if x.get('comparePick') else 0,not x.get('sourceCheck')==today))
 style=Path(__file__).with_name('reading.css').read_text(encoding='utf8')
 deals=sum(bool(x.get('comparePick')) for x in data)
 style+='#reading .focus label{flex:1;min-width:0}#reading .market{margin:8px 0;padding:10px 12px;border-radius:12px;background:#f3f6fa;font-size:13px;line-height:1.45}#reading .market summary{white-space:normal;text-align:left;border:0;padding:0;justify-content:space-between;font-size:14px;min-height:32px;background:transparent}#reading .market p{margin:6px 0}#reading .market a{font-weight:600}#reading .market.pick{background:#eaf3ff;color:#075bac}#reading .freshness{font-size:12px;line-height:1.4;margin:8px 0;color:#586776}#reading .freshness.warn{font-weight:600} @media(max-width:480px){#reading.ready .focus label{font-size:12.5px!important;padding-inline:1px!important}}'
 cities=sorted({l['city'] for l in data})
 sources=sorted({name(s['src']) for l in data for s in l['sources']})
 out=[]
 def group(key,items):
  nonlocal style
  labels=[]
  for n,(k,v) in enumerate(items):
   id='ii'+k
   out.append(f'<input type="radio" class="mode" name="{key}" id="{id}" value="{k}"'+(' checked' if not n else '')+'>')
   labels.append(f'<label for="{id}">{v}</label>')
   style+=f'#{id}:checked~div [for="{id}"]'+'{background:#086451;color:white;border-color:#086451}'
   style+=f'#{id}:focus-visible~div [for="{id}"]'+'{outline:2px solid #142d27;outline-offset:3px}'
   if n:style+=f'#{id}:checked~.results article:not(.{k})'+'{display:none}'
  return ''.join(labels)
 days=group('period',[('all',f'Toutes <b>{len(data)}</b>'),('week',f'7 jours <b>{sum(start<=x["firstSeen"][:10]<=today for x in data)}</b>'),('day',f'Du jour <b>{sum(x["firstSeen"][:10]==today for x in data)}</b>')])
 types=group('kind',[('kindall','Tous'),('apt','Appartements'),('home','Maisons')])
 towns=group('town',[('townall','Toutes')]+[('c'+str(i),e(c)) for i,c in enumerate(cities)])
 sites=group('site',[('siteall','Tous')]+[('s'+str(i),e(c)) for i,c in enumerate(sources)])
 focus=group('focus',[('catalog','Catalogue'),('picks','Sélection'),('smallhome','Maisons'),('goodprice','Bons prix')])
 opts=[('photos','Avec photo'),('budget',f'≤ {money(CAP)} frais inclus'),('outside','Extérieur'),('favonly','Favoris'),('freshonly','Depuis ma visite'),('uniqueOnly','Masquer les doublons potentiels'),('little','1 à 10 lots'),('freehold','Sans copro annoncée'),('pair','2 places ou plus'),('notground','Étage confirmé'),('closeby','≤ 25 min estimées'),('fit','50 m² et plus · ≤ 190 k€ frais inclus · 3 pièces et plus'),('light','Sans copro ou ≤ 10 lots'),('normal','Hors quartiers écartés')]
 opts.extend([('seenNow','Revues aujourd’hui'),('drop','Baisse de prix observée'),('sales','Avec ventes DVF')])
 grades=group('grades',[('anygrade','Toutes les classes')]+[('ab'+g,g+' · '+str(sum(rate(x)['grade']==g for x in data))) for g in 'ABNM'])
 options=[]
 for k,v in opts:
  out.append(f'<input type="checkbox" class="mode" id="ii{k}" value="{k}">')
  style+=f'#ii{k}:checked~div [for="ii{k}"]'+'{background:#086451;color:white;border-color:#086451}'+f'#ii{k}:checked~.results article:not(.{k})'+'{display:none}'+f'#ii{k}:focus-visible~div [for="ii{k}"]'+'{outline:2px solid #142d27;outline-offset:3px}'
  cl=' class="jsopt"' if k in ['favonly','freshonly'] else ''
  options.append(f'<label{cl} for="ii{k}">{v}</label>')
 state=' · '.join(e(k)+' / '+e(v) for k,v in d.get('dailyStatus',{}).items())
 out.append(f'''<div class="mast"><div class="brand"><svg width="29" height="29" viewBox="0 0 32 32" fill="none" aria-hidden="true"><rect width="32" height="32" rx="9" fill="#086451"/><path d="M6 15L16 6.5 26 15M9 13v11h5v-6h4v6h5V13" stroke="white" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg>Immo Intelligence</div><button type="button" class="jsopt" id="toolsBtn">Outils</button></div>
 <div class="heading"><h1>Mes annonces</h1><time datetime="{today}">{date:%d/%m/%Y}</time></div>
 <details class="guide"><summary>Sources · {d.get("addedToday",0)} ajout(s) du jour</summary><p>{state}</p><p>Bons prix · {deals} appartements repérés depuis 3 jours au plus, au moins 8 % sous la médiane des ventes DVF comparables, 8 à 30 ventes de janvier 2024 à juin 2026. Hors grandes copropriétés et travaux identifiés. Taille de copropriété parfois inconnue. Les autres sources sont conservées en historique. Une fiche absente des résultats peut avoir été retirée. Vérifie sa disponibilité.</p></details><details class="guide"><summary>ABNM · {money(CAP)} frais inclus</summary><p>A · priorité. B · à étudier. N · négociation étayée. M · à mettre de côté.</p><p>Le pourcentage mesure les critères remplis, pas les chances de négocier. Prix 40, copro 15, stationnement 15, extérieur 10, trajet 10, surface et chambres 10. Les informations manquantes ne rapportent pas de points.</p><p>A dès 70 % avec petite copro ou sans copro déclarée, sans travaux signalés. B dès 55 %. Les exclusions priment sur le score. La sélection exige une absence de copropriété annoncée ou 10 lots au plus. Les parkings collectifs ne comptent pas comme places privatives. N exige au moins deux indices et 8 % de baisse au maximum. Aucun accord vendeur présumé.</p><p>Repère fixe de sélection hors travaux et crédit. Frais estimés à 8 % dans l’ancien, 2,5 % dans le neuf. Les simulations dans Outils sont indépendantes.</p></details><div class="focus">{focus}</div><div class="period">{days}</div><div class="since">Depuis ma dernière visite<label for="iifreshonly">Tout voir ×</label></div>
 <div class="bar2"><div class="quick">{options[0]}{options[3]}</div>
 <details id="refine"><summary><svg width="17" height="17" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.7" aria-hidden="true"><path d="M2 5h16M2 14h16"/><circle fill="white" cx="7" cy="5" r="2.5"/><circle fill="white" cx="13" cy="14" r="2.5"/></svg>Filtres<span id="filterN"></span></summary>
 <div class="refinner">
 <div class="jsopt fields"><input type="search" aria-label="Recherche" id="iiquery" placeholder="Ville, mots…"><input type="number" min="0" inputmode="numeric" id="iimax" aria-label="Prix maximum en euros" placeholder="Max (€)"></div>
 <div class="jsopt fields"><input id="iimin" type="number" min="0" placeholder="Min. m²" aria-label="Surface minimale"><input id="iilots" type="number" min="1" placeholder="Max. lots" aria-label="Nombre maximum de lots connus"></div>
 <h3>Copropriété</h3><div>{options[12]}{options[6]}{options[7]}</div><h3>Ma recherche</h3><div>{options[14]}{options[15]}{options[16]}{options[11]}{options[8]}{options[9]}{options[10]}{options[13]}</div>
 <h3>Classe ABNM</h3><div>{grades}</div><h3>Type de bien</h3><div>{types}</div><h3>Critères</h3><div>{options[1]}{options[2]}{options[4]}{options[5]}</div><h3>Site</h3><div>{sites}</div>
 <h3>Commune</h3><div>{towns}</div>
 <div class="end"><button type="reset">Effacer les filtres</button><button type="button" id="doneBtn" class="jsopt">Afficher</button></div></div></details></div>
 <div class="summary"><span id="feedTotal" aria-live="polite">{len(data)} biens</span><span class="bydate">Sélection puis ajouts</span><select id="iiorder" class="jsopt" aria-label="Trier les annonces"><option value="date">Sélection puis ajouts</option><option value="recent">Plus récentes</option><option value="price">Prix croissant</option><option value="surface">Surface décroissante</option></select></div>
 <div class="results">''')
 for z,l in enumerate(data):
  src=[s for s in l['sources'] if s['url'].startswith('https://')]
  if l.get('verifiedSource'):src.sort(key=lambda s:s['src']!=l['verifiedSource'])
  url=e(src[0]['url']);site=e(name(src[0]['src']))
  city=l['city'];price=l['price'];tags=stats(l)
  keys=['apt' if l['type']=='appartement' else 'home','c'+str(cities.index(city))]+['s'+str(sources.index(name(s['src']))) for s in src]
  co=status(l)
  n=int(co.split()[0]) if re.match(r'^\d+ lots',co) else None
  r=rate(l)
  keys.append('ab'+r['grade'])
  if l.get('rankPick') and r['grade']!='M':keys.append('picks')
  if l['type']=='maison':keys.append('smallhome')
  if l.get('comparePick'):keys.append('goodprice')
  if l.get('sourceCheck')==today and not l.get('warning'):keys.append('seenNow')
  if l.get('market'):keys.append('sales')
  if l.get('priceDropped') or any(ev.get('t')=='prix' and (ev.get('a') or 0)>(ev.get('b') or 0)>0 for ev in (l.get('events') or [])):keys.append('drop')
  if co.startswith('Sans copro'):keys.extend(['freehold','light'])
  if n and n<=10:keys.extend(['little','light'])
  if constraints(l)[3]>=2:keys.append('pair')
  if l['type']=='appartement' and ((l['f'].get('floor') or {}).get('floor') or 0)>0:keys.append('notground')
  if (l.get('trajet') or {}).get('min',100)<=25:keys.append('closeby')
  if not constraints(l)[2]:keys.append('normal')
  if (l.get('surface') or 0)>=50 and r["need"]==0 and (l.get('rooms') or 0)>=3:keys.append('fit')
  tags.insert(0,co)
  if not r['need']:keys.append('budget')
  if set(tags).intersection(['Terrasse','Balcon','Jardin']):keys.append('outside')
  if not l.get('maybeDup'):keys.append('uniqueOnly')
  dt=l['firstSeen'][:10]
  if dt==today:keys.append('day')
  if start<=dt<=today:keys.append('week')
  from pictures import approved,photos
  remote=not l.get('cover') and l.get('sourceCheck') and l.get('photoSrc') and approved(l['photoSrc'][0],photos)
  if l.get('cover') or remote:keys.append('photos')
  stamp=dt[8:10]+'/'+dt[5:7]
  added='Ajout du jour' if dt==today else ('Nouveau · '+stamp if 'week' in keys else 'Ajout du '+stamp)
  i=e(l['id']);typ='Maison' if l['type']=='maison' else 'Appartement'
  loc=e(city)
  if l.get('district') and l['district']!=city:loc+=' · '+e(l['district'])
  out.append(f'<article class="{" ".join(keys)}" data-immo="{i}"><div class="heroimg"><a href="{url}" rel="noreferrer" target="_blank" aria-label="Annonce sur {site}">')
  if 'picks' in keys:out.append(f'<span class="rank">N° {l["rankPick"]}</span>')
  if l.get('cover'):
   lazy=' loading="lazy"' if z>3 else ''
   plan=' class="plan"' if l.get('plan') else ''
   out.append(f'<img data-cover="{i}" src="{l["cover"]}" alt="{typ} à {e(city)}"{lazy}{plan}>')
  else:
   if remote:out.append(f'<img loading="lazy" referrerpolicy="no-referrer" src="{e(l["photoSrc"][0])}" alt="{typ} à {e(city)}" onload="this.nextElementSibling?.remove()" onerror="this.remove()">')
   out.append(f'<div class="missingpic"><svg viewBox="0 0 32 28" width="30" height="26" fill="none" stroke="currentColor" stroke-width="1.7"><rect x="2" y="2" width="28" height="24" rx="5"/><circle cx="10" cy="10" r="3"/><path d="m3 22 8-7 5 4 7-8 7 9"/></svg>Miniature indisponible · {site}</div>')
  out.append(f'</a><span class="stamp">{added}</span><button type="button" class="jsopt heart" aria-label="Favori" aria-pressed="false"><svg viewBox="0 0 24 24" width="21" height="21" stroke="currentColor" stroke-width="1.9" fill="none"><path d="M12 21 3.6 12.5C-2 6.6 6.7-1 12 5.7 17.3-1 26 6.6 20.4 12.5Z"/></svg></button></div>')
  desc=' · '.join([typ]+([str(l['rooms'])+' pièces'] if l.get('rooms') else [])+([str(l['surface']).replace('.',',')+' m²'] if l.get('surface') else []))
  unit=money(price/l['surface'])+'/m²' if l.get('surface') else ''
  out.append(f'<div class="facts"><div class="moneyline"><strong>{money(price)}</strong><small>{unit}</small></div><h2>{loc}</h2><p>{e(desc)}</p>')
  g=r['grade']
  badge=dict(A='Priorité',B='À étudier',N='À négocier',M='À écarter')[g]
  gap=('Baisse requise '+money(r['need'])+' ('+str(r['discount']).replace('.',',')+' %)') if r['need'] else ('Marge avant travaux '+money(CAP-r['cost']))
  parts=' · '.join(k+' '+str(v)+'/'+str(w) for k,v,w in zip(['Prix','Copro','Parking','Extérieur','Trajet','Logement'],r['scores'],[40,15,15,10,10,10]))
  out.append(f'<details class="scorebox"><summary><b>{g} · {badge}</b><strong>{r["score"]} %</strong></summary><p>{parts}</p><p>{e(r["reason"])}</p></details><div class="cash"><b>Avec frais ≈ {money(r["cost"])}</b><br>{gap}</div>')
  sale=l.get('market')
  if sale:
   delta=sale['gap']
   diff=str(abs(delta)).replace('.',',').removesuffix(',0')
   msg=f"{diff} % {'sous' if delta>=0 else 'au-dessus de'} la médiane"
   badge=' pick' if l.get('comparePick') else ''
   sample=''.join(f'<p>{mon[5:7]}/{mon[:4]} · {area} m² · {money(val)}/m²</p>' for mon,area,val in sale['sample'])
   out.append(f'''<details class="market{badge}"><summary>{msg} · {sale['n']} ventes</summary><p>Médiane de {money(sale['median'])}/m² à {e(city)}, même nombre de pièces, surface bâtie à ±20 %. Ventes de {sale['start']} à {sale['end']}.</p>{sample}<p>Prix hors frais. Quartier, annexes, état et charges peuvent expliquer l’écart.</p><a href="https://www.data.gouv.fr/datasets/demandes-de-valeurs-foncieres-geolocalisees/" target="_blank" rel="noreferrer">DVF · DGFiP / Etalab ↗</a></details>''')
  checked=l.get('sourceCheck')
  fresh='Revue le '+checked[8:10]+'/'+checked[5:7] if checked else 'Repérée dans les résultats web · disponibilité à vérifier' if l.get('indexed') else 'Annonce antérieure · disponibilité à vérifier'
  out.append(f'<div class="freshness">{e(fresh)}</div>')
  if l.get('warning') or l.get('risk'):out.append(f'<div class="insight"><b>À vérifier</b>{e(l.get("warning") or l.get("risk"))}</div>')
  if l.get('linkGone'):tags.insert(0,'Premier lien expiré' if len(src)>1 else 'Lien expiré')
  if r['restriction'] and ('exclu' in r['restriction'] or 'au-delà' in r['restriction']):
   out.append(f'<div class="insight"><b>Hors sélection</b>{e(r["restriction"])}</div>')
  if l.get('checkNote'):out.append(f'<div class="insight"><b>Points à contrôler</b>{e(l["checkNote"])}</div>')
  elif 'picks' in keys:
   out.append(f'<div class="insight"><b>{e(l["pickTitle"])}</b>{e(l["pickNote"])}</div>')
  if l.get('imageNote'):tags.insert(0,l['imageNote'])
  if l.get('maybeDup'):tags.append('Doublon possible')
  if tags:out.append('<div class="tags">'+''.join('<span>'+e(x)+'</span>' for x in tags)+'</div>')
  links=''.join(f'<a href="{e(s["url"])}" rel="noreferrer" target="_blank">{e(name(s["src"]))}</a>' for s in src)
  out.append(f'<div class="buttons"><div>{links}</div><button class="jsopt inspect" type="button">Fiche ›</button></div></div></article>')
 out.append('<div class="none">Aucun bien pour cette sélection. <button type="reset">Tout afficher</button></div></div><div class="foot">Sélection recalculée à chaque collecte parmi les fiches revues depuis 14 jours au plus. Les lots peuvent inclure des annexes. Les dates indiquent les ajouts au catalogue. Prix et disponibilité à vérifier. * Trajets estimés hors trafic.<br><a href="#reading">Haut de page ↑</a></div>')
 from gallery import script
 marker='const R = { pk, wl, beds, ci, pros: [], cons: [], blockers: [], warn: [] };'
 patch=marker+"\n  if(L.skipSelection)R.blockers.push(L.skipSelection);"
 if patch not in post:post=post.replace(marker,patch)
 return pre+a+'<form id="reading" autocomplete="off"><style>'+style+'</style>'+''.join(out)+'</form><script data-gallery>'+script+'</script>'+b+post
def mobile(html,d):
 result=build(html,d)
 assert result.count('data-immo=')==sum(l['status']=='active' for l in d['listings'])
 assert result.count('<img data-cover=')==sum(bool(l.get('cover')) and l['status']=='active' for l in d['listings'])
 return result
def serialize(d):
 for l in d['listings']:
  n,_,area,_,reason=constraints(l)
  l.pop('skipSelection',None)
  if area or n>10:l['skipSelection']=reason
 return json.dumps({**d,'listings':[{k:v for k,v in l.items() if k!='cover' or l['status']!='active'} for l in d['listings']]},ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')
