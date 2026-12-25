import io
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

from PIL import Image

from gourmand.backends.db import get_database
from gourmand.plugins.import_export.mycookbook_plugin.mycookbook_exporter import recipe_table_to_xml, sanitize_image_name


class RectoMCBTest(unittest.TestCase):
    def test_sanitize_image_name(self):
        input_name = "Brownies w/ caram/el"
        result = sanitize_image_name(input_name)
        self.assertEqual("Brownies with caramel", result)


class RecipeTableToXmlTest(unittest.TestCase):
    def test_export_uses_its_own_temporary_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            system_tempdir = Path(directory) / "tmp"
            system_tempdir.mkdir()

            image = io.BytesIO()
            Image.new("RGB", (1, 1)).save(image, "JPEG")
            db = get_database()
            recipe = db.add_rec({"title": "Pasta", "image": image.getvalue()})
            outfile = Path(directory) / "out.mcb"

            with mock.patch.object(tempfile, "tempdir", str(system_tempdir)):
                exporter = recipe_table_to_xml(db, [recipe], str(outfile))
                self.assertEqual(tempfile.gettempdir(), str(system_tempdir))
                exporter.do_run()

            with zipfile.ZipFile(outfile) as archive:
                self.assertEqual(sorted(archive.namelist()), ["images/Pasta.png", "out.xml"])
            self.assertEqual(list(system_tempdir.iterdir()), [])


if __name__ == '__main__':
    unittest.main()
