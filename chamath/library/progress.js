/* What has been read, where the reader is, and keeping both the same on every device.
   Progress is encrypted in the browser before it leaves; the store only holds a blob.

   read[book] = {b,o,k,c,pc,t  the place: block, fraction into it, its first words, chapter, share, when
                 s             which of N equal slices of the text have been on screen, as hex
                 f             when finished, or 0
                 r}            when last reset; a later reset beats anything older
   marks["book:block"] = {t, n: note, d: deleted} */
window.Progress=(()=>{
const N=200,NONE='0'.repeat(N/4);
const count=s=>{let n=0;for(const c of s||'')n+=[0,1,1,2,1,2,2,3,1,2,2,3,2,3,3,4][parseInt(c,16)];return n};
const or=(a,b)=>!a?b||NONE:!b?a:[...a].map((c,i)=>(parseInt(c,16)|parseInt(b[i],16)).toString(16)).join('');
const has=(s,i)=>!!s&&(parseInt(s[i>>2],16)>>(i&3)&1)===1;
const add=(s,list)=>{const a=[...(s||NONE)].map(c=>parseInt(c,16));for(const i of list)a[i>>2]|=1<<(i&3);return a.map(n=>n.toString(16)).join('')};
const upto=n=>add(NONE,Array.from({length:Math.min(N,Math.round(n*N))},(_,i)=>i));
/* Slices whose middle falls between two shares of the text. */
const slices=(a,z)=>{const l=[];for(let i=Math.max(0,Math.ceil(a*N-.5));i<N&&i+.5<z*N;i++)l.push(i);return l};
const fix=e=>e.s?e:{o:0,f:e.pc>.985?e.t:0,r:0,...e,s:upto(e.pc>.985?1:e.pc||0)};
function one(a,b){if(!a||!b)return a||b;if(a.r!==b.r)return a.r>b.r?a:b;const n=a.t!==b.t?a.t>b.t?a:b:a.pc>=b.pc?a:b;return{...n,s:or(a.s,b.s),f:Math.max(a.f,b.f)}}
function merge(x,y){const out={v:1,read:{},marks:{}};
  for(const k of new Set([...Object.keys(x.read||{}),...Object.keys(y.read||{})]))out.read[k]=one(x.read?.[k],y.read?.[k]);
  for(const k of new Set([...Object.keys(x.marks||{}),...Object.keys(y.marks||{})])){const a=x.marks?.[k],b=y.marks?.[k];out.marks[k]=!a||b&&b.t>a.t?b:a}return out}
const same=(a,b)=>{const s=o=>JSON.stringify(o,(k,v)=>v&&typeof v==='object'&&!Array.isArray(v)?Object.fromEntries(Object.entries(v).sort(([p],[q])=>p<q?-1:1)):v);return s(a)===s(b)};

/* get/set read and write this device's copy. heard() runs after another device's news is merged in. */
function syncer({url,st,get,set,heard,status}){
  const enc=new TextEncoder,dec=new TextDecoder,aad=enc.encode('progress');let K,busy=null,again=false,timer=0,edits=0;
  const b64=u=>{let s='';for(let i=0;i<u.length;i+=8192)s+=String.fromCharCode(...u.subarray(i,i+8192));return btoa(s)},un=s=>Uint8Array.from(atob(s),c=>c.charCodeAt(0));
  const seal=async o=>{const iv=crypto.getRandomValues(new Uint8Array(12)),c=new Uint8Array(await crypto.subtle.encrypt({name:'AES-GCM',iv,additionalData:aad},K,enc.encode(JSON.stringify(o)))),u=new Uint8Array(12+c.length);u.set(iv);u.set(c,12);return b64(u)};
  const unseal=async s=>{const u=un(s);return JSON.parse(dec.decode(await crypto.subtle.decrypt({name:'AES-GCM',iv:u.subarray(0,12),additionalData:aad},K,u.subarray(12))))};
  async function call(body){const c=new AbortController,t=setTimeout(()=>c.abort(),12000);try{const r=await fetch(url(),body?{method:'POST',body:JSON.stringify(body),keepalive:true,signal:c.signal}:{signal:c.signal,cache:'no-store'});if(!r.ok&&r.status!==409)throw Error('sync '+r.status);return await r.json()}finally{clearTimeout(t)}}
  async function take(r){st.set('rev',r.rev);if(!r.blob){const o=get();if(Object.keys(o.read).length||Object.keys(o.marks).length)st.set('dirty',1);return}let far;try{far=await unseal(r.blob)}catch{st.set('dirty',1);return}
    const old=get(),now=merge(old,far);if(!same(old,now)){set(now);heard(old,now)}if(!same(now,far))st.set('dirty',1)}
  async function go(){
    if(!st.get('dirty',0)){const r=await call();if(r.rev<st.get('rev',0))st.set('dirty',1);if(r.rev!==st.get('rev',0)||!st.get('met',0))await take(r);st.set('met',1)}
    for(let n=0;st.get('dirty',0)&&n<5;n++){const at=edits,r=await call({rev:st.get('rev',0),blob:await seal(get())});if(r.ok){st.set('rev',r.rev);if(edits===at)st.del('dirty');st.set('met',1)}else{await take(r);st.set('dirty',1);await new Promise(f=>setTimeout(f,Math.random()*150*n))}}
  }
  function run(){if(!K)return Promise.resolve();if(busy){again=true;return busy}clearTimeout(timer);timer=0;
    return busy=go().then(()=>status(true),()=>status(false)).finally(()=>{busy=null;if(again){again=false;if(st.get('dirty',0))run()}})}
  return{start(k){K=k;return run()},run,edit(){edits++;st.set('dirty',1);timer||=setTimeout(()=>{timer=0;run()},6000)},get on(){return!!K}};
}
return{N,NONE,count,has,add,upto,slices,fix,merge,same,syncer};
})();
