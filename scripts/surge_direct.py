"""Weekly refresh of public domain rules. No IP, process or user-agent imports."""
import concurrent.futures
import os
import socket
import subprocess
import time
from pathlib import Path

from surge import compact, parse
from surge_dns import query

DATA = Path(__file__).resolve().parent / "direct"
FEEDS = [
    ("https://ruleset.skk.moe/List/non_ip/domestic.conf", 600),
    ("https://ruleset.skk.moe/List/non_ip/direct.conf", 100),
    ("https://raw.githubusercontent.com/Loyalsoldier/surge-rules/release/ruleset/direct.txt", 80000),
]


def download(url, minimum):
    body = subprocess.check_output(["curl", "--proto", "=https", "-fsS", "--max-time", "90",
                                    "--retry", "3", "--max-filesize", "12000000", url])
    rules = []
    for line in body.decode("utf-8-sig").splitlines():
        line = line.strip()
        if line.startswith(("DOMAIN,", "DOMAIN-SUFFIX,")):
            kind, domain = parse(line)
            if domain != "7h15.rul353t.1s.m4d3.by.sukk4w.skk.moe":
                rules.append(f"{kind},{domain}")
    if len(rules) < minimum or len(rules) > 250000:
        raise ValueError(f"Unexpected size for {url}: {len(rules)}")
    print(url, len(rules), flush=True)
    return rules


def unresolved(domain):
    # Use the runner resolver for initial screening. An empty A record alone
    # never disqualifies a suffix. Confirm negative answers independently.
    try:
        socket.getaddrinfo(domain + ".", None, socket.AF_INET, socket.SOCK_STREAM)
        return False
    except socket.gaierror:
        return True


def confirmed_missing(domain):
    if query(domain, "dns.google", "/resolve") != 3:
        return False
    if query(domain, "cloudflare-dns.com", "/dns-query") != 3:
        return False
    return query(domain, "cloudflare-dns.com", "/dns-query", "NS") == 3


def screen(domains, check, workers, rate):
    def limited(domain):
        start = time.monotonic()
        result = check(domain)
        time.sleep(max(0, workers / rate - (time.monotonic() - start)))
        return result

    flagged = set()
    with concurrent.futures.ThreadPoolExecutor(workers) as pool:
        for pos, (domain, result) in enumerate(zip(domains, pool.map(limited, domains)), 1):
            if result:
                flagged.add(domain)
            if pos % 10000 == 0:
                print("Checked", pos, "candidates", len(flagged), flush=True)
    return flagged


def refresh():
    lines = []
    for url, minimum in FEEDS:
        lines.extend(download(url, minimum))
    rules = list(compact(lines))
    domains = [line.split(",")[1] for line in rules if "." in line]
    candidates = screen(domains, unresolved, 80, 380)
    if len(candidates) > len(domains) * 0.35 or not candidates:
        raise RuntimeError("Abnormal DNS results, keeping previous snapshot")
    missing = screen(sorted(candidates), confirmed_missing, 10, 32)
    if len(missing) > len(domains) * 0.12 or not missing:
        raise RuntimeError("Check DNS confirmation before publishing")
    previous = DATA / "upstream.txt"
    if previous.exists() and len(rules) < len(previous.read_text().splitlines()) * 0.9:
        raise ValueError("Unexpected upstream size drop")
    previous.write_text("\n".join(rules) + "\n")
    (DATA / "unresolved.txt").write_text("\n".join(sorted(missing)) + "\n")
    summary = (f"上游域名规则 {len(lines)} 条，合并去重后 {len(rules)} 条，"
               f"DNS 复核候选 {len(candidates)} 个，双重 NXDOMAIN 且 NS 不存在 {len(missing)} 个。")
    print(summary)
    if "GITHUB_STEP_SUMMARY" in os.environ:
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as out:
            print(summary, file=out)


if __name__ == "__main__":
    refresh()
