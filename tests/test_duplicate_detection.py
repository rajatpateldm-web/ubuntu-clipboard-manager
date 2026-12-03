"""
tests/test_duplicate_detection.py
--------------------------------
Tests for end-to-end duplicate detection in ClipboardService.
"""

import os
import sqlite3
import time
import unittest
from unittest.mock import MagicMock, patch

from PyQt6.QtCore import QMimeData
from PyQt6.QtWidgets import QApplication

from services.clipboard_service import ClipboardService, MAX_HISTORY
from services.database_service import DatabaseService
from ui.clipboard_model import ItemIdRole, PinnedRole, TimestampRole
from ui.main_window import MainWindow


class TestClipboardServiceDuplicateDetection(unittest.TestCase):
    """Test duplicate detection, promotion, and failure safety in ClipboardService."""

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(["-platform", "offscreen"])

    def setUp(self):
        self.test_db = "test_duplicate_detection.db"
        project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.test_db_path = os.path.join(project_root, self.test_db)
        self._cleanup_files()

        self.db = DatabaseService(db_filename=self.test_db)
        with patch("services.clipboard_service.DatabaseService", return_value=self.db):
            self.service = ClipboardService(parent=None)

    def tearDown(self):
        self.service.stop()
        self._cleanup_files()

    def _cleanup_files(self):
        for ext in ("", "-wal", "-shm"):
            path = getattr(self, "test_db_path", "") + ext
            if path and os.path.exists(path):
                try:
                    os.remove(path)
                except OSError:
                    pass

    def _count_rows_for_text(self, text: str) -> int:
        with sqlite3.connect(self.db.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM clipboard_history WHERE text = ?", (text,))
            return int(cursor.fetchone()[0])

    def test_a_b_a_updates_existing_item_without_creating_duplicate(self):
        """Copying A -> B -> A retains A's ID, updates timestamp, and re-sorts A to top."""
        new_events = []
        updated_events = []
        self.service.new_item.connect(lambda *args: new_events.append(args))
        self.service.item_updated.connect(lambda *args: updated_events.append(args))

        self.service._process_text("Alpha")
        time.sleep(0.01)
        self.service._process_text("Beta")
        time.sleep(0.01)

        original_alpha = next(item for item in self.service.history if item["text"] == "Alpha")
        original_id = original_alpha["id"]
        original_ts = original_alpha["timestamp"]

        self.service._process_text("Alpha")

        self.assertEqual(len(new_events), 2)
        self.assertEqual(len(updated_events), 1)
        upd_id, upd_text, upd_ts, upd_pinned = updated_events[0]
        self.assertEqual(upd_id, original_id)
        self.assertEqual(upd_text, "Alpha")
        self.assertGreater(upd_ts, original_ts)
        self.assertFalse(upd_pinned)

        self.assertEqual(len(self.service.history), 2)
        self.assertEqual(self.service.history[0]["id"], original_id)
        self.assertEqual(self.service.history[1]["text"], "Beta")
        self.assertEqual(self._count_rows_for_text("Alpha"), 1)

    def test_pinned_duplicate_preserves_pinned_status_and_id(self):
        """Copying an already pinned item updates its timestamp and keeps pinned=True."""
        self.service._process_text("PinnedSecretNote")
        pinned_id = self.service.history[0]["id"]
        self.service.set_item_pinned(pinned_id, True)
        old_ts = self.service.history[0]["timestamp"]

        time.sleep(0.01)
        self.service._process_text("OtherNote")
        time.sleep(0.01)
        self.service._process_text("PinnedSecretNote")

        item = next(i for i in self.service.history if i["id"] == pinned_id)
        self.assertTrue(item["pinned"])
        self.assertGreater(item["timestamp"], old_ts)
        self.assertEqual(self.service.history[0]["id"], pinned_id)
        self.assertEqual(self._count_rows_for_text("PinnedSecretNote"), 1)

    def test_normalization_equivalence_detects_duplicate(self):
        """Whitespace and CRLF variants normalize to the same duplicate record."""
        self.service._process_text("  Hello\r\nWorld  ")
        first_id = self.service.history[0]["id"]
        self.service._process_text("Different")
        self.service._process_text("Hello\nWorld\n")

        self.assertEqual(len(self.service.history), 2)
        self.assertEqual(self.service.history[0]["id"], first_id)
        self.assertEqual(self._count_rows_for_text("Hello\nWorld"), 1)

    def test_consecutive_copy_suppression_still_applies(self):
        """Immediate repeat copy is suppressed by _last_text without DB update or signal."""
        updated_events = []
        self.service.item_updated.connect(lambda *args: updated_events.append(args))

        self.service._process_text("RepeatMe")
        ts_before = self.service.history[0]["timestamp"]

        with patch.object(self.db, "update_item_timestamp", wraps=self.db.update_item_timestamp) as spy_upd:
            self.service._process_text("RepeatMe")
            spy_upd.assert_not_called()

        self.assertEqual(len(updated_events), 0)
        self.assertEqual(self.service.history[0]["timestamp"], ts_before)

    def test_empty_and_sensitive_content_still_ignored(self):
        """Whitespace-only and sensitive MIME payloads are ignored."""
        self.service._process_text("   \n\t  ")
        self.assertEqual(len(self.service.history), 0)

        sensitive_mime = QMimeData()
        sensitive_mime.setText("super-secret")
        sensitive_mime.setData("x-kde-passwordManagerHint", b"secret")

        mock_clipboard = MagicMock()
        mock_clipboard.mimeData.return_value = sensitive_mime
        self.service._clipboard = mock_clipboard

        with patch("services.clipboard_service.QApplication.activeWindow", return_value=object()):
            self.service._process_text("super-secret")

        self.assertEqual(len(self.service.history), 0)

    def test_database_errors_do_not_mutate_memory_or_emit_signals(self):
        """Lookup or update DB errors must not mutate history, emit signals, or insert duplicates."""
        self.service._process_text("Alpha")
        self.service._process_text("Beta")
        snapshot = [dict(item) for item in self.service.history]

        new_events = []
        updated_events = []
        self.service.new_item.connect(lambda *args: new_events.append(args))
        self.service.item_updated.connect(lambda *args: updated_events.append(args))

        # Lookup error
        with patch.object(self.db, "find_duplicate_by_text", return_value=("error", None)):
            self.service._process_text("Alpha")

        self.assertEqual(self.service.history, snapshot)
        self.assertEqual(len(new_events), 0)
        self.assertEqual(len(updated_events), 0)

        # Timestamp update error
        with patch.object(self.db, "update_item_timestamp", return_value="error"):
            self.service._process_text("Alpha")

        self.assertEqual(self.service.history, snapshot)
        self.assertEqual(len(new_events), 0)
        self.assertEqual(len(updated_events), 0)

    def test_concurrent_deletion_not_found_falls_through_to_save_item(self):
        """If update_item_timestamp returns 'not_found', _process_text saves a new item."""
        self.service._process_text("Alpha")
        self.service._process_text("Beta")

        new_events = []
        updated_events = []
        self.service.new_item.connect(lambda *args: new_events.append(args))
        self.service.item_updated.connect(lambda *args: updated_events.append(args))

        with (
            patch.object(
                self.db,
                "find_duplicate_by_text",
                return_value=("found", {"id": "deleted_id", "text": "Alpha", "timestamp": 1.0, "pinned": False}),
            ),
            patch.object(self.db, "update_item_timestamp", return_value="not_found"),
        ):
            self.service._process_text("Alpha")

        self.assertEqual(len(updated_events), 0)
        self.assertEqual(len(new_events), 1)
        self.assertNotEqual(new_events[0][0], "deleted_id")

    def test_promote_old_unpinned_record_outside_loaded_window_enforces_cap(self):
        """Promoting an unpinned DB row outside the 100-item window keeps it and trims oldest."""
        # Populate 105 unpinned rows directly in DB, then reload service with MAX_HISTORY=100
        self.db.save_item("ancient_id", "Ancient Clip", 10.0, pinned=False)
        for i in range(MAX_HISTORY):
            self.db.save_item(f"recent_{i}", f"Recent {i}", 100.0 + i, pinned=False)

        with patch("services.clipboard_service.DatabaseService", return_value=self.db):
            svc = ClipboardService(parent=None)
        try:
            self.assertEqual(len(svc.history), MAX_HISTORY)
            self.assertIsNone(next((i for i in svc.history if i["id"] == "ancient_id"), None))

            trimmed_ids = []
            updated_events = []
            svc.item_trimmed.connect(lambda item_id: trimmed_ids.append(item_id))
            svc.item_updated.connect(lambda *args: updated_events.append(args))

            svc._process_text("Ancient Clip")

            self.assertEqual(len(updated_events), 1)
            self.assertEqual(updated_events[0][0], "ancient_id")
            self.assertEqual(len(svc.history), MAX_HISTORY)
            self.assertEqual(svc.history[0]["id"], "ancient_id")
            self.assertEqual(trimmed_ids, ["recent_0"])
            self.assertEqual(self._count_rows_for_text("Ancient Clip"), 1)
        finally:
            svc.stop()


class TestMainWindowDuplicateDetection(unittest.TestCase):
    """Integration tests synchronizing SQLite, ClipboardService, ClipboardModel, and MainWindow."""

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(["-platform", "offscreen"])

    def setUp(self):
        self.test_db = "test_mw_duplicate_detection.db"
        project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.test_db_path = os.path.join(project_root, self.test_db)
        self._cleanup_files()
        self.db = DatabaseService(db_filename=self.test_db)
        with patch("services.clipboard_service.DatabaseService", return_value=self.db):
            self.window = MainWindow()

    def tearDown(self):
        self.window.close()
        self.window._service.stop()
        self._cleanup_files()

    def _cleanup_files(self):
        for ext in ("", "-wal", "-shm"):
            path = getattr(self, "test_db_path", "") + ext
            if path and os.path.exists(path):
                try:
                    os.remove(path)
                except OSError:
                    pass

    def test_mainwindow_a_b_a_and_pinned_sync_with_search_filter(self):
        """MainWindow updates model in-place on A -> B -> A and preserves pinned state."""
        svc = self.window._service
        model = self.window._model
        proxy = self.window._proxy_model

        svc._process_text("Alpha Clip")
        time.sleep(0.01)
        svc._process_text("Beta Clip")
        self.assertEqual(model.rowCount(), 2)

        alpha_id = model.data(model.index(1, 0), ItemIdRole)
        alpha_ts_before = model.data(model.index(1, 0), TimestampRole)

        # Pin Alpha Clip, then copy Beta/Gamma, then copy Alpha Clip again
        self.window._on_pin_toggled(alpha_id, True)
        svc._process_text("Gamma Clip")
        time.sleep(0.01)
        svc._process_text("Alpha Clip")

        self.assertEqual(model.rowCount(), 3)
        self.assertEqual(model.data(model.index(0, 0), ItemIdRole), alpha_id)
        self.assertTrue(model.data(model.index(0, 0), PinnedRole))
        self.assertGreater(model.data(model.index(0, 0), TimestampRole), alpha_ts_before)

        # Active search filter still reflects the updated single row
        self.window._search_bar.setText("Alpha")
        self.assertEqual(proxy.rowCount(), 1)
        self.assertEqual(proxy.data(proxy.index(0, 0), ItemIdRole), alpha_id)


if __name__ == "__main__":
    unittest.main()
