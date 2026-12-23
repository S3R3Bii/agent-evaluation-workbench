"""Protect the public-facing units, counts and data exports from drift."""
import csv
import io
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from scripts import reproduce
from scripts.build_explorer import snapshot


class Reproduction(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = snapshot()

    def test_null_denominators_stay_unscored(self):
        data = reproduce.summary(self.data)
        self.assertEqual(data["v5c"], {"invalid_drafts": 2, "valid_wrong_drafts": 10,
                         "invalid_reviews": 24, "accuracy": None, "brier": None})
        self.assertEqual(data["v4"]["programmed_matches"], 12)
        self.assertEqual(data["development_example"]["reference_usd"], 33)
        self.assertEqual([r["attempts"] for r in data["control_runs"]], [13, 14])
        self.assertEqual([r["held_out_accuracy"] for r in data["control_runs"]], [None, None])

    def test_tables_rebuild(self):
        tables = reproduce.exports(self.data)
        for name, raw in tables.items():
            self.assertEqual(raw, (reproduce.ROOT/"reports"/name).read_bytes())
        rows = list(csv.DictReader(io.StringIO(tables["controls-20261223.csv"].decode())))
        self.assertEqual(len(rows), 27)
        self.assertEqual(rows[2]["observed"], "null")
        self.assertEqual(rows[12]["observed"], "")
        self.assertEqual(rows[12]["control_result"], "invalid")
        self.assertEqual(rows[26]["control_result"], "wrong")
        for row in rows:
            self.assertFalse(any(cell.startswith(("=", "+", "-", "@")) for cell in row.values()))

    def test_missing_manifest_cannot_pass_default_verification(self):
        with TemporaryDirectory() as tmp, patch.object(reproduce, "ROOT", Path(tmp)):
            with self.assertRaises(FileNotFoundError):
                reproduce.verify()

    def test_source_replay_is_explicit(self):
        result = reproduce.verify(source_only=True)
        self.assertIsNone(result["manifest_entries"])
        self.assertIsNone(result["manifest_sha256"])
        self.assertEqual(result["inference_requests_on_replay"], 0)
