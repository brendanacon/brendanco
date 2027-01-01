#!/usr/bin/env python3
"""Adds a PDF to the locked library. Everything written here is encrypted; the key never goes in the repo.

LIBRARY_KEY=... python3 chamath/library/pack.py file.pdf --id ai-stack --title "..." --date "1 May 2026" (or "May 2026") [--kind full|intro] [--pages 1-4]
Running it again with the same --id replaces that book and removes its old pages."""
import argparse,hashlib,hmac,io,json,os,re,subprocess,sys,tempfile
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.primitives import hashes
D=Path(__file__).parent/'data'
a=argparse.ArgumentParser();a.add_argument('pdf');a.add_argument('--id',required=True);a.add_argument('--title',required=True);a.add_argument('--date',required=True)
a.add_argument('--kind',choices=['full','intro'],default='full');a.add_argument('--pages');a=a.parse_args()
key=os.environ.get('LIBRARY_KEY','').replace('-','')
if not re.fullmatch('[0-9a-f]{32}',key):sys.exit('Set LIBRARY_KEY to the 32-character key')
key=bytes.fromhex(key)
sub=lambda info:HKDF(hashes.SHA256(),32,b'chamath-library',info).derive(key)
box,mac=AESGCM(sub(b'enc')),sub(b'names')
def put(name,data):
    iv=os.urandom(12);(D/name).write_bytes(iv+box.encrypt(iv,data,name.encode()))
def get(name):
    b=(D/name).read_bytes();return box.decrypt(b[:12],b[12:],name.encode())
D.mkdir(exist_ok=True)
shelf=json.loads(get('shelf.bin')) if (D/'shelf.bin').exists() else {'books':[]}
info=subprocess.run(['pdfinfo',a.pdf],capture_output=True,text=True,check=True).stdout
first,last=1,int(re.search(r'Pages:\s+(\d+)',info)[1])
if a.pages:first,last=map(int,a.pages.split('-'))
def page(n):
    with tempfile.TemporaryDirectory() as t:
        subprocess.run(['pdftoppm','-f',str(n),'-l',str(n),'-scale-to','1600','-png',a.pdf,t+'/p'],check=True)
        im=Image.open(next(Path(t).glob('*.png'))).convert('RGB');b=io.BytesIO();im.save(b,'WEBP',quality=74,method=4)
    s=im.copy();s.thumbnail((180,180));tb=io.BytesIO();s.save(tb,'WEBP',quality=55)
    text=subprocess.run(['pdftotext','-f',str(n),'-l',str(n),a.pdf,'-'],capture_output=True,text=True).stdout
    return b.getvalue(),tb.getvalue(),' '.join(text.split()),im.size
name=lambda d:hmac.new(mac,d,hashlib.sha256).hexdigest()[:24]+'.bin'
old=next((b for b in shelf['books'] if b['id']==a.id),None);pages,thumbs,texts=[],b'',[]
with ThreadPoolExecutor(4) as ex:
    for img,th,text,(w,h) in ex.map(page,range(first,last+1)):
        f=name(a.id.encode()+img);put(f,img);pages.append([f,w,h,len(thumbs),len(th)]);thumbs+=th;texts.append(text)
tf=name(b't'+a.id.encode()+thumbs);put(tf,thumbs);xf=name(b'x'+a.id.encode()+json.dumps(texts).encode());put(xf,json.dumps(texts).encode())
book=dict(id=a.id,title=a.title,date=a.date,kind=a.kind,pages=pages,thumbs=tf,text=xf)
if old and old.get('better'):book['better']=old['better']
shelf['books']=[book if b is old else b for b in shelf['books']] if old else shelf['books']+[book]
def when(b):
    for f in ('%d %b %Y','%b %Y'):
        try:return datetime.strptime(b['date'],f)
        except ValueError:pass
    sys.exit('Write dates like "4 Dec 2026" or "Apr 2025": '+b['date'])
shelf['books'].sort(key=when,reverse=True)
put('shelf.bin',json.dumps(shelf).encode())
keep={'shelf.bin'}|{f for b in shelf['books'] for f in [b['thumbs'],b['text'],b.get('article'),b.get('better',{}).get('file'),*[p[0] for p in b['pages']]]}
for f in D.glob('*.bin'):
    if f.name not in keep:f.unlink()
print(f"{a.id}: {len(pages)} pages. Library is {sum(f.stat().st_size for f in D.glob('*.bin'))/1e6:.1f} MB")
