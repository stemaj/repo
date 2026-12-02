import hashlib
import io
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import build_repo  # noqa: E402


def dummy_zip(addon_id, xml_id=None, version="1.2.3"):
    xml = (
        f'<addon id="{xml_id or addon_id}" name="Dummy" version="{version}" provider-name="x">'
        '<extension point="xbmc.addon.metadata"><assets><icon>icon.png</icon></assets>'
        "</extension></addon>"
    )
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr(f"{addon_id}/addon.xml", xml)
        z.writestr(f"{addon_id}/icon.png", b"png")
    return buf.getvalue()


class BuildTest(unittest.TestCase):
    def test_build(self):
        fetch = lambda gh, keep: [dummy_zip("plugin.video.dummy", version="2.0.0"),
                                  dummy_zip("plugin.video.dummy", version="1.0.0")]
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "dist"
            result = build_repo.build(out, fetch=fetch)
            self.assertEqual(result[0], ("repository.stemaj", "1.0.1"))
            self.assertEqual(result[1], ("plugin.video.dummy", "2.0.0"))
            self.assertTrue((out / "repository.stemaj" / "icon.png").exists())
            addon = out / "plugin.video.dummy"
            self.assertTrue((addon / "plugin.video.dummy-2.0.0.zip").exists())
            self.assertTrue((addon / "plugin.video.dummy-1.0.0.zip").exists())
            self.assertTrue((addon / "icon.png").exists())
            data = (out / "addons.xml").read_bytes()
            self.assertEqual((out / "addons.xml.md5").read_text(), hashlib.md5(data).hexdigest())
            self.assertIn(b'version="2.0.0"', data)
            self.assertNotIn(b'version="1.0.0"', data)
            root_index = (out / "index.html").read_text(encoding="utf-8")
            self.assertIn('href="repository.stemaj/"', root_index)
            self.assertIn('href="plugin.video.dummy/"', root_index)
            addon_index = (addon / "index.html").read_text(encoding="utf-8")
            self.assertIn('href="plugin.video.dummy-2.0.0.zip"', addon_index)
            self.assertNotIn("http", root_index + addon_index)

    def test_id_mismatch_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(SystemExit):
                build_repo.write_addon(dummy_zip("other.id", "x.y"), "other.id", Path(tmp))


if __name__ == "__main__":
    unittest.main()
