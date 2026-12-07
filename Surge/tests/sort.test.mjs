import { test } from 'node:test';
import assert from 'node:assert/strict';
import { sortRuleText } from '../tools/sort-rules.mjs';
import { updateVoice } from '../tools/update-voice.mjs';
const entries=t=>t.split('\n').filter(l=>l && !l.startsWith('#'));
test('type order, numeric IP order, AND last, and unchanged rule multiset',()=>{
 const original='# test\nAND,((PROTOCOL,UDP),(DEST-PORT,4500))\nIP-CIDR,20.0.0.10/32,no-resolve\nDOMAIN-SUFFIX,z.test\nDOMAIN-KEYWORD,abc\nIP-CIDR,20.0.0.2/32,no-resolve\nDOMAIN,z.test\nIP-CIDR6,2001:db8::10/128,no-resolve\nIP-CIDR6,2001:db8::2/128,no-resolve\n';
 const next=sortRuleText(original);
 assert.deepEqual(entries(next),['DOMAIN,z.test','DOMAIN-SUFFIX,z.test','DOMAIN-KEYWORD,abc','IP-CIDR,20.0.0.2/32,no-resolve','IP-CIDR,20.0.0.10/32,no-resolve','IP-CIDR6,2001:db8::2/128,no-resolve','IP-CIDR6,2001:db8::10/128,no-resolve','AND,((PROTOCOL,UDP),(DEST-PORT,4500))']);
 assert.deepEqual(entries(next).sort(),entries(original).sort());assert.equal(sortRuleText(next),next);
});
test('CN suffix is the final line even after IP and logical rules',()=>{
 const next=sortRuleText('# test\nDOMAIN-SUFFIX,cn\nIP-CIDR,1.2.3.4/32,no-resolve\nDOMAIN,a.test\nAND,((PROTOCOL,UDP),(DEST-PORT,4500))\n',{cnLast:true});
 assert.equal(next.split('\n').at(-2),'DOMAIN-SUFFIX,cn');
 assert.equal(sortRuleText(next,{cnLast:true}),next);
});
test('voice updates preserve markers and sort domains before numeric IPs',()=>{
 const feed={creationTime:'2026-12-07T00:00:00Z',prefixes:Array.from({length:120},(_,i)=>({ipv4Prefix:`20.0.0.${120-i}/32`}))};
 const text='# AI\n# BEGIN CHATGPT VOICE\nIP-CIDR,20.0.0.1/32,no-resolve\n# END CHATGPT VOICE\nDOMAIN-SUFFIX,openai.com\nDOMAIN,cdn.openaimerge.com\n';
 const next=sortRuleText(updateVoice(text,feed));
 assert.ok(next.indexOf('DOMAIN-SUFFIX,openai.com')<next.indexOf('# BEGIN CHATGPT VOICE'));
 assert.deepEqual(entries(next).slice(0,4),['DOMAIN,cdn.openaimerge.com','DOMAIN-SUFFIX,openai.com','IP-CIDR,20.0.0.1/32,no-resolve','IP-CIDR,20.0.0.2/32,no-resolve']);
 assert.ok(next.endsWith('# END CHATGPT VOICE\n'));assert.equal(sortRuleText(next),next);
});
