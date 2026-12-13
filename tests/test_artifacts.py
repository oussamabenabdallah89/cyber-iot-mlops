"""Intégrité et chemins d'un paquet de déploiement sans désérialisation."""

import hashlib
import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from cyber_iot.artifacts import digest, pack_export, unpack_export, validate_export


class ArtifactTests(unittest.TestCase):
    def fixture(self, root):
        directory = root / "source"
        (directory / "model").mkdir(parents=True)
        (directory / "model/MLmodel").write_text("fixture description", encoding="utf-8")
        config = {"model_name": "fixture", "model_version": "1", "source_model_sha256": "a" * 64,
                  "decision_threshold": 0.4, "features": ["duration"]}
        manifest = {"source_model_name": "fixture", "source_model_version": "1", "source_model_uri": "models:/fixture/1",
                    "source_model_sha256": "a" * 64, "decision_threshold": 0.4, "feature_count": 1,
                    "files_sha256": {"MLmodel": digest(directory / "model/MLmodel")}}
        (directory / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
        return directory, config

    def test_roundtrip_checks_integrity_and_refuses_overwrite(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source, config = self.fixture(root)
            archive = root / "model.zip"
            sha = pack_export(source, archive, config)
            restored = root / "restored"
            self.assertEqual(unpack_export(archive, sha, restored, config), validate_export(source, config))
            for action in [lambda: pack_export(source, archive, config),
                           lambda: unpack_export(archive, sha, restored, config)]:
                with self.assertRaises(FileExistsError):
                    action()
            with self.assertRaisesRegex(ValueError, "Empreinte"):
                unpack_export(archive, "b" * 64, root / "bad", config)

    def test_changed_model_or_configuration_is_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            source, config = self.fixture(Path(temporary))
            with self.assertRaisesRegex(ValueError, "Provenance"):
                validate_export(source, dict(config, model_version="2"))
            (source / "model/extra").write_text("undeclared", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "non déclarés"):
                validate_export(source, config)
            (source / "model/MLmodel").write_text("tampered", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "altéré"):
                validate_export(source, config)

    def test_unsafe_archive_paths_are_rejected_before_writing(self):
        for name in ["../outside", "/absolute", "model/../../outside", "model\\outside", "C:/outside", "other/file"]:
            with self.subTest(name=name), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                archive = root / "bad.zip"
                with zipfile.ZipFile(archive, "w") as output:
                    # Préserver le nom brut : ZipInfo normalise les antislashs sous Windows.
                    info = zipfile.ZipInfo("placeholder")
                    info.filename = info.orig_filename = name
                    output.writestr(info, b"invalid")
                with self.assertRaises(ValueError):
                    unpack_export(archive, hashlib.sha256(archive.read_bytes()).hexdigest(), root / "destination", {})
                self.assertFalse((root / "destination").exists())


if __name__ == "__main__":
    unittest.main()
