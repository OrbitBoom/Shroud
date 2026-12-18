"""Synthetic examples only. They do not represent players."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from uuid import uuid4

from tools.story_report import summarize


class SyntheticStoryReports(unittest.TestCase):
    def test_overlap_and_missingness(self):
        with TemporaryDirectory() as root:
            path = Path(root) / "synthetic.json"
            row = dict(rules=6, attemptID=str(uuid4()), sessionID=str(uuid4()), stage=3,
                       pace=0, fighter="Ink", assisted=False, won=True, dusk=True,
                       expedition=False, opportunities={"parry": -1, "mirror": 1})
            data = dict(format="shroud-native-6", report=str(uuid4()), rows=[row])
            path.write_text(json.dumps(data))
            summary = summarize([path, path])
            self.assertEqual(summary["attempts"], 1)
            self.assertEqual(summary["duplicate_rows"], 1)
            self.assertEqual(summary["manual_responses"]["parry"]["negative"], 1)
            self.assertEqual(summary["manual_responses"]["cover"]["unobserved"], 1)
            self.assertEqual(summary["outcomes_by_level_pace_fighter_controls"]["22/0/Ink/manual"]["clears"], 1)
            path.write_text(json.dumps(dict(data, rows=[dict(row, pace=3)])))
            self.assertIn("22/3/Ink/manual", summarize([path])["outcomes_by_level_pace_fighter_controls"])
            for invalid in ({"pace": 4}, {"pace": True}, {"fighter": "other"}, {"stage": -1},
                            {"opportunities": {"parry": 7}}, {"assisted": True}):
                path.write_text(json.dumps(dict(data, rows=[dict(row, **invalid)])))
                with self.assertRaises(ValueError):
                    summarize([path])
