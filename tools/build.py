"""Build the static site: python3 tools/build.py [output folder]"""
import json,re,unicodedata,sys,os,hashlib
from collections import Counter,defaultdict
from tei_json import load,nyms,nym
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)));OUT=sys.argv[1] if len(sys.argv)>1 else os.path.join(ROOT,'_site')
D=load(os.path.join(ROOT,'xml'));norm=lambda s:''.join(c for c in unicodedata.normalize('NFD',s.lower()) if c.isalpha())
flat=lambda ss:''.join(s if isinstance(s,str) else flat(s.get('s',[])) for s in ss)
P=[];idx=defaultdict(list)
def en(p):
    for x in p['f'].get('lemma',[]):
        if x.get('a',{}).get('xml:lang')=='en':return flat(x['v'])
    return ''
for k,N in enumerate(D['names']):
    for p in N['p']:
        m=re.match(r'Vol-(\d)(?:-Vol-(\d)-A[Dd][Dd])?-(?:Add-)?(.+)-d\d',p['id']);g=m.group(3)
        p['k']=k;p['vol']=m.group(1);p['g']=re.sub(r'_[MF]$','',g);p['num']=(re.search(r'-(\d+)$',p['n'] or '') or [0,''])[1];p['add']=m.group(2) or ''
        P.append(p);idx[(norm(en(p)),p['num'])].append(p)
C=Counter();exs=defaultdict(list)
def cent(t):
    """best-effort date range from the printed text; returns (from,to,sure)"""
    t=re.sub(r'\s+',' ',t).strip();q=t.replace(' ','')
    bce='BCE' in t
    m=re.fullmatch(r'(Pre-|Post-)?(\d+)(?:st|nd|rd|th)(?:-(\d+)(?:st|nd|rd|th))?C?(BCE|CE)?\??',q)
    if m and 'C' in q:
        a,b=int(m[2]),int(m[3] or m[2]);r=(-a*100+1,-(b-1)*100-1) if bce else ((a-1)*100 or 1,b*100-1)
        if m[1]=='Pre-':return (None,r[1])
        if m[1]=='Post-':return (r[0],None)
        return r
    m=re.fullmatch(r'(Pre-|Post-)?(\d+)(?:[/-](\d+))?(BCE|CE)?\??',q)
    if m:
        a=int(m[2]);b=int(m[3]) if m[3] else a
        if m[3] and b<a and not bce:b=int(str(a)[:len(str(a))-len(m[3])]+m[3])
        if bce:a,b=-a,-(int(str(-a)[:len(str(a))-len(m[3])]+m[3]) if m[3] and len(m[3])<len(m[2]) else b)
        if a>b:return None
        if m[1]=='Pre-':return (None,a)
        if m[1]=='Post-':return (a,None)
        return (a,b)
cnt=lambda v:[x for s in v if not isinstance(s,str) for x in ([s] if 'r' in s else [])+cnt(s.get('s',[]))]
for p in P:
    w=[]
    for x in p['f'].get('floruit',[]):
        t=flat(x['v']);a=x.get('a',{});lo,hi=a.get('notBefore'),a.get('notAfter')
        try:lo=int(lo) if lo else None;hi=int(hi) if hi else None
        except ValueError:lo=hi=None
        r=cent(t)
        if lo is not None and hi is not None and lo>hi:
            C['date reversed']+=1;w.append('Date range runs backwards: “%s” was read as %s to %s'%(t,lo,hi))
            if r:C['date reversed, fixable']+=1;lo,hi=r
        elif lo is None and hi is None and re.search(r'\d',t):
            C['date text, no range']+=1;w.append('Date “%s” has no machine-readable range'%t)
            if r:C['date text, fixable']+=1;lo,hi=r
        if 'd' not in p and (lo is not None or hi is not None):p['d']=[lo,hi]
    for f in p['f'].values():
        for x in f:
            for r in cnt(x['v']):
                if not r['r']:
                    t=flat(r['s']);C['link no target']+=1;w.append('“%s” is marked as a link but points nowhere'%t)
                    m=re.search(r'([^\s,;(]+) \((\d+)\)',t)
                    c=[q for q in idx.get((norm(m[1]),m[2]),[]) if q['vol']==p['vol'] and not q['add']] if m else []
                    C['link no target, 1 candidate' if len(c)==1 else 'link no target, %s'%('none' if not c else 'many')]+=1
    s=''.join(s for x in p['f'].get('desc',[]) for s in x['v'] if isinstance(s,str))
    for m in re.finditer(r'([^\s,;(]+) \((\d+)\)',s):
        C['name (n) not linked']+=1;w.append('“%s” looks like a cross-reference but is not linked'%m[0])
        c=[q for q in idx.get((norm(m[1]),m[2]),[]) if q['vol']==p['vol'] and not q['add']]
        C['unlinked: '+('one candidate' if len(c)==1 else 'none' if not c else 'many')]+=1
        if not c and len(exs['none'])<8:exs['none'].append((p['n'],m[0]))
    for k,l in(('floruit','date'),('bibl','source'),('written','written form')):
        if k not in p['f']:w.append('No %s field'%l);C['missing '+k]+=1
    if any(len(v)>1 for k,v in p['f'].items() if k in('desc','findspot','floruit','bibl')):w.append('A field appears twice');C['dup field']+=1
    if 'state' in p['f']:w.append('Flagged during conversion as a probable problem in the source');C['flagged prob-in-source']+=1
    if w:p['w']=w
print(dict(C));print(len(P),'people,',sum('w' in p for p in P),'to check')
NY=nyms(os.path.join(ROOT,'xml'))
def name(N):
    c,x=nym(NY,N['nym']) or ('','');return {'label':N['label'],'id':N['id'],'nym':N['nym'],'c':c,'x':x}
os.makedirs(OUT,exist_ok=True)
L=lambda a:'[\n'+',\n'.join(json.dumps(x,ensure_ascii=False,separators=(',',':')) for x in a)+'\n]'
used={i for p in P for f in p['f'].values() for x in f for i in re.findall(r'"([^"]*ftn[^"]*)"',json.dumps(x['v']))}
open(os.path.join(OUT,'people.json'),'w',encoding='utf-8').write(L(P));open(os.path.join(OUT,'names.json'),'w',encoding='utf-8').write(L([name(N) for N in D['names']]))
open(os.path.join(OUT,'notes.json'),'w',encoding='utf-8').write(L([{'id':k,**v} for k,v in D['notes'].items() if k in used]))
h=hashlib.sha256()
for n in('people','names','notes'):h.update(open(os.path.join(OUT,n+'.json'),'rb').read())
page=open(os.path.join(ROOT,'site','index.html'),encoding='utf-8').read()
if page.count("const V='';")!=1:sys.exit("site/index.html must contain const V=''; once")
open(os.path.join(OUT,'index.html'),'w',encoding='utf-8').write(page.replace("const V='';","const V='?v=%s';"%h.hexdigest()[:12]))
