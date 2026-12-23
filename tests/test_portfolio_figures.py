"""Keep the public comparisons tied to specific observations and denominators."""
from copy import deepcopy
import json
from pathlib import Path
import unittest
from xml.etree import ElementTree

from scripts.build_explorer import snapshot
from scripts.build_portfolio_figures import figures

ROOT = Path(__file__).resolve().parents[1]


class PortfolioEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = snapshot()
        cls.rendered = figures(cls.data)

    def test_embedded_accessible_figures(self):
        self.assertEqual(set(self.rendered), {"refund.svg", "controls.svg", "agreement.svg"})
        for name, raw in self.rendered.items():
            self.assertEqual(raw, (ROOT / "figures" / name).read_bytes())
            svg = ElementTree.fromstring(raw)
            self.assertEqual(svg.get("role"), "img")
            for identifier in svg.get("aria-labelledby").split():
                self.assertTrue(svg.find(f"*[@id='{identifier}']").text)
            for node in svg.iter():
                self.assertIn(node.tag.split("}")[-1], {"svg", "title", "desc", "g", "text", "rect"})
                self.assertFalse(any(k.startswith("on") or "href" in k for k in node.attrib))

    def test_wrong_submissions_match_request_labels(self):
        root = ElementTree.fromstring(self.rendered["agreement.svg"])
        fields = [n.text for n in root.findall(".//{*}text")]
        self.assertEqual([x for x in fields if x.startswith("R") and x[1:].isdigit()],
                         ["R02", "R03", "R06", "R07", "R10", "R11"])
        cells = [x for x in fields if x in ("Pass", "Hold")]
        self.assertEqual(cells[:6], ["Hold", "Hold", "Pass", "Pass", "Hold", "Hold"])
        self.assertEqual(cells[6:12], ["Pass", "Hold", "Pass", "Pass", "Pass", "Hold"])
        self.assertEqual(cells[12:], ["Hold"] * 6)

    def test_fail_closed_when_the_source_changes(self):
        changed = deepcopy(self.data)
        changed["dev"]["rows"][1]["amount"] = 4
        with self.assertRaisesRegex(ValueError, "refund trace"):
            figures(changed)
        changed = deepcopy(self.data)
        changed["paired"]["controls"][-1]["observed"] = "reject"
        with self.assertRaisesRegex(ValueError, "two stopped control runs"):
            figures(changed)

    def test_portfolio_and_readme_agree(self):
        card = json.loads((ROOT / "docs" / "portfolio-card.json").read_text("utf8"))
        self.assertTrue(card["featured"])
        self.assertTrue(card["portfolio"].endswith("/?focus=" + card["id"]))
        self.assertTrue(card["report"].startswith(card["repository"] + "/blob/main/"))
        for key in ("title", "portfolio", "dashboard"):
            self.assertIn(card[key], (ROOT / "README.md").read_text("utf8"))
