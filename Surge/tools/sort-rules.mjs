import { readFileSync, writeFileSync, readdirSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { join, basename } from 'node:path';
const root = fileURLToPath(new URL('../', import.meta.url));
const ranks = new Map(['DOMAIN','DOMAIN-SUFFIX','DOMAIN-KEYWORD','DOMAIN-WILDCARD','PROCESS-NAME','USER-AGENT','IP-CIDR','IP-CIDR6','IP-ASN','AND'].map((x,i)=>[x,i]));
function address(value) {
  const [host, prefix] = value.split('/');
  if (!host.includes(':')) return [host.split('.').reduce((a,b)=>(a<<8n)+BigInt(b),0n),Number(prefix)];
  const halves=host.split('::');
  const left=halves[0] ? halves[0].split(':') : [];
  const right=halves[1] ? halves[1].split(':') : [];
  const groups=halves.length===2 ? [...left,...Array(8-left.length-right.length).fill('0'),...right] : left;
  return [groups.reduce((a,b)=>(a<<16n)+BigInt('0x'+b),0n),Number(prefix)];
}
export function compareRules(a,b,cnLast=false) {
  if (a===b) return 0;
  if (cnLast && (a==='DOMAIN-SUFFIX,cn' || b==='DOMAIN-SUFFIX,cn')) return a==='DOMAIN-SUFFIX,cn' ? 1 : -1;
  const pa=a.split(','),pb=b.split(',');
  const rank=(ranks.get(pa[0])??8)-(ranks.get(pb[0])??8);
  if (rank) return rank;
  if (/^IP-CIDR6?$/.test(pa[0]) && pa[0]===pb[0]) {
    const [aa,ap]=address(pa[1]),[ba,bp]=address(pb[1]);
    if (aa!==ba) return aa<ba ? -1 : 1;
    if (ap!==bp) return ap-bp;
  }
  return a.toLowerCase()<b.toLowerCase() ? -1 : a.toLowerCase()>b.toLowerCase() ? 1 : a<b ? -1 : 1;
}
export function sortRuleText(text,{cnLast=false}={}) {
  const header=[],items=[];let voice;
  for (const line of text.replace(/\r\n/g,'\n').split('\n')) {
    if (line==='# BEGIN CHATGPT VOICE') { if(voice) throw Error('Nested voice block');voice=[line];continue; }
    if (voice) {
      voice.push(line);
      if(line==='# END CHATGPT VOICE') {
        const rules=voice.filter(l=>l && !l.startsWith('#')).sort((a,b)=>compareRules(a,b));
        if(!rules.length || rules.some(l=>!/^IP-CIDR6?,/.test(l))) throw Error('Invalid voice block');
        const comments=voice.slice(1,-1).filter(l=>l.startsWith('#'));
        items.push({key:rules[0],text:['# BEGIN CHATGPT VOICE',...comments,...rules,'# END CHATGPT VOICE'].join('\n')});voice=undefined;
      }
      continue;
    }
    if (!line.trim()) continue;
    if(line.startsWith('#')) header.push(line);
    else items.push({key:line,text:line});
  }
  if(voice) throw Error('Unclosed voice block');
  items.sort((a,b)=>compareRules(a.key,b.key,cnLast));
  return header.join('\n')+'\n\n'+items.map(x=>x.text).join('\n')+'\n';
}
if(process.argv[1]===fileURLToPath(import.meta.url)) {
  const mode=process.argv[2];if(!['--write','--check'].includes(mode)) throw Error('Use --write or --check');
  const dirs=[root,join(root,'SingleNode','Rules')];
  for(const dir of dirs) for(const name of readdirSync(dir).filter(n=>n.endsWith('.list'))) {
    const path=join(dir,name),old=readFileSync(path,'utf8');
    const next=sortRuleText(old,{cnLast:['CN.list','China.list'].includes(basename(path))});
    if(mode==='--write')writeFileSync(path,next);
    else if(old!==next)throw Error('Rule order differs: '+path);
  }
  console.log('Rule ordering '+(mode==='--check'?'verified':'updated'));
}
