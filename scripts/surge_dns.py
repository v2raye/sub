"""Report DNS anomalies without changing the source lists."""
import concurrent.futures
import http.client
import json
import os
import threading
from pathlib import Path
from surge import ROOT, parse

local = threading.local()


def query(domain, host, path, record_type="A"):
    for _ in range(2):
        try:
            if not hasattr(local, host):
                setattr(local, host, http.client.HTTPSConnection(host, timeout=8))
            connection = getattr(local, host)
            connection.request("GET", f"{path}?name={domain}&type={record_type}",
                               headers={"Accept": "application/dns-json"})
            response = connection.getresponse()
            payload = response.read()
            if response.status != 200:
                return f"HTTP {response.status}"
            return json.loads(payload)["Status"]
        except (OSError, http.client.HTTPException, ValueError, KeyError):
            if hasattr(local, host):
                getattr(local, host).close()
                delattr(local, host)
    return "请求失败"


def check(domain):
    first = query(domain, "dns.google", "/resolve")
    if first == 0:
        return None
    second = query(domain, "cloudflare-dns.com", "/dns-query")
    return domain, first, second


def report():
    locations = {}
    for path in sorted(ROOT.glob("*.list")):
        for number, line in enumerate(path.read_text().splitlines(), 1):
            if line.strip().startswith(("DOMAIN,", "DOMAIN-SUFFIX,")):
                _, domain = parse(line.strip())
                locations.setdefault(domain, []).append(f"{path.name} L{number}")
    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        results = [row for row in pool.map(check, sorted(locations)) if row]
    summary = [f"## Surge DNS 检查 · {len(locations)} 个域名，{len(results)} 个需复核",
               "Google DNS 查询 A 记录，异常时使用 Cloudflare 复核。0 表示 NOERROR，2 表示 SERVFAIL，3 表示 NXDOMAIN。后缀本身无记录时子域仍可能可用。", "",
               "| 域名 | 位置 | Google | Cloudflare |", "|---|---|---|---|"]
    for domain, first, second in results:
        summary.append(f"| {domain} | {', '.join(locations[domain])} | {first} | {second} |")
    text = "\n".join(summary) + "\n"
    print(text)
    if "GITHUB_STEP_SUMMARY" in os.environ:
        with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a") as out:
            out.write(text)
    if not locations or all(not isinstance(row[1], int) for row in results) and len(results) == len(locations):
        raise RuntimeError("DNS queries unavailable")


if __name__ == "__main__":
    report()
