"""The site's pages, opened in Chrome from a made-up site. No network."""

import functools
import http.server
import json
import shutil
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
CHROMES = [
    shutil.which("google-chrome"),
    shutil.which("chromium"),
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
]
CHROME = next((path for path in CHROMES if path and Path(path).exists()), None)

ODD = 'Odd <img src=x onerror="document.title=1"> & co'
GAME = {
    "name": "Marbles",
    "line": "Roll them.",
    "version": "1.2.0",
    "code": 10200,
    "date": "2027-01-02",
    "picture": "picture.png",
    "play": "play/",
    "app": "app/marbles.apk",
    "changelog": "changelog.json",
}
CHANGES = {
    "versions": [
        {"version": "1.2.0", "date": "2027-01-02", "title": "Newest", "changes": [ODD]},
        {"version": "1.1.0", "date": "2027-01-01", "title": "Oldest", "changes": ["First"]},
    ]
}


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


class PagesTest(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(CHROME, "Chrome is needed for these tests")
        self.temp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.temp, ignore_errors=True)
        self.site = self.temp / "www" / "games"
        shutil.copytree(REPO / "site", self.site)
        handler = functools.partial(Quiet, directory=str(self.temp / "www"))
        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def add_game(self, place, **changed):
        folder = self.site / place
        (folder / "app").mkdir(parents=True)
        (folder / "app" / "marbles.apk").write_bytes(b"x" * 2_400_000)
        (folder / "game.json").write_text(json.dumps({**GAME, **changed}), encoding="utf-8")
        (folder / "changelog.json").write_text(json.dumps(CHANGES), encoding="utf-8")
        shutil.copy(self.site / "game.html", folder / "index.html")

    def list_games(self, *names):
        (self.site / "games.json").write_text(json.dumps(names))

    def open(self, path):
        """What's on the page once its script has run."""
        arguments = [
            CHROME,
            "--headless=new",
            "--disable-gpu",
            "--no-sandbox",
            "--no-first-run",
            f"--user-data-dir={self.temp / 'chrome'}",
            "--virtual-time-budget=5000",
            "--dump-dom",
            f"http://127.0.0.1:{self.server.server_port}/games/{path}",
        ]
        # Not a pipe: Chrome's helpers hold one open for seconds after the page is done.
        out = self.temp / "page.html"
        with out.open("wb") as file:
            subprocess.run(arguments, stdout=file, stderr=subprocess.DEVNULL, timeout=60)
        page = out.read_text("utf-8", "replace")
        self.assertIn("data-ready", page)
        return page

    def test_sit_1_each_game_has_a_card(self):
        self.add_game("marbles")
        self.list_games("marbles", "edgemere")
        page = self.open("")
        self.assertEqual(page.count('class="card"'), 2)
        for part in ["Marbles", "Roll them.", "Version 1.2.0", "January 2, 2027"]:
            self.assertIn(part, page)
        self.assertIn('/games/marbles/play/"', page)
        self.assertIn('/games/marbles/#android"', page)
        self.assertIn("edgemere-playtest", page)
        self.assertEqual(page.count(">Get the Android app<"), 1, "Edgemere has no app")

    def test_sit_4_a_game_that_cant_be_read_is_left_out(self):
        self.add_game("marbles")
        self.add_game("broken")
        (self.site / "broken" / "game.json").write_text("{nope")
        self.list_games("missing", "broken", "../marbles", "marbles")
        page = self.open("")
        self.assertEqual(page.count('class="card"'), 1)
        self.assertRegex(page, r'id="trouble" hidden')

    def test_sit_4_odd_text_stays_text_and_a_bad_link_is_refused(self):
        self.add_game("odd", name=ODD)
        self.add_game("bad", name="Sneaky", play="javascript:alert(1)")
        self.list_games("odd", "bad")
        page = self.open("")
        self.assertIn("Odd &lt;img src=x", page)
        self.assertNotIn("<img src=x", page)
        self.assertNotIn("Sneaky", page)

    def test_sit_5_and_6_the_games_page_has_the_app_and_the_changes(self):
        self.add_game("marbles")
        page = self.open("marbles/")
        self.assertIn("<title>Marbles</title>", page)
        self.assertIn('/games/marbles/app/marbles.apk"', page)
        self.assertIn("2 MB", page)
        self.assertIn('adb install <span id="file">marbles.apk</span>', page)
        self.assertLess(page.index("Newest"), page.index("Oldest"))
        self.assertNotIn("<img src=x", page)
        self.assertRegex(page, r'<section id="android">')

    def test_sit_2_a_game_with_no_app_shows_nothing_about_one(self):
        self.add_game("marbles", app=None)
        self.list_games("marbles")
        self.assertNotIn("Android app<", self.open(""))
        self.assertRegex(self.open("marbles/"), r'<section id="android" hidden')

    def test_sit_8_every_page_asks_not_to_be_listed(self):
        for page in (REPO / "site").rglob("*.html"):
            self.assertIn('<meta name="robots" content="noindex">', page.read_text("utf-8"))

    def test_sit_9_nothing_shows_an_email_address(self):
        for file in (REPO / "site").rglob("*"):
            if file.suffix in {".html", ".js", ".json", ".css"}:
                self.assertNotRegex(file.read_text("utf-8"), r"[\w.+-]+@[\w-]+\.\w+", file.name)


if __name__ == "__main__":
    unittest.main()
