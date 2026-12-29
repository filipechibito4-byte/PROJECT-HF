"""Executar a partir de backend/: python -m unittest discover -s tests -t ."""
import json
import os
import tempfile
import unittest
from pathlib import Path

_tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
os.environ["STORAGE_DIR"] = _tmp.name
os.environ["DATABASE_PATH"] = str(Path(_tmp.name) / "test.sqlite3")

from app import main  # noqa: E402
from app.db import connect  # noqa: E402


class ListGenerationsTest(unittest.TestCase):
    def setUp(self):
        main.startup()
        with connect() as db:
            db.execute("DELETE FROM generations")

    def add(self, request_id, status, output_image=None):
        with connect() as db:
            db.execute(
                "INSERT INTO generations(request_id,model,mode,prompt,status,output_image) VALUES(?,?,?,?,?,?)",
                (request_id, "sd15_text_to_image", "text_to_image", "um gato", status, output_image),
            )

    def test_completed_images_keep_their_url_in_the_list(self):
        image = json.dumps({"filename": "a.png", "subfolder": "", "type": "output"})
        self.add("primeira", "completed", image)
        self.add("segunda", "completed", image)
        urls = {g["request_id"]: g.get("image_url") for g in main.list_generations()["generations"]}
        self.assertEqual(urls, {
            "primeira": "/api/generations/primeira/image",
            "segunda": "/api/generations/segunda/image",
        })

    def test_generation_without_image_has_no_url(self):
        self.add("pendente", "queued")
        generation = main.list_generations()["generations"][0]
        self.assertIn("image_url", generation)
        self.assertIsNone(generation["image_url"])


if __name__ == "__main__":
    unittest.main()
