// Validates chamath/issues.js before a weekly issue ships. Run: node chamath/tools/check.mjs
import {readFileSync} from 'node:fs';
const src=readFileSync(new URL('../issues.js',import.meta.url),'utf8'),bad=[];
const need=(ok,msg)=>{if(!ok)bad.push(msg)};
const text=(v,max)=>typeof v==='string'&&v.trim().length>0&&v.length<=max;
const link=u=>{try{const x=new URL(u);return x.protocol==='https:'&&/(^|\.)socialcapital\.com$|^chamath\.substack\.com$/.test(x.hostname)&&!x.search}catch{return false}};
const lum=h=>{const c=h.length===4?[...h.slice(1)].map(x=>x+x):h.slice(1).match(/../g);const [r,g,b]=c.map(x=>{x=parseInt(x,16)/255;return x<=.03928?x/12.92:((x+.055)/1.055)**2.4});return .2126*r+.7152*g+.0722*b};
let d;
try{d=JSON.parse(src.replace(/^window\.CHAMATH = /,'').replace(/;\s*$/,''))}catch(e){console.error('issues.js is not `window.CHAMATH = <JSON>;`: '+e.message);process.exit(1)}
const ids=new Set(['neoclouds','ca-financial-audit','compute-financialization','glp1','autonomous-driving','cyberwarfare','privacy-tokens']);
for(const i of d.issues){
  const n=i.id;
  need(/^[a-z0-9-]{3,60}$/.test(n)&&!ids.has(n),`${n}: id must be a new lowercase slug`);ids.add(n);
  need(/^\d{1,2} [A-Z][a-z]{2} 20\d\d$/.test(i.date),`${n}: date like 26 Dec 2026`);
  need(text(i.title,120)&&!i.title.includes('…'),`${n}: full title`);need(!i.short||text(i.short,55),`${n}: short title up to 55 characters`);
  need(text(i.dek,200),`${n}: dek`);need(text(i.by,60),`${n}: by`);
  need(['full','intro'].includes(i.access),`${n}: access is full or intro`);
  need(link(i.url),`${n}: url must be the clean original link, no query string`);
  const words=Array.isArray(i.brief)?i.brief.join(' ').split(/\s+/).length:0;
  need(i.brief?.length>=3&&i.brief.length<=5&&words>=90&&words<=260,`${n}: brief is 3 to 5 paragraphs, 90 to 260 words (now ${words})`);
  const hex=['c','on','mark'].every(k=>/^#([0-9a-f]{3}|[0-9a-f]{6})$/i.test(i[k]));need(hex,`${n}: c, on and mark are hex colours`);
  if(hex){const a=lum(i.c),b=lum(i.on);need((Math.max(a,b)+.05)/(Math.min(a,b)+.05)>=4.5,`${n}: text contrast on the cover is under 4.5`)}
  need(typeof i.svg==='string'&&i.svg.startsWith('<rect width="400" height="500"')&&i.svg.length<9000,`${n}: svg starts with a 400x500 ground`);
  need(!/<(script|style|foreignObject|image|use|a|iframe|animate|set)\b|\son\w+\s*=|href|url\(|javascript:/i.test(i.svg||''),`${n}: svg may only hold plain shapes`);
  if(i.chart){need(text(i.chart.title,90)&&text(i.chart.note,220),`${n}: chart title and note`);
    need(i.chart.rows?.length>=2&&i.chart.rows.every(r=>r.length===4&&text(r[0],60)&&text(r[1],24)&&+r[2]>=0&&+r[3]>0&&+r[2]+ +r[3]<=100.01),`${n}: chart rows are [label, value, start %, width %]`)}
}
for(const l of d.latest)need(text(l.title,140)&&text(l.date,12)&&text(l.by,60)&&link(l.url)&&['full','intro','email'].includes(l.access),`latest: ${l.title}`);
need(d.latest.length<=8,'latest: keep at most 8');
if(bad.length){console.error(bad.join('\n'));process.exit(1)}
console.log(`OK: ${d.issues.length} issues, ${d.latest.length} latest`);
