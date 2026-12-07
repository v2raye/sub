import { readFileSync, writeFileSync, renameSync, unlinkSync } from 'node:fs';
import { isIP } from 'node:net';
import { fileURLToPath } from 'node:url';
import { sortRuleText } from './sort-rules.mjs';
const path = fileURLToPath(new URL('../AI.list', import.meta.url));
const begin = '# BEGIN CHATGPT VOICE';
const end = '# END CHATGPT VOICE';
export function updateVoice(text, feed) {
  if (text.split(begin).length !== 2 || text.split(end).length !== 2 || text.indexOf(begin) > text.indexOf(end)) throw Error('Invalid voice section markers');
  if (!feed || !Array.isArray(feed.prefixes) || !Number.isFinite(Date.parse(feed.creationTime))) throw Error('Invalid voice feed');
  const prefixes = feed.prefixes.map(p => {
    const keys = Object.keys(p);
    if (keys.length !== 1 || !['ipv4Prefix', 'ipv6Prefix'].includes(keys[0])) throw Error('Unexpected prefix record');
    const value = p[keys[0]];
    if (typeof value !== 'string') throw Error('Invalid prefix');
    const [host, bits, extra] = value.split('/');
    const version = isIP(host);
    if (extra || !version || !/^\d+$/.test(bits ?? '') || Number(bits) > (version === 4 ? 32 : 128) || (version === 4 ? Number(bits) < 24 : Number(bits) < 64) || (keys[0] === 'ipv4Prefix') !== (version === 4)) throw Error('Invalid or unexpectedly broad prefix: ' + value);
    return `${version === 4 ? 'IP-CIDR' : 'IP-CIDR6'},${value},no-resolve`;
  });
  const unique = [...new Set(prefixes)].sort();
  if (unique.length !== prefixes.length) throw Error('Duplicate feed prefixes');
  const previous = text.slice(text.indexOf(begin), text.indexOf(end));
  const oldDate = /^# Snapshot: (.+)$/m.exec(previous)?.[1];
  if (oldDate && Date.parse(feed.creationTime) < Date.parse(oldDate)) throw Error('Voice feed moved backwards');
  const oldCount = previous.split('\n').filter(l => /^IP-CIDR6?,/.test(l)).length;
  if (unique.length < Math.max(100, Math.ceil(oldCount * 0.8)) || unique.length > Math.max(2000, oldCount * 4)) throw Error('Voice count outside safety limits');
  const block = `${begin}\n# Source: https://openai.com/chatgpt-voice.json\n# Snapshot: ${feed.creationTime}\n${unique.join('\n')}\n${end}`;
  return text.slice(0, text.indexOf(begin)) + block + text.slice(text.indexOf(end) + end.length);
}
if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const response = await fetch('https://openai.com/chatgpt-voice.json', { signal: AbortSignal.timeout(30000), redirect: 'error' });
  if (!response.ok) throw Error('Voice download failed: ' + response.status);
  const body = await response.text();
  if (body.length > 1048576) throw Error('Voice feed too large');
  const next = sortRuleText(updateVoice(readFileSync(path, 'utf8'), JSON.parse(body)));
  const temp = path + '.tmp';
  try { writeFileSync(temp, next); renameSync(temp, path); } finally { try { unlinkSync(temp); } catch {} }
  console.log('Updated AI.list voice section');
}
