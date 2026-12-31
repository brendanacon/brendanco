"""Turns one page image plus its recognised words into article blocks. Used by article.py."""
import csv,difflib,io,re,subprocess
from collections import Counter
from statistics import median
import numpy as np
from PIL import Image
from scipy import ndimage as nd
ASC=set('bdfhkltiABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789$%&()/!?“”"\'’')
DESC=set('gjpqy,;()/$Q')
def emsize(t,h):
    a=any(c in ASC for c in t);d=any(c in DESC-{','} for c in t)
    return h/(.93 if a and d else .72 if a else .73 if d else .54)
norm=lambda w:re.sub('[lI1|]','l',w).replace('O','0').replace('’',"'").replace('‘',"'")
def words(tsv,true):
    T=[w for w in true.split()];S=set(T);B={a+b:a+' '+b for a,b in zip(T,T[1:])};L={}
    for w in S:L.setdefault(len(w),[]).append(w)
    N={}
    for k,v in [*B.items(),*((w,w) for w in S)]:N[norm(k)]=v
    def fix(w):
        if w in S or len(w)<2:return w
        if w in B:return B[w]
        if norm(w) in N:return N[norm(w)]
        c=[x for n in range(max(1,len(w)-2),len(w)+3) for x in L.get(n,())]
        m=difflib.get_close_matches(w,c,1,.72);return m[0] if m else w
    out=[]
    for r in csv.DictReader(io.StringIO(tsv),delimiter='\t',quoting=csv.QUOTE_NONE):
        t=(r['text'] or '').strip()
        if r['level']!='5' or not t or float(r['conf'])<(12 if re.search('[A-Za-z]{3}',t) else 25):continue
        x,y,w,h=(int(r[k]) for k in('left','top','width','height'))
        if h>170 or h<5 or w<2:continue
        # the recogniser sometimes reads the same line twice
        if any(o['l']!=(r['block_num'],r['par_num'],r['line_num']) and min(o['X'],x+w)-max(o['x'],x)>.6*min(w,o['X']-o['x']) and min(o['Y'],y+h)-max(o['y'],y)>.6*min(h,o['Y']-o['y']) for o in out):continue
        out.append(dict(t=fix(t),raw=t,x=x,y=y,X=x+w,Y=y+h,em=emsize(t,h),l=(r['block_num'],r['par_num'],r['line_num'])))
    return out
def lines(ws):
    segs=[];by={}
    for w in ws:by.setdefault(w['l'],[]).append(w)
    for g in by.values():
        g.sort(key=lambda w:w['x']);e=median(w['em'] for w in g);cur=[g[0]]
        for w in g[1:]:
            if w['x']-cur[-1]['X']>1.5*e:segs.append(cur);cur=[]
            cur.append(w)
        segs.append(cur)
    segs=[mk(s) for s in segs];segs.sort(key=lambda s:(s['y'],s['x']));merged=True
    while merged:
        merged=False
        for i,a in enumerate(segs):
            for b in segs[i+1:]:
                if b['y']>a['Y']:break
                l,r=(a,b) if a['x']<b['x'] else (b,a);e=max(a['em'],b['em'])
                if abs((a['base']+0)-(b['base']+0))<.32*e and -4<=r['x']-l['X']<.95*e and min(a['em'],b['em'])>.6*e:
                    segs.remove(a);segs.remove(b);segs.append(mk(l['w']+r['w']));segs.sort(key=lambda s:(s['y'],s['x']));merged=True;break
            if merged:break
    return segs
def mk(g):
    base=median(w['Y']-(.21*w['em'] if any(c in DESC-{','} for c in w['t']) else 0) for w in g)
    n=[w['em'] for w in g for _ in range(max(1,len(w['t'])))]
    return dict(w=g,x=min(w['x'] for w in g),y=min(w['y'] for w in g),X=max(w['X'] for w in g),Y=max(w['Y'] for w in g),em=median(n),base=base,t=' '.join(w['t'] for w in g))
def style(ls,a,bg):
    """Marks each word as accent (purple) or bold, from its pixels."""
    dens=[]
    for l in ls:
        for w in l['w']:
            c=a[w['y']:w['Y'],w['x']:w['X']].reshape(-1,3).astype(int);d=np.abs(c-bg).max(1);k=c[d>90]
            w['k']=False;w['d']=(d>90).mean()/ (l['em']**0)
            if len(k)>8:
                r,g,b=np.median(k,0);w['k']=bool(b-g>55 and b>r-10 and r-g>10)
            if len(w['t'])>3:dens.append((round(l['em']/4),w['d']))
    m={}
    for e,d in dens:m.setdefault(e,[]).append(d)
    m={e:np.percentile(v,35) for e,v in m.items()}
    for l in ls:
        for w in l['w']:w['b']=len(w['t'])>2 and w['d']>1.32*m.get(round(l['em']/4),9)
def paras(ls,portrait=False):
    """Groups lines that belong together, top to bottom."""
    out=[];ls=sorted(ls,key=lambda l:l['y'])
    if not ls:return out
    right=max(l['X'] for l in ls)
    for l in ls:
        f=l['w'][0]['t'];bul=bool(re.fullmatch(r'e@|[•●○◦*°«»¢©·‣▪■-]|\d{1,2}[.)]|\d/',f)) and len(l['w'])>1 and f!='e' or (f=='e' and len(l['w'])>1 and l['w'][1]['x']-l['w'][0]['X']>.45*l['em'])
        bul=bul or l.get('bul0',False);l['bul']=bul;p=out[-1] if out else None
        if p:
            q=p[-1];gap=l['base']-q['base'];e=max(l['em'],q['em']);kq=sum(w.get('k',0) for w in q['w'])/len(q['w']);kl=sum(w.get('k',0) for w in l['w'])/len(l['w'])
            short=right-q['X']>.28*(right-min(x['x'] for x in ls)) and re.search(r'[.!?:”"]$',q['t'])
            if not bul and gap<1.62*e and abs(l['em']-q['em'])<.24*e and not(short and not p[0]['bul'] and l['x']<=p[0]['x']+4 and l['t'][:1].isupper() and gap>1.3*e) and not(kq<.1 and kl>.9 and re.search(r'[.!?:]$',q['t'])) and not(kq>.9 and kl<.1 and re.search(r'[.!?:]$',q['t'])) and not(p[0]['bul'] and l['x']<p[0]['x']+(-.5 if p[0].get('bul0') and re.search(r'\w{2}|^[AI]$',p[0]['w'][0]['t']) else .4)*e):p.append(l);continue
        out.append([l])
    return out
def runs(p):
    ws=[w for l in p for w in l['w']]
    if p[0]['bul']:
        f=ws[0]['t'];num=re.fullmatch(r'\d{1,2}[.)/]',f)
        if num or not re.search(r'\w{2}',f) and f not in('A','I','a'):ws=ws[1:]
    else:num=None
    kk=[w['k'] for w in ws]
    for i in range(1,len(kk)-1):
        if kk[i-1]==kk[i+1]!=kk[i]:kk[i]=kk[i-1]
    bb=[w['b'] for w in ws]
    for i in range(1,len(bb)-1):
        if bb[i-1] and bb[i+1]:bb[i]=True
    out=[]
    for w,k,b in zip(ws,kk,bb):
        s='k' if k else 'b' if b else ''
        if out and out[-1][1]==s:out[-1][0]+=' '+w['t']
        else:out.append([w['t'],s])
    if out and out[0][1]=='b' and len(out[0][0])>=6:
        rest=' '.join(t for t,_ in out[1:]);c=rest.find(':')
        if out[0][0][-1:] not in ':.' and 0<=c<42 and not any(s=='k' for _,s in out[1:]):out=[[out[0][0]+' '+rest[:c+1],'b'],[rest[c+1:].strip(),'']]
        elif len(out)>1 and out[0][0][-1:] not in ':.?!' and len(out[0][0])<18:out[0][1]=''
    else:
        if out and out[0][1]=='b':out[0][1]=''
    for r in out[1:]:
        if r[1]=='b':r[1]=''
    out=[r for r in out if r[0]]
    m=[]
    for t,s in out:
        if m and m[-1][1]==s:m[-1][0]+=' '+t
        else:m.append([t,s])
    for r in m:r[0]=re.sub(r'(\w)- (?=[a-z])',r'\1-',r[0])
    return m,(ws and num and p[0]['w'][0]['t'])
plain=lambda r:' '.join(t for t,_ in r)
def near(a,c,t=9):return (np.abs(a.astype(int)-c).max(-1)<=t)
def block(p):
    r,num=runs(p)
    if not r:return None
    if p[0]['bul']:return dict(t='li',r=r,**({'n':num} if num else {'n':p[0]['no']} if p[0].get('no') else {}))
    if all(s=='k' for _,s in r) and len(plain(r))>12:return dict(t='k',r=r)
    return dict(t='p',r=r)
def cells(ls):
    """Merges label lines into cells: same left edge (or centre) and tight spacing."""
    out=[]
    for l in sorted(ls,key=lambda l:l['y']):
        for c in reversed(out):
            q=c[-1];e=max(l['em'],q['em'])
            if 0<l['base']-q['base']<1.75*e and (abs(l['x']-c[0]['x'])<.6*e or abs((l['x']+l['X'])-(q['x']+q['X']))<1.0*e):c.append(l);break
        else:out.append([l])
    return out
bare=lambda w:re.sub(r'[^\w$%]','',norm(w)).lower()
def faithful(texts,true,slack=.09,lost=.015):
    """True only if every cell reads as a run of the PDF's own words."""
    T=[x for x in map(bare,true.split()) if x];S=set(T);B=set(zip(T,T[1:]));bad=tot=miss=words_=0
    for x in texts:
        w=[y for y in map(bare,x.replace('·',' ').split()) if y];words_+=len(w);miss+=sum(y not in S for y in w);tot+=max(0,len(w)-1);bad+=sum(q not in B for q in zip(w,w[1:]))
    return words_>0 and miss<=lost*words_ and bad<=slack*tot+.5
def ocr(c):
    if min(c.shape[:2])<8:return 'level\ttext\n'
    g=np.abs(c.astype(int)-np.median(c.reshape(-1,3),0)).max(-1);im=Image.fromarray((255-np.clip(g*1.6,0,255)).astype('uint8')).resize((c.shape[1]*2,c.shape[0]*2),3);b=io.BytesIO();im.save(b,'PPM')
    return subprocess.run(['tesseract','-','-','--psm','6','tsv'],input=b.getvalue(),capture_output=True).stdout.decode()
def grid(ls,a,box,ink,true):
    """Reads a panel that is really text: a table or a set of cards. Returns None when it is a chart or diagram."""
    x0,y0,x1,y1=box;ls=[l for l in ls if l['em']>=11];ls,pre,post=trim(ls)
    n=sum(len(l['w']) for l in ls)
    if n<18 or ink>.0045*(box[2]-box[0])*(box[3]-box[1]):return None
    lx=min(l['x'] for l in ls);rx=max(l['X'] for l in ls)
    seg=a[y0:y1,max(0,lx):rx].astype(int);flat=(np.abs(seg-np.median(seg,1,keepdims=True)).max(-1)<14).mean(1)
    med=np.median(seg,1);ch=np.r_[0,np.abs(np.diff(med,axis=0)).max(1)];rules=[]
    for i in np.where((ch>7)&(flat>.85))[0]:
        if not rules or i+y0-rules[-1]>14:rules.append(int(i+y0))
    cols=[]
    for l in sorted(ls,key=lambda l:l['x']):
        if cols and l['x']-cols[-1][0]<34:cols[-1][1].append(l)
        else:cols.append([l['x'],[l]])
    cols=[c for c in cols if len(c[1])>1]
    rows=[r for r in ([l for l in ls if a_<=l['base']<b_] for a_,b_ in zip([y0]+rules,rules+[y1])) if r]
    if len(cols)>=2 and len(rows)>=3 and len(cols)<=6:
        xs=[c[0] for c in cols];tab=[];lead=[]
        for r in rows:
            row=[[] for _ in xs]
            for l in sorted(r,key=lambda l:l['y']):
                j=max([i for i,x in enumerate(xs) if x<=l['x']+20] or [0]);row[j].append(l)
            tab.append(row)
        for j in range(len(xs)-2,0,-1):
            two=[r for r in tab if not any(isinstance(z,str) for z in r[j+1]) and len(r[j])>1 and len(r[j+1])>1]
            if not any(isinstance(z,str) for r in tab for z in r[j+1]) and two and np.mean([len(z['w']) for r in two for z in r[j]])<=2.6 and len(two)>=2 and len(two)>=.6*len(tab):
                for r in tab:
                    both=[]
                    for l in r[j]:
                        m=[z for z in r[j+1] if abs(z['base']-l['base'])<8]
                        both.append(('\n' if m else '')+l['t']+(' · '+' '.join(z['t'] for z in m) if m else ''))
                    r[j]=both;del r[j+1]
        tab=[[' '.join(x if isinstance(x,str) else x['t'] for x in c).strip() for c in r] for r in tab];wid=max(len(r) for r in tab)
        while tab and sum(bool(c) for c in tab[0])<2:lead.append(' '.join(filter(None,tab.pop(0))))
        full=sum(bool(c) for r in tab for c in r)/max(1,len(tab)*wid);avg=n/max(1,sum(bool(c) for r in tab for c in r))
        known=set(true.split())
        if tab and any(w not in known for c in tab[0] for w in c.split()):
            r=next((r for r in rows if len({min(range(len(xs)),key=lambda i:abs(xs[i]-l['x'])) for l in r})>1),None)
            if r:
                i=rules.index(min(rules,key=lambda v:abs(v-r[0]['y']))) if rules else 0;hy=max(0,min(l['y'] for l in r)-14);hY=max(l['Y'] for l in r)+14;tab[0]=['']*wid
                edges=[max(0,x-14) for x in xs]+[x1]
                if wid==len(xs):
                    for j in range(wid):tab[0][j]=' '.join(w['t'] for w in words(ocr(a[hy:hY,edges[j]:edges[j+1]-4]),true) if w['t'] in known)
        cells_=[c for r in tab for c in r if c];alpha=sum(bool(re.search(r'[A-Za-z]{3}',c)) for c in cells_)/max(1,len(cells_))
        head=[c for c in tab[0] if c] if tab else []
        if len(tab)>=3 and wid<=6 and full>.85 and avg>=2.2 and alpha>.6 and len(head)>=wid-1 and all(re.search(r'[A-Za-z]{3}|^(19|20)\d\d',c) and len(c)<60 for c in head) and max(map(len,cells_))<300 and faithful(cells_+([' '.join(lead)] if lead else []),true,.17,.01):
            style(pre+post,a,np.median(a[y0:y1,x0:x1].reshape(-1,3)[::97],0).astype(int))
            return dict(t='tab',cap=' '.join(lead) if len(' '.join(lead))>5 else '',rows=tab,pre=[b for b in map(block,paras(pre)) if b],post=[b for b in map(block,paras(post)) if b])
    return None
def mend(ls,true,add=True):
    """Corrects a run of lines against the PDF's own text, and restores words the recogniser missed."""
    T=true.split();ws=[(l,w) for l in ls for w in l['w']]
    if not ws:return
    A=[norm(w['t']) for _,w in ws];tn=[norm(x) for x in T];left=min(l['x'] for l in ls);ins=[]
    for x in range(len(ws)-1):
        if ws[x][1]['raw'].endswith('-') and len(ws[x][1]['raw'])>2 and ws[x][0] is not ws[x+1][0]:
            for y in (x,x+1):ws[y][1]['o']=ws[y][1]['raw']
    known_=set(tn);ops=difflib.SequenceMatcher(None,A,tn,False).get_opcodes()
    for op,i,I,j,J in ops:
        if op=='replace':
            if all(x in known_ for x in A[i:I]):continue
            g=''.join(A[i:I]).lower();best=None
            for s in range(j,J):
                for e in range(s+1,min(J,s+len(range(i,I))+2)+1):
                    q=difflib.SequenceMatcher(None,g,''.join(tn[s:e]).lower()).ratio()
                    if q>.68 and (not best or q>best[0]):best=(q,s,e)
            if best:
                _,s,e=best;new=T[s:e];k=I-i
                for x in range(k):ws[i+x][1]['t']=new[x] if x<k-1 and x<len(new) else ' '.join(new[x:]) if x<len(new) else ''
        elif add and op=='insert' and 0<i<len(ws) and J-j<=3:
            (la,a),(lb,b)=ws[i-1],ws[i];e=la['em'];need=sum(len(x) for x in T[j:J])*.5*e
            if la is lb and b['x']-a['X']>.75*need and b['x']-a['X']>.8*e:ins.append((a,T[j:J]))
            elif la is not lb and lb['x']-left>.7*need and lb['x']-left>1.2*e and not lb.get('bul0'):ins.append((a,T[j:J]))
    for a,x in ins:a['t']+=' '+' '.join(x)
    for l in ls:
        for w in l['w']:w['t']=w.pop('o',w['t'])
        l['w']=[w for w in l['w'] if w['t']] or l['w'];l['t']=' '.join(w['t'] for w in l['w'])
def trim(ls):
    """Splits off a sentence that runs across the columns above or below a table."""
    c=Counter(round(l['x']/10) for l in ls);xs=sorted(k*10 for k,v in c.items() if v+c.get(k+1,0)>=3);xs=[x for i,x in enumerate(xs) if not i or x-xs[i-1]>34]
    if len(xs)<2:return ls,[],[]
    over=lambda l:len(l['w'])>=6 and l['x']<xs[1]-30 and l['X']>xs[1]+60;s=sorted(ls,key=lambda l:l['y']);pre=[];post=[]
    for q,o in ((s,pre),(s[::-1],post)):
        for l in q:
            if over(l) or o and abs(l['x']-o[-1]['x'])<12 and abs(l['base']-o[-1]['base'])<1.6*l['em'] and not any(z is not l and abs(z['base']-l['base'])<8 for z in ls):o.append(l)
            else:break
    if len(pre)==len(s):return ls,[],[]
    return [l for l in s if not any(l is z for z in pre+post)],pre,sorted(post,key=lambda l:l['y'])
def prose(ls,a,bg,box,ink,true):
    """A panel that holds only text, in one or more columns: returns its blocks, or None when it is a picture."""
    n=sum(len(l['w']) for l in ls)
    if n<30 or ink>.0011*(box[2]-box[0])*(box[3]-box[1]) or min(l['em'] for l in ls)<14:return None
    ls=[dict(l) for l in ls];nums=[l for l in ls if re.fullmatch(r'\d{1,2}[.)]?',l['t'])]
    for q in nums:
        m=min((l for l in ls if l not in nums and l['x']>q['X'] and abs(l['base']-q['base'])<1.1*l['em']),key=lambda l:l['x'],default=None)
        if m and m['x']-q['X']<4*m['em']:m['bul0']=True;m['no']=re.sub(r'\D','',q['t'])+'.';ls=[l for l in ls if l is not q]
    style(ls,a,bg);e=median(l['em'] for l in ls);nw=lambda g:sum(len(l['w']) for l in g)
    def gutter(g):
        g=sorted(g,key=lambda l:l['x']);X=g[0]['X'];parts=[[g[0]]]
        for l in g[1:]:
            if l['x']>X+.9*e:parts.append([])
            parts[-1].append(l);X=max(X,l['X'])
        return parts if len(parts)>1 and all(len(p)>=2 and nw(p)>=8 for p in parts) else None
    def cut(g,d=0):
        if len(g)<2 or d>5:return [[g]]
        v=gutter(g)
        if v:return [v]
        g=sorted(g,key=lambda l:l['y']);best=None
        for i in range(1,len(g)):
            gap=min(l['y'] for l in g[i:])-max(l['Y'] for l in g[:i])
            if gap>.35*e and (gutter(g[:i]) or gutter(g[i:])) and (not best or gap>best[0]):best=(gap,i)
        return cut(g[:best[1]],d+1)+cut(g[best[1]:],d+1) if best else [[g]]
    out=[]
    for parts in cut(ls):
        if len(parts)>4:return None
        got=[]
        for g in parts:
            ps=paras(g);got.append([(p,b) for p in ps for b in [block(p)] if b])
        # items that start level with each other across the columns are the rows of a table
        if len(got)>1:
            Y=[[p[0]['base'] for p,_ in g] for g in got];least=min(Y,key=len)
            if len(least)>=3 and sum(any(abs(y-z)<10 for z in o) for y in least for o in Y if o is not least)>=.7*len(least)*(len(Y)-1) and not all(p[0]['bul'] for g in got for p,_ in g[1:]):return None
        flat=[plain(b['r']) for g in got for _,b in g]
        if not flat or sum(len(x.split()) for x in flat)/len(flat)<5.5:return None
        head=lambda g:len(g)>1 and (g[0][1]['t']=='k' or len(plain(g[0][1]['r']))<=90 and (g[0][0][0]['em']>1.12*g[1][0][0]['em'] or sum(w['b'] for w in g[0][0][0]['w'])>.6*len(g[0][0][0]['w'])))
        if len(parts)>1 and all(head(g) for g in got):out.append(dict(t='cards',cap='',c=[dict(k='',h=plain(g[0][1]['r']),p=[plain(b['r']) for _,b in g[1:]]) for g in got]))
        else:
            for g in got:
                for p,b in g:
                    if p[0].get('no'):b=dict(t='li',r=b['r'],n=p[0]['no'])
                    out.append(b)
    texts=[plain(b['r']) for b in out if b.get('r')]+[y for b in out for c in b.get('c',[]) for y in [c['h'],*c['p']]]
    return out if faithful(texts,true,.2,.04) else None
def cards(ls,a,bg,box,ink,true):
    ls=[l for l in ls if l['em']>=13]
    n=sum(len(l['w']) for l in ls)
    if n<16 or n/max(1,len(ls))<2.4 or ink>.0035*(box[2]-box[0])*(box[3]-box[1]):return None
    cols=[]
    for l in sorted(ls,key=lambda l:l['x']):
        if cols and l['x']-cols[-1][0]<30:cols[-1][1].append(l)
        else:cols.append([l['x'],[l]])
    if len(cols)>5 or any(len(c[1])<2 for c in cols):return None
    style(ls,a,bg);out=[]
    for x,g in cols:
        g.sort(key=lambda l:l['y']);gap=[q['base']-p['base'] for p,q in zip(g,g[1:])];cur=[g[0]];big=1.75*median(gap) if gap else 0
        kinds=lambda l:sum(w['k'] for w in l['w'])>.6*len(l['w'])
        for p,q,d in zip(g,g[1:],gap):
            head=all(kinds(z) or re.fullmatch(r'(Part|Chapter|Step)? ?\d+',z['t']) for z in cur)
            if kinds(q) and not kinds(p) and any(kinds(z) for z in cur) or d>max(big,2.3*q['em']) and not head:out.append(cur);cur=[]
            cur.append(q)
        out.append(cur)
    res=[]
    for g in out:
        k=''
        if len(g)>1 and re.fullmatch(r'(Part|Chapter|Step)? ?\d+',g[0]['t']):k=g[0]['t'];g=g[1:]
        h=[]
        while g and len(g)>1 and (all(w['k'] for w in g[0]['w']) or g[0]['em']>1.15*g[-1]['em'] or sum(w['b'] for w in g[0]['w'])>.6*len(g[0]['w'])) and len(h)<3:h.append(g.pop(0))
        ps=[plain(runs(p)[0]) for p in paras([dict(l) for l in g])]
        res.append(((g+h)[0]['y'] if not h else h[0]['y'],(g+h)[0]['x'],dict(k=k,h=' '.join(l['t'] for l in h),p=ps)))
    if len(res)<2 or sum(bool(r[2]['h'] or r[2]['k']) for r in res)<.6*len(res) and sum(len(' '.join(r[2]['p'])) for r in res)/len(res)<45:return None
    res.sort(key=lambda r:(round(r[0]/50),r[1]));c=[r[2] for r in res];cap=''
    if len(c)>2 and not c[0]['h'] and not c[0]['k'] and all(x['h'] or x['k'] for x in c[1:]):cap=' '.join(c.pop(0)['p'])
    if sum(x['k'].isdigit() for x in c)>=len(c)-1:
        for i,x in enumerate(c):
            if len(x['h'])<3:x['h']=''
            x['k']=x['k'] or str(i+1)
    if not 2<=len(c)<=9 or not all(x['h'] or x['k'] for x in c) or any(not x['p'] or len(' '.join(x['p']).split())<4 for x in c) or any(re.search(r'\d{3}|[$%]',x['h']) and len(x['h'])<14 for x in c):return None
    if any(x['h'][:1].islower() or x['p'][0][:1].islower() for x in c) or not faithful([y for x in c for y in [x['h'],*x['p']]]+[cap],true):return None
    return dict(t='cards',cap=cap,c=c)
def join_rows(ls):
    ls=sorted(ls,key=lambda l:l['x']);out=[]
    for l in ls:
        m=next((q for q in out if abs(q['base']-l['base'])<.3*l['em'] and -6<=l['x']-q['X']<1.3*l['em']),None)
        if m:n=mk(m['w']+l['w']);n.update({k:v for k,v in m.items() if k=='bul0'});out[[i for i,q in enumerate(out) if q is m][0]]=n
        else:out.append(l)
    return out
def ocrbox(l,p=5):return[max(0,int(l['x']-p)),max(0,int(l['y']-p)),int(l['X']+p),int(l['Y']+p)]
def slide(im,tsv,true,n):
    a=np.asarray(im.convert('RGB'));H,W=a.shape[:2];ls=lines(words(tsv,true));res=dict(n=n,kick='',b=[],kind='')
    bg=np.median(a[4:12,4:200].reshape(-1,3),0).astype(int);src=[]
    if sum(len(l['w']) for l in ls)<=20 and any('SOCIAL' in l['t'] and l['y']>.8*H for l in ls):
        tk={bare(w) for w in true.split()};T=[l for l in ls if sum(bare(w['t']) in tk for w in l['w'])>=.6*len(l['w']) and 'SOCIAL' not in l['t'] and not re.fullmatch(r'(Chapter|Part|Section) ?\d+|\d+',l['t']) and l['em']>=20 and re.search(r'[A-Za-z]{2}|\d',l['t'])]
        if T:
            T.sort(key=lambda l:(round(l['base']/12),l['x']));mend(T,true);e=max(l['em'] for l in T);first=next(i for i,l in enumerate(T) if l['em']>.8*e);end=next((i for i in range(first,len(T)) if T[i]['em']<=.8*e),len(T))
            style(T,a,np.median(a[4:12,4:200].reshape(-1,3),0).astype(int));res['say']=block([dict(l,bul=False) for l in T]);res['dark']=bool(np.median(a[4:12,4:200])<128)
            res['kind']='ch';res['b']=[dict(t='ch',s=' '.join(l['t'] for l in T[first:end]),sub=' '.join(l['t'] for l in T[end:]))];return res
    foot=[l for l in ls if l['y']>.885*H and l['em']<24 or l['y']>.9*H and l['x']>.25*W or re.match(r'Sources?:',l['t']) and l['y']>.8*H]
    sy=min([l['y'] for l in foot if re.match(r'(Sources?|Note)\b',l['t'])] or [H])
    src=' '.join(l['t'] for l in sorted(ls,key=lambda l:(round(l['base']/12),l['x'])) if l['y']>=sy-2 and l['em']<24 and not re.fullmatch(r'\d+|SOCIAL.*',l['t']))
    if src:
        m=re.search(r'\bSources?:.*$',true);c=len(src.split())
        src=re.sub(r'\s+\d{1,3}$','',' '.join(m[0].split()[:c+3 if len(m[0].split())>1.5*c+3 else None])) if m else src if faithful([src],true) else ''
    w=src.split()
    if sum(len(x)==1 and x not in '&aA|' for x in w)>1 or re.search(r'[,:;] ?[,:;]|\d:\d?:',src) or (len(w)>1 and w[-1][:1] in '('):src=''
    foot=[l for l in ls if l in foot or l['y']>=sy-2]
    kick=[l for l in ls if l['Y']<.078*H and l['em']<19 and l['x']<.3*W];res['kick']=' '.join(l['t'] for l in kick)
    drop=[id(l) for l in foot+kick];ls=[l for l in ls if id(l) not in drop and re.search(r'\w',l['t'])]
    nw=sum(len(l['w']) for l in ls);big=max([l['em'] for l in ls] or [0]);white=bg.min()>250
    rb=np.median(a[4:12,-60:-4].reshape(-1,3),0).astype(int);panel=None
    if np.abs(rb-bg).max()>4:
        d=(np.abs(a[[5,H//2,H-6]].astype(int)-rb).max(-1)<=3);ok=d[0]&d[2];i=W-1
        while i>0 and ok[max(0,i-3):i+1].any():i-=1
        if .15*W<i<.85*W:panel=i
    if not panel and nw<=16 and big>=44 and (not white or big>=60) and all(l['em']>.55*big for l in ls):
        res['kind']='ch';res['b']=[dict(t='ch',s=' '.join(l['t'] for l in ls))];return res
    if not ls:
        ink=(~near(a,bg))[:int(.9*H)]
        if ink.mean()>.02:res['b']=[figure(a,bg,[0,0,W,H],[],[],src,n)]
        return res
    main=[]
    if panel:
        main=[l for l in ls if l['X']<panel+8 and l['em']>=16];rest=[l for l in ls if l not in main and l['x']>=panel-8];box=[panel+1,0,W,H]
    else:
        cand=[l for l in ls if l['em']>=20.5 and len(l['t'])>1]
        if cand:
            c=Counter()
            for l in cand:c[round(l['x']/14)]+=len(l['t'])
            c={k:v+c.get(k-1,0)+c.get(k+1,0) for k,v in c.items()};ax=max(c,key=lambda k:(c[k],-k))*14
            first=min(cand,key=lambda l:l['y']);cen=abs((first['x']+first['X'])/2-W/2)<45 and first['x']>.08*W
            if cen:
                e=max(l['em'] for l in cand if l['y']<first['y']+4*first['em'])
                main=[l for l in cand if l['em']>=.86*e and abs((l['x']+l['X'])/2-W/2)<70 or l['em']>=.86*e and any(abs(l['base']-m['base'])<6 for m in cand)]
            else:
                main=[l for l in cand if -22<=l['x']-ax<=100];tl=[l for l in cand if l['y']<min(m['y'] for m in main) and l['em']>=30 and l['x']<ax] if main else [];main+=tl
                if main:be=median(l['em'] for l in main);main+=[l for l in cand if not any(l is m for m in main) and len(l['w'])>=4 and .82*be<l['em']<1.25*be and -80<=l['x']-ax<=100]
                if len(main)>1:
                    # lines measured oddly, or missing their first words, still belong to the column they sit in
                    for _ in range(3):
                        rX=max(m['X'] for m in main);new=[]
                        for l in ls:
                            if any(l is m for m in main) or not faithful([l['t']],true,.4,.2):continue
                            n_=len(l['w']);near_=[m for m in main if 0<abs(l['base']-m['base'])<(2.7 if n_>=6 else 1.75)*be];level=any(abs(l['base']-m['base'])<8 for m in main)
                            if level or not near_:continue
                            if .62*be<l['em']<1.3*be and any(abs(l['x']-m['x'])<9 for m in near_) and l['X']<=rX+30 and (n_>=2 or l['em']>.85*be) or n_>=5 and .82*be<l['em']<1.25*be and 0<l['x']-ax<8*be and l['X']<=rX+60:
                                if l['em']<.85*be:l['em']=be
                                new.append(l)
                        if not new:break
                        main+=new
        rest=[l for l in ls if l not in main];box=[0,0,W,H]
    pbg=rb if panel else bg;base=~near(a,pbg)
    if panel:base[:,:panel+3]=False;base[int(sy-6):]=False
    base[int(.915*H):]=False
    for l in foot+kick:
        x,y,X,Y=ocrbox(l,7);base[y:Y,x:X]=False
    fig=None;fb=None;known={bare(w) for w in true.split()}
    if len(main)>1:
        m1=base.copy()
        for l in ls:
            x,y,X,Y=ocrbox(l,7);m1[y:Y,x:X]=False
        e=median(l['em'] for l in main);lx=min(l['x'] for l in main);rx=max(l['X'] for l in main);ty=min(l['y'] for l in main);by=max(l['Y'] for l in main)
        lab,k=nd.label(nd.binary_dilation(m1[::4,::4],np.ones((3,13))))
        for o in nd.find_objects(lab):
            y0,y1,x0,x1=o[0].start*4,o[0].stop*4,o[1].start*4,o[1].stop*4
            if y1-y0>9*e or x1-x0<2.5*e or x0<lx-40 or x1>rx+60 or y0<ty-3*e or y1>by+3*e:continue
            y0=max(0,y0-6);x0=max([0,x0-10]+[l['X']+2 for l in main if abs((l['y']+l['Y'])/2-(y0+y1)/2)<.5*e and l['X']<(x0+x1)/2]);new=words(ocr(a[y0:y1+8,x0:x1+10]),true)
            if len(new)<2 or sum(bare(w['t']) in known for w in new)<.85*len(new):continue
            for w in new:
                for q,z in (('x',x0),('X',x0),('y',y0),('Y',y0)):w[q]=int(w[q]/2+z)
                w['em']/=2
            for l in lines(new):
                if l['em']>.7*e:main.append(l)
        g={}
        main=join_rows(main)
    for turn in range(3):
        mask=base.copy()
        for l in main:
            x,y,X,Y=ocrbox(l,7);mask[y:Y,x:X]=False
        mask=nd.binary_opening(mask,np.ones((2,2)));fb=None
        lab,k=nd.label(nd.binary_dilation(mask[::4,::4],iterations=3));obj=nd.find_objects(lab);sz=nd.sum(mask[::4,::4],lab,range(1,k+1)) if k else [];keep=[]
        for o,s in zip(obj,sz):
            y0,y1,x0,x1=o[0].start*4,o[0].stop*4,o[1].start*4,o[1].stop*4
            m=min((l for l in main if x1-x0<2.6*l['em'] and y1-y0<2.2*l['em'] and l['y']-.8*l['em']<(y0+y1)/2<l['Y']+.5*l['em'] and -3.2*l['em']<(x0+x1)/2-l['x']<.3*l['em']),key=lambda l:abs((l['y']+l['Y'])/2-(y0+y1)/2),default=None)
            if m and not panel:m['bul0']=True;continue
            if any(y1-y0<=34 and x0>=l['x']-30 and x1<=l['X']+30 and abs(y0-l['Y'])<22 for l in main):continue
            if s>10:keep.append((x0,y0,x1,y1))
        # a mark left over inside the running text is a missed word or a bullet, not the start of a picture
        body=[l for l in main if len(l['w'])>=4 and l['em']>=19]
        if len(body)>=2 and keep:
            e=median(l['em'] for l in body);tx=min(l['x'] for l in body);tX=max(l['X'] for l in body);ty=min(l['y'] for l in main);tY=max(l['Y'] for l in main)
            small=lambda k:k[3]-k[1]<=1.9*e and k[2]-k[0]<=.75*(tX-tx) and (k[2]-k[0]<=9*e or k[3]-k[1]>10);large=[k for k in keep if not small(k)]
            def stray(k):
                if not small(k) or k[0]<tx-3.4*e or k[2]>tX+1.2*e or k[1]<ty-1.2*e or k[3]>tY+2.4*e:return False
                row=any(l['y']-.5*e<(k[1]+k[3])/2<l['Y']+.5*e for l in main) or 0<=k[1]+16-tY<1.6*e and abs(k[0]+12-tx)<.8*e;gap=min([max(q[0]-k[2],k[0]-q[2],q[1]-k[3],k[1]-q[3]) for q in large] or [999]);return row and gap>.5*e
            TT=[bare(w) for w in true.split()];ends={bare(w['t']) for l in main for w in l['w'][-2:]}|{bare(w['t']) for l in kick for w in l['w'][-1:]}
            def fresh(l):
                h=[bare(w['t']) for w in l['w'][:3]];i=next((i for i in range(1,len(TT)-2) if TT[i:i+3]==h),0);return i>0 and TT[i-1] in ends
            gone=[]
            for k in sorted(keep,key=lambda k:k[1]):
                if k[2]-k[0]>2.4*e and not stray(k):continue
                hit=[l for l in body if k[2]<=l['x']+.8*e and l['x']-k[0]<3.4*e and k[1]-.3*e<(l['y']+l['Y'])/2<k[3]+.3*e]
                if hit and k[2]-k[0]<=2.4*e:
                    for l in sorted(hit,key=lambda l:l['y']):
                        r=int(mask[l['y']:l['Y'],k[0]:max(k[0]+1,min(k[2],l['x']-3))].any(1).sum())
                        if 2<r<.45*e:l['bul0']=True
                        elif r>=.45*e and fresh(l):l['bul0']=True;l['num']=1
                    gone.append(k)
                elif stray(k):gone.append(k)
            keep=[k for k in keep if k not in gone]
        if keep:
            fb=[max(panel or 0,min(k[0] for k in keep)-14),max(0,min(k[1] for k in keep)-14),min(W,max(k[2] for k in keep)+14),min(H,max(k[3] for k in keep)+14)]
            if (fb[2]-fb[0])*(fb[3]-fb[1])<9000 or fb[3]-fb[1]<45 or fb[2]-fb[0]<60:fb=None
        if not fb or panel:break
        eat=[l for l in main if min(l['X'],fb[2])-max(l['x'],fb[0])>max(30,.35*(l['X']-l['x'])) and fb[1]+6<(l['y']+l['Y'])/2<fb[3]-6]
        if not eat and not panel:
            pp=paras([dict(l,o=l) for l in main]);low=[p for p in pp if p[0]['y']>fb[1]-30 and p[0]['em']<30]
            if len(low)>1 and all(sum(len(l['w']) for l in p)<=12 for p in low):eat+=[q['o'] for p in low for q in p]
            eat+=[q['o'] for p in pp for q in p if p[0]['em']<30 and (sum(q2['t'].count('—') for q2 in p)>3 or sum(len(q2['w']) for q2 in p)<=14 and not faithful([' '.join(q2['t'] for q2 in p)],true,.24) or not faithful([' '.join(q2['t'] for q2 in p)],true,.5,.25))]
            wide=[l for l in main if len(l['w'])>=4 and l['X']<fb[0]+60];col=median(l['x'] for l in wide) if sum(len(l['w']) for l in wide)>=35 else None
            for p in pp:
                n=sum(len(l['w']) for l in p)
                if n<=9 and p[0]['em']<30 and any(l is not q['o'] and abs(l['base']-q['base'])<7 and l['em']>.7*q['em'] for q in p for l in rest+main):eat+=[q['o'] for q in p]
            if col is not None:eat=[l for l in eat if not(l['X']<fb[0]+60 and -60<l['x']-col<60)]
        if not eat:break
        main=[l for l in main if not any(l is e for e in eat)];rest+=eat
    txt=[]
    if main:
        main.sort(key=lambda l:l['y']);mend(main,true);style(main,a,bg)
        for l in main:l['w']=[w for i,w in enumerate(l['w']) if len(w['t'])>1 or not i or bare(w['t']) in known or not w['t'].isalpha()]
        md=median([l['em'] for l in main for _ in l['w']]);title=[]
        for l in main:
            if (l['em']>=1.17*md or nw>12 and l['em']>=33 and l['em']>=1.1*main[-1]['em']) and l['em']>=27 and (not title or l['base']-title[-1]['base']<1.6*l['em']):title.append(l)
            else:break
        if len(title)==len(main) and main[0]['em']<30:title=[]
        if not title and fb and md>=33 and main[0]['x']<.12*W and sum(len(l['w']) for l in main)<=32 and len(paras([dict(l) for l in main]))==1:title=list(main)
        if title:
            r,_=runs([dict(l,bul=False) for l in title]);res['b'].append(dict(t='h',s=re.sub(r'\s*\(?\b\d\s*/\s*\d\)?$|\s*\(\d of \d\)$','',plain(r))))
        ps=paras([l for l in main if not any(l is z for z in title)]);txt=[]
        c=0
        for p in ps:
            if p[0].get('num') and p[0]['bul']:c+=1;p[0]['no']=f'{c}.'
            w=[bare(z['t']) for l in p for z in l['w'] if bare(z['t'])]
            if p[0]['y']>.84*H and 'ource' in true and sum(z in {bare(q) for q in true[true.rindex('ource'):].split()} for z in w)>=.7*len(w):continue
            if len(w)<=2 and p[0]['t'][:1].islower():continue
            if len(w)<=6 and sum(z in known for z in w)<.7*len(w):continue
            txt.append((p[0]['y'],block(p)))
    if fb:
        box=fb;inside=[l for l in rest if box[0]-9<=l['x'] and l['X']<=box[2]+9 and box[1]-9<=l['y'] and l['Y']<=box[3]+9];m2=mask.copy()
        mend(sorted(inside,key=lambda l:(round(l['x']/40),l['y'])),true,False)
        for l in inside:
            x,y,X,Y=ocrbox(l,5);m2[y:Y,x:X]=False
        loc=a.astype(int);e=((np.abs(np.diff(loc,axis=1,prepend=loc[:,:1])).max(-1)>40)|(np.abs(np.diff(loc,axis=0,prepend=loc[:1])).max(-1)>40))&m2
        e&=~nd.binary_opening(e,np.ones((1,50)))&~nd.binary_opening(e,np.ones((40,1)))
        ink=int(e[box[1]:box[3],box[0]:box[2]].sum())
        fig=grid(inside,a,box,ink,true) or cards(inside,a,pbg,box,ink,true)
        text=None
        if fig:fig['src']=src;text=fig.pop('pre',[])+[fig]+fig.pop('post',[])
        else:
            text=prose(inside,a,pbg,box,ink,true)
            if text:text[-1]['src']=src;fig=text[-1]
            else:fig=figure(a,pbg,box,main,inside,src,n);text=[fig]
    after=[b for y,b in txt if b and fig and not panel and y>box[3]-20];res['b']+=[b for _,b in txt if b and not any(b is z for z in after)]+(text if fb else [fig] if fig else [])+after
    if src and not fig and res['b']:res['b'][-1]['src']=src
    complete(res['b'],true);return res
def complete(bs,true):
    """Puts back a few words clipped off either end of a paragraph, from the PDF's own text."""
    T=true.split();N=[bare(w) for w in T];title={bare(b['s'].split()[-1]) for b in bs if b.get('s')}
    for b in bs:
        if b['t'] not in('p','k','li','q') or not b.get('r'):continue
        w=plain(b['r']).split();h=[bare(x) for x in w]
        if len(w)<5:continue
        at=lambda q:[i for i in range(len(N)-len(q)+1) if N[i:i+len(q)]==q]
        if w[0][:1].islower():
            f=at(h[:4])
            if len(f)==1:
                i=f[0]
                for j in range(i-1,max(-1,i-6),-1):
                    if re.search(r'[.!?:”"]$',T[j]):break
                    if T[j][:1].isupper() and (j==0 or re.search(r'[.!?:”"]$',T[j-1]) or N[j-1] in title):b['r'][0][0]=' '.join(T[j:i])+' '+b['r'][0][0];break
        if not re.search(r'[.!?:;,…”")]$',w[-1]):
            f=at(h[-4:])
            if len(f)==1:
                i=f[0]+4
                for j in range(i,min(len(T),i+5)):
                    if j>i and T[j][:1].isupper() and not re.search(r'[.!?…]$',T[j]):break
                    if re.search(r'[.!?:…]$',T[j]):b['r'][-1][0]+=' '+' '.join(T[i:j+1]);break
    return bs
def figure(a,bg,box,main,labels,src,n):
    hide=[]
    for l in main:
        x,y,X,Y=ocrbox(l,8)
        if x<box[2] and X>box[0] and y<box[3] and Y>box[1]:hide.append([max(x,box[0]),max(y,box[1]),min(X,box[2]),min(Y,box[3])])
    ems=sorted(l['em'] for l in labels for _ in l['w'])
    return dict(t='fig',p=n,box=[int(v) for v in box],bg='#%02x%02x%02x'%tuple(int(v) for v in bg),hide=hide,em=round(ems[len(ems)//5]) if ems else 0,alt=' '.join(l['t'] for l in sorted(labels,key=lambda l:(l['y'],l['x'])))[:400],src=src,nw=sum(len(l['w']) for l in labels))
def page(im,tsv,true,n):
    """A page of ordinary prose, upright."""
    a=np.asarray(im.convert('RGB'));H,W=a.shape[:2];ls=lines(words(tsv,true));bg=np.array([255]*3);res=dict(n=n,kick='',b=[],kind='')
    mask=~near(a,bg,5);t2=mask.copy()
    for l in ls:
        x,y,X,Y=ocrbox(l,3);t2[y:Y,x:X]=False
    textual=lambda o:t2[o[0].start*4:o[0].stop*4,o[1].start*4:o[1].stop*4].mean()<.05
    m=mask[::4,::4];lab,k=nd.label(nd.binary_closing(m,np.ones((3,3))));figs=[]
    for o in nd.find_objects(lab):
        h=(o[0].stop-o[0].start)*4;w=(o[1].stop-o[1].start)*4
        if h>130 and w>300 and not textual(o):figs.append([o[1].start*4,o[0].start*4,o[1].stop*4,o[0].stop*4])
    figs=[f for f in figs if not any(g is not f and g[0]<=f[0]+8 and g[1]<=f[1]+8 and g[2]>=f[2]-8 and g[3]>=f[3]-8 for g in figs)]
    ls=[l for l in ls if l['Y']<.955*H or not re.fullmatch(r'\d+',l['t'])];inside=lambda l,f:f[0]-5<=l['x']<=f[2] and f[1]-5<=l['y']<=f[3]
    items=[(f[1],figure(a,bg,[max(0,f[0]),f[1],min(W,f[2]),min(H,f[3])],[],[l for l in ls if inside(l,f)],'',n)) for f in figs]
    ls=[l for l in ls if not any(inside(l,f) for f in figs) and re.search(r'\w',l['t'])]
    if ls:
        ls.sort(key=lambda l:l['y']);mend(ls,true);style(ls,a,bg);md=median(l['em'] for l in ls for _ in l['w']);lx=min(l['x'] for l in ls)
        for p in paras(ls,True):
            b=block(p)
            if not b:continue
            s=plain(b['r'])
            if b['t']=='p' and (p[0]['em']>1.22*md or (re.match(r'\(?\d{1,2}[.)] ',s) and len(s)<70 and s[-1:]!='.') or (len(s)<110 and all(q=='b' for _,q in b['r']) and s[-1:]!='.')):b=dict(t='h',s=s)
            elif b['t']=='p' and len(p)<=2 and len(s)<95 and s[-1:]=='?' and s[:1].isupper():b=dict(t='h',s=s)
            elif b['t']=='p' and p[0]['x']>lx+40:b['t']='q'
            items.append((p[0]['y'],b))
    res['b']=[b for _,b in sorted(items,key=lambda i:i[0])];return res
