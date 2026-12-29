"""Executar a partir de backend/: python -m unittest discover -s tests -t ."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


class ListGenerationsTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        # Importar só aqui: a configuração é lida no import e outros testes definem a sua.
        os.environ.setdefault("STORAGE_DIR", tmp.name)
        from app import db, main
        database = patch.object(db, "DATABASE_PATH", str(Path(tmp.name) / "list.sqlite3"))
        database.start()
        self.addCleanup(database.stop)
        self.main, self.connect = main, db.connect
        main.startup()

    def add(self, request_id, status, output_image=None):
        with self.connect() as db:
            db.execute(
                "INSERT INTO generations(request_id,model,mode,prompt,status,output_image) VALUES(?,?,?,?,?,?)",
                (request_id, "sd15_text_to_image", "text_to_image", "um gato", status, output_image),
            )

    def test_completed_images_keep_their_url_in_the_list(self):
        image = json.dumps({"filename": "a.png", "subfolder": "", "type": "output"})
        self.add("primeira", "completed", image)
        self.add("segunda", "completed", image)
        urls = {g["request_id"]: g.get("image_url") for g in self.main.list_generations()["generations"]}
        self.assertEqual(urls, {
            "primeira": "/api/generations/primeira/image",
            "segunda": "/api/generations/segunda/image",
        })

    def test_generation_without_image_has_no_url(self):
        self.add("pendente", "queued")
        generation = self.main.list_generations()["generations"][0]
        self.assertIn("image_url", generation)
        self.assertIsNone(generation["image_url"])


if __name__ == "__main__":
    unittest.main()
