import io
import tempfile
import unittest
import zipfile

from PIL import Image

from gourmand.backends.db import get_database
from gourmand.plugins.import_export.mycookbook_plugin.mycookbook_exporter import recipe_table_to_xml, sanitize_image_name


def test_export_uses_its_own_temporary_directory(tmp_path, monkeypatch):
    system_tempdir = tmp_path / "tmp"
    system_tempdir.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(system_tempdir))

    image = io.BytesIO()
    Image.new("RGB", (1, 1)).save(image, "JPEG")
    db = get_database()
    recipe = db.add_rec({"title": "Pasta", "image": image.getvalue()})

    outfile = tmp_path / "out.mcb"
    exporter = recipe_table_to_xml(db, [recipe], str(outfile))
    assert tempfile.gettempdir() == str(system_tempdir)
    exporter.do_run()

    with zipfile.ZipFile(outfile) as archive:
        assert sorted(archive.namelist()) == ["images/Pasta.png", "out.xml"]
    assert list(system_tempdir.iterdir()) == []


class RectoMCBTest(unittest.TestCase):
    def test_sanitize_image_name(self):
        input_name = "Brownies w/ caram/el"
        result = sanitize_image_name(input_name)
        self.assertEqual("Brownies with caramel", result)


if __name__ == '__main__':
    unittest.main()
