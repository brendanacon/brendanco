#!/usr/bin/env python3
"""Turns packed books into real articles: text, chapters and cropped charts. Run after pack.py.

LIBRARY_KEY=... python3 chamath/library/article.py [id ...] [--all]
With no ids it does every book that has no article yet. Needs tesseract, numpy, scipy and pillow.
Always look at the result in the reader before publishing."""
import argparse,difflib,hashlib,hmac,io,json,os,re,subprocess,sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from PIL import Image
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.primitives import hashes
import layout
os.environ['OMP_THREAD_LIMIT']='1'
D=Path(__file__).parent/'data';key=bytes.fromhex(os.environ.get('LIBRARY_KEY','').replace('-','') or sys.exit('Set LIBRARY_KEY'))
sub=lambda i:HKDF(hashes.SHA256(),32,b'chamath-library',i).derive(key)
box,mac=AESGCM(sub(b'enc')),sub(b'names');CACHE=os.environ.get('OCR_CACHE')
def get(n):
    b=(D/n).read_bytes();return box.decrypt(b[:12],b[12:],n.encode())
def put(n,d):
    iv=os.urandom(12);(D/n).write_bytes(iv+box.encrypt(iv,d,n.encode()))
def one(j):
    bid,n,f,true=j;im=Image.open(io.BytesIO(get(f))).convert('RGB');c=Path(CACHE)/bid/f'{n:03d}.tsv' if CACHE else None
    if c and c.exists():tsv=c.read_text()
    else:
        b=io.BytesIO();im.save(b,'PPM');tsv=subprocess.run(['tesseract','-','-','--psm','3' if im.height>im.width else '11','tsv'],input=b.getvalue(),capture_output=True,check=True).stdout.decode()
    try:r=(layout.slide if im.width>im.height else layout.page)(im,tsv,true,n)
    except Exception as e:
        print(f'{bid} page {n}: kept as a picture ({e!r})',file=sys.stderr);r=dict(n=n,kick='',kind='',b=[dict(t='fig',p=n,box=[0,0,*im.size],bg='#ffffff',hide=[],em=20,alt='',src='',nw=0)])
    r['part']=bool(re.search(r'Part 1 \d+\b.*Part 2.*Part 3',true));m=re.match(r'([A-Z]) (\1[a-z]+) ',true);r['tag']=m[2] if m else ''
    r['port']=im.height>im.width;return r
txt=lambda b:b.get('s') or ' '.join(t for t,_ in b.get('r',[]))
clean=lambda s:re.sub(r'\b(S&P|10-[KQ])(?=[a-z]{2})',r'\1 ',tidy(s))
VOC=set()
# a whole sentence is a line of the story, not a chapter title
notch=lambda s:s.endswith((':','.')) and not s.endswith('..') or len(s.split())>=10 and sum(w[:1].isupper() for w in s.split())<.5*len(s.split())
tidy=lambda s:re.sub(r'^(?:e@ )?[@=©¢°*]\s+','',re.sub(r'\b([B-HJ-Z]) ([a-z]{3,})',lambda m:m[1]+m[2] if m[1]+m[2] in VOC else m[0],re.sub(r'\s+([,.;:!?])(?=\s|$)',r'\1',re.sub(r'\s+',' ',s)))).strip()
def join(book,pages):
    # in decks with black chapter slides, a light one holding a sentence is just the next line of the story
    dark=sum(bool(p.get('dark')) for p in pages)>=3
    for p in pages:
        if p.get('say') and not p['dark'] and (dark or re.search(r'[.…]$',txt(p['b'][0])) and len(txt(p['b'][0]).split())>7):p['kind']='';p['b']=[p['say']]
    out=[];chap=[];divs=sum(p['kind']=='ch' for p in pages);last=None;kicks=[p['kick'] for p in pages if p['kick']];like=lambda a,b:difflib.SequenceMatcher(None,a.lower(),b.lower()).ratio()>.72 or b.lower().startswith(a.lower()[:9])
    usek=divs<3 and 2<=len(set(kicks))<=20;skip=re.compile(r'(table of contents|what we.ll cover|contents|thank you)\b',re.I)
    for p in pages:
        bs=p['b']
        if p['n']==1 and not p['port'] or not bs:continue
        if skip.match(txt(bs[0])) or bs[0]['t']!='ch' and any(skip.match(txt(b)) for b in bs[:1]):continue
        bar=next((b for b in bs if b['t']=='fig' and re.search(r'Part 1 Part 2 Part 3',b.get('alt',''))),None) if p['part'] else None
        if p['part'] and p['tag']:
            for b in bs[:2]:
                for q in ([b['r'][0]] if b.get('r') else []):q[0]=re.sub(r'^\W*'+p['tag']+r'\b\s*','',q[0])
                if b.get('s'):b['s']=re.sub(r'^\W*'+p['tag']+r'\s+','',b['s'])
            bs=[dict(t='ch',s=p['tag']),*[b for b in bs if b['t'] not in 'phlik' or txt(b).strip()]]
        elif p['part'] and bs[0]['t']=='h':bs=[dict(t='ch',s=bs[0]['s'].rstrip('.'),part=1),*[b for b in bs[1:] if b is not bar or b.get('nw',0)>12]]
        k=re.sub(r'^(Chapter|Part|Section)\s*\d+\s*[:.·-]\s*','',p['kick']).strip()
        if usek and k and not re.fullmatch(r'(Chapter|Part|Section)\s*\w*',k) and not(last and like(k,last)):out.append(dict(t='ch',s=k,p=p['n']));last=k
        for b in bs:
            b=dict(b);b['p']=p['n']
            if b['t']=='ch':
                b['s']=re.sub(r'\s*SOCIAL CAPITAL_?\s*','',b['s']).strip();b['s']=re.sub(r'^(Chapter|Part|Section)?\s*\d{1,2}\s*[:.·]?\s+(?=[A-Z])','',b['s'])
                if not re.search(r'[A-Za-z]{3}',b['s']) or usek:continue
            if b['t']=='h' and next((o['s'] for o in reversed(out) if o['t'] in('h','ch')),None)==b['s']:continue
            if b['t']=='h' and p['port'] and p['n']==1 and not out:continue
            q=out[-1] if out else None
            if p['port'] and q and q['t']==b['t'] and b['t'] in('p','li','q') and q['p']==p['n']-1 and not re.search(r'[.!?:”"]$',txt(q)):q['r']+=b['r'];q['p']=p['n'];continue
            for r in b.get('r',[]):r[0]=clean(r[0])
            if 's' in b:b['s']=clean(b['s'])
            for c in b.get('c',[]):c['h']=clean(c['h']);c['p']=[clean(x) for x in c['p']]
            if b.get('rows'):b['rows']=[[clean(x) if '\n' not in x else x for x in r] for r in b['rows']]
            if b.get('src'):b['src']=clean(re.sub(r'^(Sources?|Note)\s*:?\s*','',re.sub(r'\s\d{1,3}$','',b['src'])))
            out.append(b)
    res=[]
    for b in out:
        s=txt(b)
        if b['t']=='ch':
            b['s']=s=re.sub(r'(World War) [|l]$',r'\1 I',s)
            if not b.pop('part',0) and notch(s):b=dict(t='p',p=b['p'],r=[[s,'']])
        if b['t'] in('p','li') and re.search(r' [●•] ',s):
            for i,x in enumerate(re.split(r' [●•] ',s)):res.append(dict(b,t=b['t'] if not i else 'li',r=[[x.strip(),'']]))
        else:res.append(b)
    # circled numbers and icons come through as a stray letter or digit
    for i,b in enumerate(res):
        if b['t']!='p' or not b['r']:continue
        m=re.match(r'([a-z©@®]|\d) (?=[A-Z])',b['r'][0][0]);near=any(0<=j<len(res) and res[j]['t']=='li' and res[j]['p']==b['p'] for j in(i-1,i+1))
        if m and (near or not m[1].isdigit()):b['t']='li';b['r'][0][0]=b['r'][0][0][m.end():]
    return res
def words(b):return len(' '.join([txt(b),*[c for r in b.get('rows',[]) for c in r],*[x for c in b.get('c',[]) for x in [c['h'],*c['p']]]]).split())
def main():
    a=argparse.ArgumentParser();a.add_argument('ids',nargs='*');a.add_argument('--all',action='store_true');a=a.parse_args();shelf=json.loads(get('shelf.bin'))
    with ProcessPoolExecutor(max(1,(os.cpu_count() or 2))) as ex:
        for b in shelf['books']:
            if a.ids and b['id'] not in a.ids or not a.ids and not a.all and b.get('article'):continue
            T=json.loads(get(b['text']));pages=list(ex.map(one,[(b['id'],i+1,p[0],T[i]) for i,p in enumerate(b['pages'])],chunksize=4))
            VOC.clear();VOC.update(re.sub(r'\W+$','',w) for t in T for w in t.split());art=join(b,pages);raw=json.dumps(art,ensure_ascii=False,separators=(',',':')).encode();n=hmac.new(mac,b'a'+b['id'].encode()+raw,hashlib.sha256).hexdigest()[:24]+'.bin'
            if b.get('article')!=n:
                put(n,raw)
                if b.get('article'):(D/b['article']).unlink(missing_ok=True)
                b['article']=n
            b['words']=sum(words(x) for x in art);b['figs']=sum(x['t']=='fig' for x in art)
            odd=[]
            for x in art:
                if x['t'] in 'phkli' and x['t']!='ch':
                    kn={layout.bare(w) for w in T[x['p']-1].split()}|({layout.bare(w) for w in T[x['p']-2].split()} if x['p']>1 else set());u=[w for w in txt(x).split() if layout.bare(w) and layout.bare(w) not in kn]
                    odd+=[(x['p'],*u)] if u else []
            true=sum(len(t.split()) for t in T);seen=b['words']+sum(x.get('nw',0)+len(x.get('src','').split()) for x in art)
            print(f"{b['id']}: {b['words']} words, {b['figs']} charts, {sum(x['t']=='ch' for x in art)} chapters, {sum(x['t']=='tab' for x in art)} tables, {sum(x['t']=='cards' for x in art)} card sets, {100*seen//max(1,true)}% of the PDF's words accounted for, {sum(len(o)-1 for o in odd)} unmatched words {odd[:6]}",flush=True)
            put('shelf.bin',json.dumps(shelf).encode())
if __name__=='__main__':main()
