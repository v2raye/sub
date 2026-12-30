#!/usr/bin/env python3
"""Build Mihomo providers from a checked-out sub repository."""

from __future__ import annotations
import yaml
import gzip
import hashlib
import ipaddress
import os
import re
import shutil
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import unquote, urlparse


ROOT_DIR = Path(__file__).resolve().parents[1]
LINKS_FILE = ROOT_DIR / "links.txt"
OUT_DIR = ROOT_DIR / "rules"
MIHOMO_BIN = os.environ.get("MIHOMO_BIN", str(ROOT_DIR / "bin" / "mihomo"))

DOWNLOAD_RETRIES = 4
DOWNLOAD_TIMEOUT = 90
RETRY_BASE_DELAY = 5


def log(message: str) -> None:
    print(f"[build-rules] {message}", flush=True)


def die(message: str) -> None:
    raise SystemExit(f"[build-rules] ERROR: {message}")


def display_path(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT_DIR))
    except ValueError:
        return str(path)


def read_links() -> list[str]:
    if not LINKS_FILE.exists():
        die("找不到 links.txt")

    links: list[str] = []

    for raw in LINKS_FILE.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = raw.strip()

        if not line or line.startswith("#"):
            continue

        # 允许行尾注释：
        # https://example.com/private.yaml # comment
        line = line.split(" #", 1)[0].strip()

        # 兼容旧写法：
        # https://example.com/private.yaml|private|ipcidr
        # 现在只取链接本体，输出名统一从 URL 文件名自动识别
        line = line.split("|", 1)[0].strip()

        if not line.startswith(("https://", "http://")):
            die(f"无效链接: {line}")

        links.append(line)

    if not links:
        die("links.txt 没有有效链接")

    return links


def filename_from_url(url: str) -> str:
    parsed = urlparse(url)
    filename = Path(unquote(parsed.path)).name

    if not filename:
        digest = hashlib.sha256(url.encode("utf-8")).hexdigest()[:12]
        filename = f"rules-{digest}.txt"

    lower = filename.lower()

    for suffix in (".gz", ".gzip"):
        if lower.endswith(suffix):
            filename = filename[: -len(suffix)]
            break

    # 防止 URL 文件名里有不适合作为文件名的字符
    filename = re.sub(r"[^\w.\-]+", "_", filename)

    return filename


def stem_from_url(url: str) -> str:
    filename = filename_from_url(url)
    lower = filename.lower()

    for suffix in (".yaml", ".yml", ".txt", ".list", ".conf", ".rule"):
        if lower.endswith(suffix):
            return filename[: -len(suffix)]

    return Path(filename).stem or filename


def is_retryable_http_error(error: urllib.error.HTTPError) -> bool:
    return error.code in {408, 429, 500, 502, 503, 504}


def fetch_bytes(url: str, timeout: int = DOWNLOAD_TIMEOUT) -> bytes:
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "mihomo-mrs-auto-convert/1.0",
            "Accept": "*/*",
        },
    )

    last_error: BaseException | None = None

    for attempt in range(1, DOWNLOAD_RETRIES + 1):
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return response.read()
        except urllib.error.HTTPError as error:
            last_error = error

            if not is_retryable_http_error(error) or attempt == DOWNLOAD_RETRIES:
                break

            delay = RETRY_BASE_DELAY * attempt
            log(f"下载返回 HTTP {error.code}，{delay}s 后重试: {url}")
            time.sleep(delay)
        except (TimeoutError, urllib.error.URLError, OSError) as error:
            last_error = error

            if attempt == DOWNLOAD_RETRIES:
                break

            delay = RETRY_BASE_DELAY * attempt
            log(f"下载失败，{delay}s 后重试: {url} ({error})")
            time.sleep(delay)

    raise RuntimeError(f"下载失败: {url} ({last_error})")


def download(url: str, dst: Path) -> None:
    log(f"下载: {url}")

    data = fetch_bytes(url)

    if urlparse(url).path.lower().endswith((".gz", ".gzip")):
        try:
            data = gzip.decompress(data)
        except OSError as error:
            raise RuntimeError(f"gzip 解压失败: {url} ({error})") from error

    dst.write_bytes(data)


def run_convert(behavior: str, yaml_file: Path, mrs_file: Path) -> None:
    tmp_file = mrs_file.with_suffix(".mrs.tmp")

    if tmp_file.exists():
        tmp_file.unlink()

    cmd = [
        MIHOMO_BIN,
        "convert-ruleset",
        behavior,
        "yaml",
        str(yaml_file),
        str(tmp_file),
    ]

    log("执行: " + " ".join(cmd))

    subprocess.run(cmd, check=True)

    tmp_file.replace(mrs_file)

    log(f"生成: {display_path(mrs_file)}")


LOCAL = re.compile(
    r"https://raw\.githubusercontent\.com/v2raye/sub/(?:refs/heads/)?main/(Surge(?:/SingleNode)?|Clash/sources)/([\w.-]+)$"
)


def domain(value):
    if not re.fullmatch(r"[\w-]+(?:\.[\w-]+)*", value, re.ASCII):
        raise ValueError("invalid domain")
    return value.lower()


def network(value):
    if value.upper() not in ("TCP", "UDP"):
        raise ValueError("unsupported network protocol: " + value)
    return "NETWORK," + value.upper()


def convert(line):
    if line.startswith("||"):
        if not re.fullmatch(r"\|\|[\w.-]+\^", line):
            raise ValueError("conditional ABP rule")
        return "domain", "+." + domain(line[2:-1])
    for prefix, kind in [
        ("full:", "DOMAIN"),
        ("domain:", "DOMAIN-SUFFIX"),
        ("keyword:", "DOMAIN-KEYWORD"),
    ]:
        if line.startswith(prefix):
            line = kind + "," + line[len(prefix) :]
    if re.fullmatch(r"(0\.0\.0\.0|127\.0\.0\.1|::1)\s+[\w.-]+", line):
        return "domain", domain(line.split()[1])
    fields = [part.strip() for part in line.split(",")]
    head = fields[0].upper().replace("HOST", "DOMAIN", 1)
    if head in ("AND", "OR", "NOT"):
        if not line.endswith(")") or line.count("(") != line.count(")"):
            raise ValueError("invalid logical expression")

        def normalize(match):
            key, value = match.groups()
            key = key.upper().replace("HOST", "DOMAIN", 1)
            if key in ("AND", "OR", "NOT"):
                return key + ","
            value = value.strip()
            if key in ("PROTOCOL", "NETWORK"):
                return network(value)
            return {"DEST-PORT": "DST-PORT"}.get(key, key) + "," + value

        return "classical", head + "," + re.sub(
            r"(?<=\()\s*([a-zA-Z0-9-]+)\s*,\s*([^(),]*)",
            normalize,
            line.split(",", 1)[1].strip(),
        )
    if head in ("IP-CIDR", "IP-CIDR6", "IP-ASN"):
        if len(fields) == 3 and fields[-1].lower() == "no-resolve":
            fields.pop()
        if len(fields) != 2:
            raise ValueError("unexpected IP rule parameters")
        if head == "IP-ASN":
            if not fields[1].isdigit():
                raise ValueError("invalid ASN")
            return "classical", f"IP-ASN,{int(fields[1])},no-resolve"
        net = ipaddress.ip_network(fields[1])
        if net.version != (6 if head == "IP-CIDR6" else 4):
            raise ValueError("wrong IP family")
        return "ipcidr", str(net)
    if len(fields) == 2 and fields[1].lower() == "no-resolve" and "/" in fields[0]:
        return "ipcidr", str(ipaddress.ip_network(fields[0]))
    if len(fields) == 2:
        v = fields[1]
        if head in ("NETWORK", "PROTOCOL"):
            return "classical", network(v)
        if head == "DOMAIN":
            return "domain", domain(v)
        if head == "DOMAIN-SUFFIX":
            return "domain", "+." + domain(v.lstrip("."))
        if (
            head
            in (
                "DOMAIN-KEYWORD",
                "DOMAIN-WILDCARD",
                "DOMAIN-REGEX",
                "PROCESS-NAME",
                "PROCESS-PATH",
                "SRC-IP-CIDR",
                "DST-PORT",
                "SRC-PORT",
                "DEST-PORT",
            )
            and v
        ):
            return "classical", {"DEST-PORT": "DST-PORT"}.get(head, head) + "," + v
    if len(fields) == 1:
        if "/" in line:
            return "ipcidr", str(ipaddress.ip_network(line))
        for prefix in ("+.", "*.", "."):
            if line.startswith(prefix):
                return "domain", prefix + domain(line[len(prefix) :])
        if "." in line:
            try:
                ipaddress.ip_address(line)
            except ValueError:
                return "domain", domain(line)
    raise ValueError("unsupported or ambiguous rule")


def parse_rules(path):
    text = path.read_text(encoding="utf-8-sig")
    lines = text.splitlines()
    if path.suffix.lower() in (".yaml", ".yml"):
        try:
            data = yaml.safe_load(text)
        except yaml.YAMLError as exc:
            die(f"{path.name}: invalid YAML: {exc}")
        if not isinstance(data, dict) or "payload" not in data:
            die(f"{path.name}: missing YAML payload")
        lines = data["payload"]
    if not isinstance(lines, list):
        die(f"{path.name}: expected payload list")
    result = {}
    errors = []
    for number, raw in enumerate(lines, 1):
        if not isinstance(raw, str):
            die(f"{path.name}:{number}: expected a string")
        line = raw.split(" #", 1)[0].strip()
        if not line or line.startswith(("#", ";", "!", "//")):
            continue
        try:
            kind, value = convert(line)
            result.setdefault(kind, {})[value] = None
        except ValueError as err:
            errors.append(f"{path.name}:{number}: {err}: {line[:120]}")
    if errors:
        die("\n".join(errors[:20]))
    if not result:
        die(f"{path.name}: empty input")
    return {k: list(v) for k, v in result.items()}


def emit(stage, name, groups):
    path = stage / (name + ".yaml")
    if path.exists():
        die("duplicate provider " + name)
    payload = []
    for value in groups.get("domain", []):
        if value.startswith("+."):
            payload.append("DOMAIN-SUFFIX," + value[2:])
        elif value.startswith((".", "*.")):
            die("ambiguous domain pattern " + value)
        else:
            payload.append("DOMAIN," + value)
    for value in groups.get("ipcidr", []):
        prefix = "IP-CIDR6" if ":" in value else "IP-CIDR"
        payload.append(f"{prefix},{value},no-resolve")
    payload.extend(groups.get("classical", []))
    path.write_text(yaml.safe_dump({"payload": payload}, sort_keys=False, width=4096))
    kind = "domain" if "domain" in groups else "ipcidr"
    if not groups.get(kind):
        die("no MRS-compatible rules for " + name)
    source = stage.parent / (name + ".input.yaml")
    source.write_text(yaml.safe_dump({"payload": groups[kind]}))
    run_convert(kind, source, path.with_suffix(".mrs"))
    if kind == "domain" and groups.get("ipcidr"):
        source.write_text(yaml.safe_dump({"payload": groups["ipcidr"]}))
        run_convert("ipcidr", source, stage / (name + "-ipcidr.mrs"))
        log(f"{name}: IP MRS {len(groups['ipcidr'])}")
    log(f"{name}: YAML {len(payload)}, MRS {kind} {len(groups[kind])}")


def check_core(stage):
    providers = {}
    rules = []
    for path in sorted(stage.glob("*.yaml")):
        payload = yaml.safe_load(path.read_text())["payload"]
        kind = (
            "domain"
            if any(x.startswith(("DOMAIN,", "DOMAIN-SUFFIX,")) for x in payload)
            else "ipcidr"
        )
        for fmt, behavior in [("yaml", "classical"), ("mrs", kind)]:
            key = path.stem + "-" + fmt
            file = path.with_suffix("." + fmt)
            if not file.stat().st_size:
                die("empty provider " + file.name)
            providers[key] = dict(
                type="file", behavior=behavior, format=fmt, path=file.name
            )
            rules.append("RULE-SET," + key + ",DIRECT,no-resolve")
        if kind == "domain" and any(
            x.startswith(("IP-CIDR,", "IP-CIDR6,")) for x in payload
        ):
            key = path.stem + "-ipcidr"
            file = stage / (key + ".mrs")
            if not file.stat().st_size:
                die("empty IP provider " + file.name)
            providers[key] = dict(
                type="file", behavior="ipcidr", format="mrs", path=file.name
            )
            rules.append("RULE-SET," + key + ",DIRECT,no-resolve")
        for line in payload:
            base = line.removesuffix(",no-resolve")
            rules.append(base + ",DIRECT" + line[len(base) :])
    asn = stage / "ASN.mmdb"
    shutil.copyfile(ROOT_DIR / "bin" / "ASN.mmdb", asn)
    spec = stage / "check-config.tmp"
    spec.write_text(yaml.safe_dump({"rule-providers": providers, "rules": rules}))
    result = subprocess.run(
        [MIHOMO_BIN, "-t", "-d", str(stage), "-f", str(spec)],
        capture_output=True,
        text=True,
        timeout=60,
    )
    spec.unlink()
    asn.unlink()
    if result.returncode or "level=error" in (result.stdout + result.stderr).lower():
        die(result.stdout + result.stderr)
    return {p["path"]: p["behavior"] for p in providers.values()}


def validate_counts(stage, active):
    override = os.environ.get("ALLOW_DROP", "").strip()
    if override and override not in active:
        die("unknown ALLOW_DROP: " + override)

    for old in OUT_DIR.glob("*.yaml"):
        if old.stem not in active:
            log("Retiring " + old.stem)
            continue
        new = stage / old.name
        if not new.exists():
            die("missing provider: " + old.name)
        counts = [len(yaml.safe_load(p.read_text())["payload"]) for p in (old, new)]
        if counts[1] < counts[0] * 0.7 and old.stem != override:
            die(f"{old.name}: unexpected drop {counts}")
    for old in OUT_DIR.glob("*.mrs"):
        if (stage / old.name).exists():
            continue
        if old.stem in active:
            die("missing MRS: " + old.name)
        group = old.stem.removesuffix("-ipcidr")
        if group not in active:
            continue
        if group == override:
            payload = yaml.safe_load((stage / (group + ".yaml")).read_text())["payload"]
            if payload and not any(
                line.startswith(("IP-CIDR,", "IP-CIDR6,")) for line in payload
            ):
                log("Approved retirement: " + old.name)
                continue
        die(
            f"missing MRS: {old.name}; if all CIDRs were intentionally removed, set ALLOW_DROP={group}"
        )


def validate(stage, active):
    validate_counts(stage, active)
    generated = check_core(stage)
    for config in ("Smart/OpenClash.yaml", "Smart/Windows.yaml"):
        data = yaml.safe_load((ROOT_DIR / config).read_text())
        defined = data["rule-providers"]
        targets = {g["name"] for g in data["proxy-groups"]} | {"DIRECT", "REJECT"}
        used = set()
        for rule in data["rules"]:
            if rule.startswith("RULE-SET,"):
                _, key, policy, *opts = rule.split(",")
                if key not in defined or policy not in targets:
                    die("bad rule: " + rule)
                used.add(key)
        for key, provider in defined.items():
            url = provider.get("url", "")
            if not url.startswith("https://raw.githubusercontent.com/v2raye/sub/"):
                continue
            filename = urlparse(url).path.rsplit("/", 1)[-1]
            if (
                not url.endswith("/Clash/rules/" + filename)
                or filename not in generated
                or key not in used
                or provider["behavior"] != generated[filename]
                or provider["format"] != Path(filename).suffix[1:]
            ):
                die(f"{config}: broken subscription: {url}")


def main():
    OUT_DIR.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=OUT_DIR.parent) as tmp:
        root = Path(tmp)
        stage = root / "new"
        stage.mkdir()
        links = read_links()
        for url in links:
            local = LOCAL.fullmatch(url)
            if local:
                source = ROOT_DIR.parent / local[1] / local[2]
            else:
                source = root / filename_from_url(url)
                download(url, source)
            stem = stem_from_url(url)
            emit(stage, stem, parse_rules(source))
        validate(stage, {stem_from_url(url) for url in links})
        # Roll back if the second rename fails.
        backup = OUT_DIR.parent / ".mihomo-previous"
        if backup.exists():
            die("review previous backup before publishing")
        if OUT_DIR.exists():
            OUT_DIR.rename(backup)
        try:
            stage.rename(OUT_DIR)
        except BaseException:
            if backup.exists():
                backup.rename(OUT_DIR)
            raise
        if backup.exists():
            shutil.rmtree(backup)


if __name__ == "__main__":
    main()
