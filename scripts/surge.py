"""Build the three Surge subscriptions from the top-level lists."""
import argparse
import ipaddress
import json
import re
import subprocess
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "Surge"
OUTPUT = ROOT / "SingleNode"
REQUIRED = {"CN", "Telegram"}
ORDER = "DOMAIN DOMAIN-SUFFIX DOMAIN-KEYWORD IP-CIDR IP-CIDR6 IP-ASN AND".split()
VOICE = "https://openai.com/chatgpt-voice.json"
CALLING = "AND,((PROTOCOL,UDP),(OR,((DEST-PORT,500),(DEST-PORT,4500))),(IP-CIDR,208.54.0.0/16,no-resolve))"


def parse(line):
    kind, value, *options = line.split(",")
    if kind in ("DOMAIN", "DOMAIN-SUFFIX", "DOMAIN-KEYWORD"):
        if options or not re.fullmatch(r"[a-zA-Z0-9_-]+(?:\.[a-zA-Z0-9_-]+)*", value):
            raise ValueError(line)
        return kind, value.lower()
    if line == CALLING:
        return kind, line
    if options != ["no-resolve"]:
        raise ValueError(line)
    if kind == "IP-ASN" and value.isdecimal() and 0 < int(value) < 2**32:
        return kind, int(value)
    if kind in ("IP-CIDR", "IP-CIDR6") and "/" in value:
        network = ipaddress.ip_network(value, strict=True)
        if network.version == (6 if kind == "IP-CIDR6" else 4):
            return kind, network
    raise ValueError(line)


def compact(lines):
    items = {parse(line) for line in lines}
    suffixes = {v for k, v in items if k == "DOMAIN-SUFFIX"}
    networks = set()
    for kind, value in sorted(items, key=lambda p: (ORDER.index(p[0]), p[1])):
        if kind in ("DOMAIN", "DOMAIN-SUFFIX"):
            labels = value.split(".")
            start = 1 if kind == "DOMAIN-SUFFIX" else 0
            if any(".".join(labels[i:]) in suffixes for i in range(start, len(labels))):
                continue
        if kind.startswith("IP-CIDR"):
            if any(value.supernet(new_prefix=i) in networks for i in range(value.prefixlen)):
                continue
            networks.add(value)
        if kind == "AND":
            yield value
        elif kind.startswith("IP-"):
            yield f"{kind},{value},no-resolve"
        else:
            yield f"{kind},{value}"


def voice_update(text):
    raw = subprocess.check_output(["curl", "-fsS", "--retry", "2", "--max-time", "30",
                                   "--max-filesize", "1048576", VOICE])
    feed = json.loads(raw)
    begin, end = "# BEGIN CHATGPT VOICE", "# END CHATGPT VOICE"
    before, section = text.split(begin)
    old, after = section.split(end)
    stamp = feed["creationTime"]
    previous = re.search(r"^# Snapshot: (.+)$", old, re.M)[1]
    if datetime.fromisoformat(stamp) < datetime.fromisoformat(previous):
        raise ValueError("Stale voice feed")
    networks = []
    for record in feed["prefixes"]:
        (field, prefix), = record.items()
        network = ipaddress.ip_network(prefix)
        if field != f"ipv{network.version}Prefix" or network.prefixlen < (24 if network.version == 4 else 64):
            raise ValueError(record)
        networks.append(network)
    count = old.count("IP-CIDR")
    if len(set(networks)) != len(networks) or not max(100, count * .8) <= len(networks) <= max(2000, count * 4):
        raise ValueError("Duplicate or unexpected voice prefix count")
    block = [begin, "# Source: " + VOICE, "# Snapshot: " + stamp]
    for net in sorted(networks, key=lambda n: (n.version, n)):
        kind = "IP-CIDR6" if net.version == 6 else "IP-CIDR"
        block.append(f"{kind},{net},no-resolve")
    return before + "\n".join(block + [end]) + after


def build(voice=False):
    sources = {p.stem: p.read_text() for p in ROOT.glob("*.list")}
    missing = REQUIRED - set(sources)
    if missing:
        raise ValueError(f"Missing required source lists: {sorted(missing)}")
    ai_without_voice = None
    if "AI" in sources:
        if voice:
            sources["AI"] = voice_update(sources["AI"])
        # SingleNode sends unmatched traffic to the same proxy via FINAL.
        if "# BEGIN CHATGPT VOICE" in sources["AI"]:
            before, section = sources["AI"].split("# BEGIN CHATGPT VOICE")
            voice_block, after = section.split("# END CHATGPT VOICE")
            voice_lines = [line for line in voice_block.splitlines() if line and not line.startswith("#")]
            if len(voice_lines) < 100 or not all(parse(line)[0] in ("IP-CIDR", "IP-CIDR6") for line in voice_lines):
                raise ValueError("Invalid voice block")
            ai_without_voice = before + after
    groups = {"Direct": [], "Proxy": [], "Telegram": []}
    dedicated = {"CN": "Direct", "Telegram": "Telegram"}
    for name, text in sources.items():
        if name == "AI" and ai_without_voice is not None:
            text = ai_without_voice
        lines = [s.strip() for s in text.splitlines() if s.strip() and not s.strip().startswith("#")]
        if not lines:
            raise ValueError(f"Empty list: {name}")
        if name == "Apple":
            lines = [line for line in lines if line != "IP-CIDR,17.0.0.0/8,no-resolve"]
        if name == "Spotify":
            lines = [line for line in lines if line not in (
                "IP-CIDR,35.186.224.47/32,no-resolve", "IP-CIDR,104.154.127.126/32,no-resolve")]
        groups[dedicated.get(name, "Proxy")].extend(lines)
    direct = list(compact(groups["Direct"]))
    direct.remove("DOMAIN-SUFFIX,cn")
    direct.append("DOMAIN-SUFFIX,cn")
    proxy = list(compact(groups["Proxy"]))
    telegram = list(compact(groups["Telegram"]))
    outputs = {"Telegram": telegram, "Proxy": proxy, "Direct": direct}
    seen = set()
    for name, rules in outputs.items():
        conflicts = seen.intersection(rules)
        if conflicts:
            raise ValueError(f"Conflicting rules in {name}: {sorted(conflicts)}")
        seen.update(rules)
    for line in ("DOMAIN-SUFFIX,yn-tcm-hospital.com", "DOMAIN-SUFFIX,kmjt.net", "DOMAIN-SUFFIX,gstatic-cn.com"):
        if line not in direct:
            raise ValueError(line)
    for domain in ("paypal.cn", "googleapis.cn", "gstatic.cn"):
        if any(f"{kind},{domain}" in proxy for kind in ("DOMAIN", "DOMAIN-SUFFIX")):
            raise ValueError(f"{domain} should use the Direct .cn fallback")
    expected_proxy = []
    if "Paypal" in sources:
        expected_proxy.extend([CALLING, "DOMAIN-SUFFIX,ultramobile.com"])
    if "Google" in sources:
        expected_proxy.append("DOMAIN-SUFFIX,google.cn")
    if "Global" in sources:
        expected_proxy.extend(["DOMAIN-SUFFIX,workos.com", "DOMAIN-SUFFIX,workoscdn.com"])
    for line in expected_proxy:
        if line not in proxy:
            raise ValueError(line)
    OUTPUT.mkdir(exist_ok=True)
    for name, rules in outputs.items():
        header = f"# Surge {name} | Order: Telegram.list -> Proxy.list -> Direct.list"
        (OUTPUT / (name + ".list")).write_text("\n".join([header, *rules, ""]))
        print(name, len(rules))
    if voice and "AI" in sources:
        (ROOT / "AI.list").write_text(sources["AI"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--voice", action="store_true")
    build(parser.parse_args().voice)
