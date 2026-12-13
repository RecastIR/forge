"""Mutation controls against the retained artifact. No child is launched."""
from io import BytesIO
import json
from types import SimpleNamespace
import unittest
from zipfile import ZipFile

import verify


class Replay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        verify.producer()
        raw = verify.verified(verify.HERE / "windows.zip", verify.ARCHIVE)
        with ZipFile(BytesIO(raw)) as archive:
            cls.files = {name: archive.read(name) for name in archive.namelist()}
            cls.env = json.loads(cls.files["output/environment.json"])
            _, cls.corpus = verify.replay(archive, cls.env)

    def test_evidence_changes(self):
        for path, message in (("output/null-left/stderr.bin", "ZIP membership"),
                              ("output/startup/stdout.bin", "bad stdout receipt"),
                              ("output/observations.json", "raw replay differs")):
            with self.subTest(path=path):
                files = self.files.copy()
                if files[path]:
                    files[path] += b" "
                else:
                    del files[path]
                archive = SimpleNamespace(namelist=files.keys, read=files.__getitem__)
                with self.assertRaisesRegex(ValueError, message):
                    verify.replay(archive, self.env)

    def test_semantic_changes(self):
        # Mutate both C groups together so agreeing with one another cannot mask a wrong result.
        for case, field, replacement in (("forward", "result", -1), ("byte-255-0", "result", -1),
                                         ("mixed", "errno", 0), ("readonly", "last_error", 0),
                                         ("embedded", "left", "00" * 16), ("overlap", "callbacks", 1),
                                         ("null-left", "errno", 72), ("null-right", "result", -1)):
            with self.subTest(case=case, field=field):
                groups = json.loads(self.files["output/observations.json"])["groups"]
                for group in groups:
                    for row in group["rows"]:
                        if row["case"] == case:
                            row["after"][field] = replacement
                with self.assertRaises(ValueError):
                    verify.assess(groups, self.corpus)


if __name__ == "__main__":
    unittest.main(verbosity=2)
