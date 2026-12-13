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
SOURCES = set("AI Apple CN Global Google Microsoft Paypal Spotify Telegram X".split())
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


DATA = Path(__file__).resolve().parent / "direct"


def domain_parents(domain):
    labels = domain.split(".")
    for index in range(len(labels)):
        yield ".".join(labels[index:])


def merge_direct(local, priority):
    curated = {line.strip() for line in (DATA / "exclude.txt").read_text().splitlines()
               if line.strip() and not line.startswith("#")}
    blocked = {line.split(",")[1] for line in priority if line.startswith("DOMAIN-SUFFIX,")}
    exact = {line.split(",")[1] for line in priority if line.startswith("DOMAIN,")}
    combined = []
    for line in local:
        if line.startswith(("DOMAIN,", "DOMAIN-SUFFIX,")):
            if curated.intersection(domain_parents(line.split(",")[1])):
                continue
        combined.append(line)
    snapshot = DATA / "upstream.txt"
    if snapshot.exists():
        missing = set((DATA / "unresolved.txt").read_text().splitlines())
        skip = blocked | curated | missing
        upstream = snapshot.read_text().splitlines()
        if len(upstream) < 80000:
            raise ValueError("Incomplete upstream snapshot")
        for line in upstream:
            kind, domain = parse(line)
            if kind not in ("DOMAIN", "DOMAIN-SUFFIX"):
                raise ValueError(line)
            if domain in exact or skip.intersection(domain_parents(domain)):
                continue
            combined.append(line)
    return list(compact(combined))


def build(voice=False):
    sources = {p.stem: p.read_text() for p in ROOT.glob("*.list")}
    if set(sources) != SOURCES:
        raise ValueError(f"Check source lists: {set(sources) ^ SOURCES}")
    if voice:
        sources["AI"] = voice_update(sources["AI"])
    groups = {"Direct": [], "Proxy": [], "Telegram": []}
    dedicated = {"CN": "Direct", "Telegram": "Telegram"}
    for name, text in sources.items():
        lines = [s.strip() for s in text.splitlines() if s.strip() and not s.strip().startswith("#")]
        if not lines:
            raise ValueError(f"Empty list: {name}")
        groups[dedicated.get(name, "Proxy")].extend(lines)
    direct = merge_direct(groups["Direct"], groups["Proxy"] + groups["Telegram"])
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
    for line in ("DOMAIN-SUFFIX,yn-tcm-hospital.com", "DOMAIN-SUFFIX,kmjt.net"):
        if line not in direct:
            raise ValueError(line)
    for line in (CALLING, "DOMAIN-SUFFIX,ultramobile.com", "DOMAIN-SUFFIX,paypal.cn",
                 "DOMAIN-SUFFIX,google.cn", "DOMAIN-SUFFIX,sony.cn"):
        if line not in proxy:
            raise ValueError(line)
    if sources["AI"].count("IP-CIDR") < 100:
        raise ValueError("Missing voice data")
    OUTPUT.mkdir(exist_ok=True)
    for name, rules in outputs.items():
        header = f"# Surge {name} | Order: Telegram.list -> Proxy.list -> Direct.list"
        if name == "Direct" and (DATA / "upstream.txt").exists():
            header += "\n# Modified domain lists: SukkaW/Surge (AGPL-3.0), Loyalsoldier/surge-rules (GPL-3.0)"
            header += "\n# Sources and licenses: https://github.com/v2raye/sub/tree/main/scripts/direct"
        (OUTPUT / (name + ".list")).write_text("\n".join([header, *rules, ""]))
        print(name, len(rules))
    if voice:
        (ROOT / "AI.list").write_text(sources["AI"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--voice", action="store_true")
    build(parser.parse_args().voice)
