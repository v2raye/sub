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
