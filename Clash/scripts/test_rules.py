import tempfile
import unittest
from pathlib import Path
import build_mrs as b


class Conversion(unittest.TestCase):
    def test_logic_retains_conditions(self):
        line = "AND,((PROTOCOL,UDP),(OR,((DEST-PORT,500),(DEST-PORT,4500))),(IP-CIDR,208.54.0.0/16,no-resolve))"
        kind, value = b.convert(line)
        self.assertEqual(kind, "classical")
        self.assertEqual(
            value, line.replace("PROTOCOL", "NETWORK").replace("DEST-PORT", "DST-PORT")
        )

    def test_preserve_conditions(self):
        for line in (
            "IP-ASN,714,no-resolve",
            "DOMAIN-KEYWORD,google",
            "DOMAIN-WILDCARD,*.example.org",
        ):
            self.assertEqual(b.convert(line), ("classical", line))
        for line in (
            "||example.com^$third-party",
            "DOMAIN,x.org,REJECT",
            "IP-CIDR,1.2.3.4/24",
            "@@||example.com^",
        ):
            with self.assertRaises(ValueError):
                b.convert(line)

    def test_deduplicate(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "rules.yaml"
            p.write_text(
                "payload:\n  - IP-CIDR,10.0.0.0/8,no-resolve\n  - 10.0.0.0/8\n"
            )
            self.assertEqual(b.parse_rules(p), {"ipcidr": ["10.0.0.0/8"]})


from unittest.mock import patch


class Pipeline(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_logical_rules(self):
        self.assertEqual(
            b.convert("OR,((HOST,a.com),(HOST-SUFFIX,b.com))")[1],
            "OR,((DOMAIN,a.com),(DOMAIN-SUFFIX,b.com))",
        )
        for proto in ("HTTP", "HTTPS", "QUIC"):
            for line in ("PROTOCOL," + proto, "NOT,((PROTOCOL," + proto + "))"):
                with self.assertRaisesRegex(ValueError, "protocol"):
                    b.convert(line)

    def test_bad_yaml(self):
        p = self.root / "Bad.YAML"
        for data in ("bad: 1", "payload: [2]", "payload: ["):
            p.write_text(data)
            with self.assertRaisesRegex(SystemExit, "Bad.YAML"):
                b.parse_rules(p)

    def test_asn(self):
        p = self.root / "Test.list"
        p.write_text("ip-asn, 714\nIP-ASN,714,NO-RESOLVE\n")
        self.assertEqual(b.parse_rules(p), {"classical": ["IP-ASN,714,no-resolve"]})

    def test_links_and_gzip(self):
        url = "https://example.org/example.YAML.gz?revision=1"
        p = self.root / "links.txt"
        p.write_text("# comment\n" + url + " # note")
        with (
            patch.object(b, "LINKS_FILE", p),
            patch.object(b, "fetch_bytes", return_value=b.gzip.compress(b"data")),
        ):
            self.assertEqual(b.read_links(), [url])
            b.download(url, self.root / "out")
            self.assertEqual((self.root / "out").read_bytes(), b"data")

    def test_drop_and_retirement(self):
        stage = self.root / "stage"
        stage.mkdir()
        (self.root / "A.yaml").write_text("payload: [a,b,c,d]")
        (self.root / "A.mrs").touch()
        with (
            patch.object(b, "OUT_DIR", self.root),
            patch.dict(b.os.environ, {"ALLOW_DROP": ""}),
        ):
            b.validate_counts(stage, set())
            with self.assertRaisesRegex(SystemExit, "missing provider"):
                b.validate_counts(stage, {"A"})
            (stage / "A.yaml").write_text("payload: [a]")
            (stage / "A.mrs").touch()
            with self.assertRaisesRegex(SystemExit, "unexpected drop"):
                b.validate_counts(stage, {"A"})
            with patch.dict(b.os.environ, {"ALLOW_DROP": "A"}):
                b.validate_counts(stage, {"A"})

    def test_emit(self):
        stage = self.root / "stage"
        stage.mkdir()

        def convert(kind, src, dst):
            dst.write_text(kind)

        with patch.object(b, "run_convert", convert):
            b.emit(
                stage, "Test", {"domain": ["+.example.org"], "ipcidr": ["10.0.0.0/8"]}
            )
        self.assertEqual((stage / "Test-ipcidr.mrs").read_text(), "ipcidr")
        self.assertEqual((stage / "Test.mrs").read_text(), "domain")

    def test_nested_lowercase_and_ipv6(self):
        value = "and,((or,((ip-cidr6,2001:db8::/32),(host,example.org))),(not,((protocol,tcp))))"
        self.assertEqual(
            b.convert(value)[1],
            "AND,((OR,((IP-CIDR6,2001:db8::/32),(DOMAIN,example.org))),(NOT,((NETWORK,TCP))))",
        )
        self.assertEqual(b.convert("10.0.0.0/8,NO-RESOLVE"), ("ipcidr", "10.0.0.0/8"))

    def test_remove_ip_split_only(self):
        stage = self.root / "stage"
        stage.mkdir()
        (self.root / "A-ipcidr.mrs").touch()
        (self.root / "A.mrs").touch()
        (stage / "A.mrs").touch()
        payload = stage / "A.yaml"
        payload.write_text("payload: ['DOMAIN,example.org']")
        with (
            patch.object(b, "OUT_DIR", self.root),
            patch.dict(b.os.environ, {"ALLOW_DROP": ""}),
        ):
            with self.assertRaisesRegex(SystemExit, "missing MRS"):
                b.validate_counts(stage, {"A"})
            with patch.dict(b.os.environ, {"ALLOW_DROP": "A"}):
                b.validate_counts(stage, {"A"})
                payload.write_text("payload: ['IP-CIDR6,2001:db8::/32,no-resolve']")
                with self.assertRaisesRegex(SystemExit, "missing MRS"):
                    b.validate_counts(stage, {"A"})
                payload.write_text("payload: ['DOMAIN,example.org']")
                (stage / "A.mrs").unlink()
                with self.assertRaisesRegex(SystemExit, "missing MRS: A.mrs"):
                    b.validate_counts(stage, {"A"})

    def test_validate_allows_unlisted_subscription(self):
        stage = self.root / "stage"
        stage.mkdir()
        (stage / "Apple.yaml").write_text("payload: ['DOMAIN,apple.com']")
        cfg = (
            "proxy-groups:\n  - name: PROXY\n"
            "rule-providers:\n"
            "  local-AI: {behavior: classical, format: yaml, url: 'https://raw.githubusercontent.com/v2raye/sub/main/Clash/rule/mihomo/AI.yaml'}\n"
            "  local-Apple: {behavior: classical, format: yaml, url: 'https://raw.githubusercontent.com/v2raye/sub/main/Clash/rule/mihomo/Apple.yaml'}\n"
            "rules:\n"
            "  - RULE-SET,local-AI,PROXY\n"
            "  - RULE-SET,local-Apple,PROXY\n"
        )
        (self.root / "config.yaml").write_text(cfg)
        (self.root / "smart.yaml").write_text(cfg)
        with (
            patch.object(b, "ROOT_DIR", self.root),
            patch.object(b, "validate_counts"),
            patch.object(b, "check_core"),
        ):
            b.validate(stage, {"Apple"})
