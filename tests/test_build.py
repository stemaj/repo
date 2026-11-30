import hashlib
import io
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import build_repo  # noqa: E402


def dummy_zip(addon_id, xml_id=None):
    xml = (
        f'<addon id="{xml_id or addon_id}" name="Dummy" version="1.2.3" provider-name="x">'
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
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "dist"
            result = build_repo.build(out, fetch=lambda gh, i: dummy_zip(i))
            self.assertEqual(result[0], ("repository.stemaj", "1.0.0"))
            self.assertTrue((out / "repository.stemaj" / "repository.stemaj-1.0.0.zip").exists())
            self.assertTrue((out / "repository.stemaj" / "icon.png").exists())
            addon_id = result[1][0]
            self.assertTrue((out / addon_id / f"{addon_id}-1.2.3.zip").exists())
            self.assertTrue((out / addon_id / "icon.png").exists())
            data = (out / "addons.xml").read_bytes()
            self.assertEqual((out / "addons.xml.md5").read_text(), hashlib.md5(data).hexdigest())

    def test_id_mismatch_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(SystemExit):
                build_repo.write_addon(dummy_zip("other.id", "x.y"), "other.id", Path(tmp))


if __name__ == "__main__":
    unittest.main()
