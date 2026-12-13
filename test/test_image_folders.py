"""File dialog start folders work with new or stale Qt settings."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from PySide6.QtCore import QDir, QSettings, QStandardPaths

from vmg.image_folders import get_load_folder, get_save_folder


class TestImageFolders(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.pictures = self.make_directory("Pictures")
        self.load = self.make_directory("load")
        self.save = self.make_directory("save")
        self.settings = QSettings(
            str(self.root / "settings.ini"), QSettings.Format.IniFormat
        )
        self.addCleanup(self.settings.clear)
        self.enterContext(
            patch("vmg.image_folders.QSettings", return_value=self.settings)
        )
        self.standard = self.enterContext(
            patch("vmg.image_folders.QStandardPaths", wraps=QStandardPaths)
        )
        self.standard.standardLocations.return_value = [self.pictures]
        self.standard.writableLocation.return_value = self.pictures

    def make_directory(self, name):
        folder = self.root / name
        folder.mkdir()
        return str(folder)

    def test_fresh_settings_start_in_pictures(self):
        self.assertIsNone(self.settings.value("latest_load_folder"))
        self.assertIsNone(self.settings.value("latest_save_folder"))
        self.assertEqual(get_load_folder(), self.pictures)
        self.assertEqual(get_save_folder(), self.pictures)

    def test_missing_preferred_folder_does_not_hide_other_history(self):
        self.settings.setValue("latest_save_folder", self.save)
        self.assertEqual(get_load_folder(), self.save)
        self.settings.remove("latest_save_folder")
        self.settings.setValue("latest_load_folder", self.load)
        self.assertEqual(get_save_folder(), self.load)

    def test_dialogs_prefer_their_own_history_and_preserve_save_provenance(self):
        self.settings.setValue("latest_save_folder", self.save)
        self.settings.setValue("latest_load_folder", self.load)
        self.assertEqual(get_load_folder(), self.load)
        self.assertEqual(get_save_folder(), self.save)
        file = self.root / "original.png"
        file.touch()
        self.assertEqual(get_save_folder(str(file)), str(self.root))

    def test_invalid_history_and_unavailable_standard_folders_use_temp(self):
        file = self.root / "not-a-folder.png"
        file.touch()
        self.settings.setValue("latest_load_folder", str(file))
        self.settings.setValue("latest_save_folder", ["not", "a", "path"])
        self.standard.standardLocations.return_value = [str(self.root / "missing")]
        self.standard.writableLocation.return_value = str(self.root / "missing")
        self.assertEqual(get_load_folder(), QDir.tempPath())
        self.assertEqual(get_save_folder(), QDir.tempPath())
