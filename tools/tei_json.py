"""Convert the lexicon between TEI and JSON. The mapping keeps all text, attributes and pointers."""
import glob,re,os,json
from collections import Counter
import xml.etree.ElementTree as ET
NS='http://www.tei-c.org/ns/1.0';T='{%s}'%NS;X='{http://www.w3.org/XML/1998/namespace}'
ws=lambda s:re.sub(r'\s+',' ',s or '')
odd=Counter()
def segs(e):
    out=[]
    def add(s):
        s=ws(s)
        if s:
            if out and isinstance(out[-1],str):out[-1]=ws(out[-1]+s)
            else:out.append(s)
    add(e.text)
    for c in e:
        if c.tag==T+'ref' and c.get('type')=='note':
            if len(c) or (c.text or '').strip():odd['note ref with content']+=1
            out.append({'n':[i.lstrip('#') for i in c.get('corresp','').split()]})
        elif c.tag==T+'ref' and c.get('type')=='relation':
            out.append({'r':[i.lstrip('#') for i in c.get('corresp','').split() if i!='#'],'t':c.get('n',''),'s':segs(c)})
        else:
            odd['other '+c.tag.split('}')[1]]+=1;out.append({'x':c.tag.split('}')[1],'a':{k.replace(X,'xml:'):v for k,v in c.attrib.items()},'s':segs(c)})
        add(c.tail)
    if out and isinstance(out[0],str):out[0]=out[0].lstrip()
    if out and isinstance(out[-1],str):out[-1]=out[-1].rstrip()
    return [s for s in out if s!='']
def unsegs(e,ss):
    last=None
    for s in ss:
        if isinstance(s,str):
            if last is None:e.text=(e.text or '')+s
            else:last.tail=(last.tail or '')+s
        elif 'n' in s:last=ET.SubElement(e,T+'ref',{'type':'note','corresp':' '.join('#'+i for i in s['n'])})
        elif 'r' in s:
            last=ET.SubElement(e,T+'ref',{'corresp':' '.join('#'+i for i in s['r']) or '#','type':'relation','n':s['t']});unsegs(last,s['s'])
        else:last=ET.SubElement(e,T+s['x'],{k.replace('xml:',X):v for k,v in s['a'].items()});unsegs(last,s['s'])
def key(c):
    k=c.tag.split('}')[1];t=c.get('type')
    return 'lemma' if t=='lemma' else 'written' if k=='persName' else (t or 'state') if k=='state' else k
TAG={'lemma':'persName','written':'persName','sex':'sex','bibl':'bibl','floruit':'floruit'}
def person(p):
    d={'id':p.get(X+'id'),'n':p.get('n'),'f':{}}
    for c in p:
        a={k.replace(X,'xml:'):v for k,v in c.attrib.items() if k!='type'}
        if c.tag==T+'state':
            ns=c.findall(T+'note')
            if len(ns)!=1 or len(c)!=1:odd['state w/ %d notes'%len(ns)]+=1
            v=segs(ns[0]) if ns else segs(c)
        else:v=segs(c)
        it={'v':v}
        if c.tag==T+'state' and ns and ns[0].attrib:it['na']=dict(ns[0].attrib)
        if a:it['a']=a
        d['f'].setdefault(key(c),[]).append(it)
    return d
def tei(d):
    p=ET.Element(T+'person',{X+'id':d['id'],'n':d['n']})
    for k,its in d['f'].items():
        for it in its:
            a={x.replace('xml:',X):v for x,v in it.get('a',{}).items()}
            if k=='lemma':a['type']='lemma'
            if k in TAG:unsegs(ET.SubElement(p,T+TAG[k],a),it['v'])
            else:
                if k!='state':a['type']=k
                unsegs(ET.SubElement(ET.SubElement(p,T+'state',a),T+'note',it.get('na',{})),it['v'])
    return p
def canon(e):
    # order-insensitive for the children of <person>, whitespace-normalised, otherwise exact
    def c(x):return (x.tag,tuple(sorted(x.attrib.items())),json.dumps(ser(x),ensure_ascii=False))
    def ser(x):
        o=[];b=ws(x.text)
        for y in x:
            if b:o.append(b)
            o.append([y.tag,sorted(y.attrib.items()),ser(y)]);b=ws(y.tail)
        if b:o.append(b)
        if o and isinstance(o[0],str):o[0]=o[0].lstrip()
        if o and isinstance(o[-1],str):o[-1]=o[-1].rstrip()
        return [i for i in o if i!='']
    return (sorted(e.attrib.items()),sorted(c(x) for x in e))
def nyms(folder):
    """Class and gender of each name in nyms.xml: {name id: (class, 'F', 'M' or '')}, also keyed by the id's final number"""
    d={}
    for n in ET.parse(os.path.join(folder,'nyms.xml')).getroot().iter(T+'nym'):
        t=n.get('type');t=t[4:] if t.startswith('Add-') else t
        m=re.fullmatch(r'(.+)_([MF])',t);i=n.get(X+'id')
        d[i]=d[i.rsplit('-',1)[1]]=(m[1],m[2]) if m else (t,'')
    return d
def nym(d,pointer):
    # one name file has the two halves of its id in the other order, so fall back on the number
    i=(pointer or '').split('#')[-1]
    return d.get(i) or d.get(i.rsplit('-',1)[-1])
def load(folder):
    """Read xml/ into {'names': [...], 'notes': {...}}"""
    names=[]
    for f in sorted(glob.glob(os.path.join(folder,'persons','*.xml'))):
        for l in ET.parse(f).getroot().iter(T+'listPerson'):
            names.append({'id':os.path.basename(f)[:-4],'label':l.get('n'),'nym':l.get('corresp'),'p':[person(c) for c in l if c.tag==T+'person']})
    notes={n.get(X+'id'):{'n':n.get('n'),'v':segs(n)} for n in ET.parse(os.path.join(folder,'notes.xml')).getroot().iter(T+'note')}
    return {'names':names,'notes':notes}
