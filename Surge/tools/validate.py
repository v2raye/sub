"""Offline checks and routing regressions; no active Surge profile is changed."""
import ipaddress, itertools, json, re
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
order=['AI','Apple','Microsoft','Telegram','Google','Spotify','Paypal','Global','CN']
def route(h):return next((n for n in order if match(top[n],h)),None)
for h,n in {'chatgpt.com':'AI','api.anthropic.com':'AI','grok.com':'AI','bridge.claudeusercontent.com':'AI','gemini.google.com':'Google','selfie.app.google':'Google','gmail.com':'Google','github.com':'Microsoft','t.me':'Telegram','spotify.com':'Spotify','www.paypal.com':'Paypal','my.ultra.me':'Paypal','upos-hz-mirrorakam.akamaized.net':'CN','www.apple.com.cn':'CN','humb.apple.com':'Apple','twitter.com':'Global','qq.com':'CN','playstation.com.cn':'Global','challenges.cloudflare.com':'Global','js.stripe.com':'Global'}.items():assert route(h)==n,(h,route(h),n)
for h in ['unrelated.amazonaws.com','example.akamaized.net','myimg.cc.cn','not-testflight.example']:assert route(h) not in ['AI','Apple','Global'],h
single={n:rules(root/'SingleNode'/'Rules'/(n+'.list')) for n in ['DirectExceptions','Global','China']}
def single_route(h):return next((n for n in ['DirectExceptions','Global','China'] if match(single[n],h)),None)
for h,n in {'www.apple.com':'DirectExceptions','dl.delivery.mp.microsoft.com':'DirectExceptions','lenovo.com.cdn.cloudflare.net':'DirectExceptions','www.cloudflare.net':'Global','skk.moe':'Global','telegram.org':'Global','t.me':'Global','spotify.com':'Global','www.blizzard.com':'Global','battle.net':'Global'}.items():assert single_route(h)==n,(h,single_route(h),n)
for ls in single.values():assert not any('7h15.' in l or '(NOT,' in l for l in ls)
assert not any(l.startswith('AND,') for l in single['Global'][:-1])
print('Top-level rules and SingleNode routing regressions passed')
