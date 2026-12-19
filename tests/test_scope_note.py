"""Run name and note from the viewer: stored beside the run, never touching the board."""
import argparse
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from tests.test_scope_frames import ScopeBoardCase, options
from tools import prism_scope as scope


def post(url, body, *, origin=None, host=None, kind="application/json"):
    data = body if isinstance(body, bytes) else json.dumps(body).encode()
    request = Request(url, data=data, method="POST", headers={"Content-Type": kind})
    base = url.split("/", 3)
    request.add_header("Origin", origin or base[0] + "//" + base[2])
    if host:
        request.add_header("Host", host)
    try:
        with urlopen(request, timeout=3) as response:
            return response.status, json.load(response)
    except HTTPError as exc:
        exc.close()
        return exc.code, None


class ViewerNoteTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)

    def test_a_note_is_written_beside_the_run(self):
        data = dict(scope.document(), status="Receiving")
        saved = []
        with mock.patch("webbrowser.open"), scope.viewer(data, True, saved.append) as url:
            code, reply = post(url + "note", {"name": "มือ 1 cm", "note": "โฟมวางตลอด"})
        self.assertEqual(code, 200)
        assert reply is not None
        self.assertEqual((reply["name"], reply["note"]), ("มือ 1 cm", "โฟมวางตลอด"))
        self.assertRegex(reply["saved_utc"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")
        self.assertEqual(saved, [reply])
        self.assertEqual(data["note"], reply)

    def test_bad_note_requests_are_refused(self):
        data = dict(scope.document(), status="Receiving")
        saved = []
        with mock.patch("webbrowser.open"), scope.viewer(data, True, saved.append) as url:
            cases = [
                post(url + "note", {"name": "x", "note": "y"}, origin="http://evil.example"),
                post(url + "note", {"name": "x", "note": "y"}, host="localhost:1"),
                post(url + "note", b"name=x", kind="application/x-www-form-urlencoded"),
                post(url + "note", {"name": "x" * 121, "note": ""}),
                post(url + "note", {"name": "x", "note": "y" * 2001}),
                post(url + "note", {"name": 3, "note": ""}),
                post(url + "note", {"name": "x", "note": "", "extra": 1}),
                post(url.rsplit("/", 2)[0] + "/wrongtoken/note", {"name": "x", "note": ""}),
                post(url + "frames/0", {"name": "x", "note": ""}),
            ]
        self.assertEqual([c for c, _ in cases], [403, 403, 400, 400, 400, 400, 400, 404, 404])
        self.assertEqual(saved, [])
        self.assertNotIn("note", data)

    def test_without_a_note_handler_the_viewer_stays_read_only(self):
        data = dict(scope.document(), status="Receiving")
        with mock.patch("webbrowser.open"), scope.viewer(data, True) as url:
            code, _ = post(url + "note", {"name": "x", "note": ""})
        self.assertEqual(code, 404)


class BoardFramesNoteTests(ScopeBoardCase):
    def test_note_from_the_command_line_and_the_viewer_is_kept_with_the_run(self):
        fake = self.fake()
        replies = {}

        def edit_then_close(prompt):
            replies["post"] = post(self.urls[-1] + "note", {"name": "มือ 1 cm ซ้ำ", "note": "หลังจบรอบ"})
            return ""

        self.run_scope(options(name="มือ 1 cm", note="เริ่มจากคำสั่ง"), ["START", edit_then_close],
                       self.fake_board(fake))
        self.assertEqual(replies["post"][0], 200)
        note = json.loads((self.folder / "note.json").read_text(encoding="utf-8"))
        self.assertEqual((note["name"], note["note"]), ("มือ 1 cm ซ้ำ", "หลังจบรอบ"))
        page = (self.folder / "scope.html").read_text(encoding="utf-8")
        self.assertIn(json.dumps("มือ 1 cm ซ้ำ")[1:-1], page)  # the saved snapshot follows the latest note
        model = scope.frames_offline([self.folder], air_frames=3)
        self.assertEqual(model["note"]["name"], "มือ 1 cm ซ้ำ")
        self.assertFalse(model.get("note_writable"))

    def test_command_line_note_is_written_only_once_the_run_starts(self):
        fake = self.fake()
        self.run_scope(options(name="ยกเลิก", note=""), ["cancel"], self.fake_board(fake))
        self.assertFalse((self.folder / "note.json").exists())
        self.run_scope(options(name="รอบจริง", note=""), ["START", ""], self.fake_board(fake))
        note = json.loads((self.folder / "note.json").read_text(encoding="utf-8"))
        self.assertEqual(note["name"], "รอบจริง")


class StreamNoteTests(unittest.TestCase):
    def test_the_simulated_stream_accepts_a_note(self):
        args = argparse.Namespace(stream_demo=True, live=False, frames=100, lang="th", no_open=False,
                                  name=None, note=None)
        urls, replies = [], {}

        def answer(prompt=""):
            if "Enter" in prompt and urls and "post" not in replies and "ปิด" in prompt:
                replies["post"] = post(urls[-1] + "note", {"name": "เดโม", "note": "ทดสอบ"})
            return ""

        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(scope.dma, "live") as board, \
                mock.patch("builtins.input", side_effect=answer), \
                mock.patch.object(scope.time, "sleep"), mock.patch("webbrowser.open", side_effect=urls.append):
            folder = Path(tmp)
            scope.stream(args, folder)
            board.assert_not_called()
            self.assertEqual(replies["post"][0], 200)
            self.assertEqual(json.loads((folder / "note.json").read_text(encoding="utf-8"))["name"], "เดโม")
            self.assertEqual(scope.offline(folder / "stream.npz")["note"]["name"], "เดโม")


if __name__ == "__main__":
    unittest.main()
