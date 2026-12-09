import json
import tempfile
import unittest
from pathlib import Path

from stitch_cached_chapters import stitch


class StitchTests(unittest.TestCase):
    def test_complete_range_and_format(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for number in (200, 201):
                (root / f"{number}.json").write_text(
                    json.dumps({"title": f"{number}.測試", "paragraphs": ["繁體段落" * 20]}, ensure_ascii=False),
                    encoding="utf-8",
                )
            result = stitch(root, 200, 201)
            self.assertEqual(result.count("测试"), 2)
            self.assertEqual(sum(line.startswith("　　繁体") for line in result.splitlines()), 2)
            self.assertIn("繁体段落", result)
            self.assertTrue(result.endswith("\n"))
            with self.assertRaises(FileNotFoundError):
                stitch(root, 200, 202)


if __name__ == "__main__":
    unittest.main()
