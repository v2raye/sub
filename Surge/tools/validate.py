"""Offline checks and routing regressions; no active Surge profile is changed."""
import ipaddress, itertools, json, re, subprocess
from pathlib import Path
root=Path(__file__).resolve().parents[1]
def rules(path):return [l.strip() for l in path.read_text().splitlines() if l.strip() and not l.startswith('#')]
def match(ls,host):
 for l in ls:
  p=l.split(',')
  if p[0]=='DOMAIN' and host==p[1]:return True
  if p[0]=='DOMAIN-SUFFIX' and (host==p[1] or host.endswith('.'+p[1])):return True
 return False
names={'AI','Apple','Microsoft','Telegram','Google','Spotify','Paypal','Global','CN'}
top={p.stem:rules(p) for p in root.glob('*.list')}
assert set(top)==names
for name,ls in top.items():
 assert len(ls)==len(set(ls)),name
 for l in ls:
  p=l.split(',')
  assert p[0] not in ('DOMAIN-KEYWORD','USER-AGENT'),l
  if p[0] in ('IP-CIDR','IP-CIDR6'):ipaddress.ip_network(p[1],strict=True)
assert not any(set(top[a])&set(top[b]) for a,b in itertools.combinations(top,2))
# Even a wildcard with a fixed tail is redundant under a broader suffix.
def covered_wildcard(pattern, suffixes):
 tail=re.split(r'[*?\[\]]',pattern.lower())[-1]
 return any(tail==d or tail.endswith('.'+d) for d in suffixes)
assert covered_wildcard('copilot-reports-*.b01.azurefd.net',{'azurefd.net'})
assert not covered_wildcard('prefix-*notazurefd.net',{'azurefd.net'})
for name,ls in top.items():
 suffixes={l.split(',')[1] for l in ls if l.startswith('DOMAIN-SUFFIX,')}
 for l in ls:
  kind, value, *_ = l.split(',')
  if kind in ('DOMAIN','DOMAIN-SUFFIX'):
   labels = value.split('.')
   start = 1 if kind == 'DOMAIN-SUFFIX' else 0
   for i in range(start, len(labels)):
    parent = '.'.join(labels[i:])
    assert parent not in suffixes, (name, l, 'covered by '+parent)
  if l.startswith('DOMAIN-WILDCARD,'):assert not covered_wildcard(l.split(',')[1],suffixes),(name,l)
order=['AI','Apple','Microsoft','Telegram','Google','Spotify','Paypal','Global','CN']
def route(h):return next((n for n in order if match(top[n],h)),None)
for h,n in {'chatgpt.com':'AI','api.anthropic.com':'AI','grok.com':'AI','bridge.claudeusercontent.com':'AI','gemini.google.com':'Google','selfie.app.google':'Google','gmail.com':'Google','github.com':'Microsoft','t.me':'Telegram','spotify.com':'Spotify','www.paypal.com':'Paypal','my.ultra.me':'Paypal','upos-hz-mirrorakam.akamaized.net':'CN','www.apple.com.cn':'CN','humb.apple.com':'Apple','twitter.com':'Global','qq.com':'CN','playstation.com.cn':'Global','challenges.cloudflare.com':'Global','js.stripe.com':'Global'}.items():assert route(h)==n,(h,route(h),n)
for h,n in {'cdn.openaimerge.com':'AI','xai.chronosphere.io':'AI','chatgpt.livekit.cloud':'AI','clau.de':'AI','p.pscdn.co':'Spotify','audio-ak-spotify-com.akamaized.net':'Spotify','spoti.fi':'Spotify','login.msauth.net':'Microsoft','aadcdn.msauthimages.net':'Microsoft','github.ai':'Microsoft','labs.google':'Google','notebooklm.google':'Google','antigravity.google':'Google','capcut.com':'Global','bilibili.tv':'Global','larksuite.com':'Global','iq.com':'Global','kwai.com':'Global','vivoglobal.com':'Global','api.deepseek.com':'CN','kimi.com':'CN'}.items():assert route(h)==n,(h,route(h),n)
for host in ['bilibili.co','bilibiligame.co','biligame.co','biliintl.co','api.biliintl.com','cdn.bstarstatic.com']:
 assert route(host)=='Global',host
for host in ['doubleclick.cn','ggpht.cn','2mdn-cn.net','admob-cn.com','app-measurement-cn.com','doubleclick-cn.net','gstatic-cn.com','go.dev','golang.org']:
 assert route(host)=='Google',host
assert route('pki.goog')=='Google' and route('x.team')=='Google'
assert 'IP-ASN,132203,no-resolve' not in top['CN']
for mnc in ['260','240']:
 for geo in ['','geo.']:
  host='epdg.epc.'+geo+'mnc'+mnc+'.mcc310.pub.3gppnetwork.org'
  for prefix in ['','ss.']:assert route(prefix+host)=='Paypal',prefix+host
for host in ['braintreepayments.com','pypd.paypal-mktg.com','paypal-communication.com','paypalcorp.com','pypl.com','authentication.cardinalcommerce.com']:
 assert route(host)=='Paypal',(host,route(host))
assert route('plaid.com')!='Paypal'  # Optional bank-linking policy is not enabled by default.
for h in ['other.livekit.cloud','epdg.epc.mnc999.mcc310.pub.3gppnetwork.org']:
 assert route(h) not in ['AI','Paypal'],h
for h in ['unrelated.amazonaws.com','example.akamaized.net','myimg.cc.cn','not-testflight.example']:assert route(h) not in ['AI','Apple','Global'],h
single={n:rules(root/'SingleNode'/'Rules'/(n+'.list')) for n in ['DirectExceptions','Global','China']}
def single_route(h):return next((n for n in ['DirectExceptions','Global','China'] if match(single[n],h)),None)
for h,n in {'www.apple.com':'DirectExceptions','dl.delivery.mp.microsoft.com':'DirectExceptions','lenovo.com.cdn.cloudflare.net':'DirectExceptions','www.cloudflare.net':'Global','skk.moe':'Global','telegram.org':'Global','t.me':'Global','spotify.com':'Global','www.blizzard.com':'Global','battle.net':'Global'}.items():assert single_route(h)==n,(h,single_route(h),n)
for mnc in ['260','240']:
 for geo in ['','geo.']:
  host='ss.epdg.epc.'+geo+'mnc'+mnc+'.mcc310.pub.3gppnetwork.org'
  assert single_route(host)=='Global',host
for ls in single.values():assert not any('7h15.' in l or '(NOT,' in l for l in ls)
assert not any(l.startswith('AND,') for l in single['Global'][:-1])
subprocess.run(['node', str(root/'tools/sort-rules.mjs'), '--check'], check=True)
print('Top-level rules and SingleNode routing regressions passed')
