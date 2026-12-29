"""Check the TEI files: unique ids, pointers that resolve, and TEI -> JSON -> TEI without loss."""
import os,re,sys,glob,json
from collections import Counter
import xml.etree.ElementTree as ET
from tei_json import T,X,canon,person,tei
R=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),'xml')
# a second pointer without its "#" is a known slip in the source; the converter adds it
def hashes(e):
    for r in e.iter(T+'ref'):
        c=r.get('corresp')
        if c and c!='#':r.set('corresp',' '.join('#'+i.lstrip('#') for i in c.split()))
    return e
people=[];bad=[]
for f in sorted(glob.glob(os.path.join(R,'persons','*.xml'))):
    for p in ET.parse(f).getroot().iter(T+'person'):
        people.append(p);j=json.loads(json.dumps(person(p)))
        if canon(ET.fromstring(ET.tostring(tei(j))))!=canon(hashes(p)):bad.append('round trip changes '+j['id'])
ids=Counter(p.get(X+'id') for p in people);notes={n.get(X+'id') for n in ET.parse(os.path.join(R,'notes.xml')).getroot().iter(T+'note')}
bad+=['duplicate id '+i for i,c in ids.items() if c>1]
for p in people:
    for r in p.iter(T+'ref'):
        for i in r.get('corresp','').split():
            i=i.lstrip('#');where=notes if r.get('type')=='note' else ids
            if i and i not in where:bad.append(p.get(X+'id')+' points to missing '+i)
print(len(people),'people,',len(notes),'notes,',len(bad),'problems');print('\n'.join(bad[:50]))
sys.exit(bool(bad))
