"""The publish script, on a made-up site in a temporary folder. No network."""

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
# On Windows, plain "bash" is the one inside Linux, which may not be there.
BASH = next((p for p in [r"C:\Program Files\Git\bin\bash.exe"] if os.path.exists(p)), "bash")


class PublishTest(unittest.TestCase):
    def setUp(self):
        self.temp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.temp, ignore_errors=True)
        self.remote = self.temp / "remote.git"
        self.git("init", "-q", "--bare", str(self.remote))

    def git(self, *arguments):
        done = subprocess.run(["git", *arguments], capture_output=True, text=True, check=True)
        return done.stdout.strip()

    def start(self, *arguments, tries="5"):
        environment = {**os.environ, "REMOTE": self.remote.as_posix(), "TRIES": tries}
        script = (REPO / "publish" / "publish.sh").as_posix()
        return subprocess.Popen(
            [BASH, script, *map(str, arguments)],
            env=environment,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )

    def publish(self, *arguments):
        process = self.start(*arguments)
        said, _ = process.communicate(timeout=60)
        return process.returncode, said

    def must_publish(self, *arguments):
        code, said = self.publish(*arguments)
        self.assertEqual(code, 0, said)

    def publish_site(self):
        self.must_publish("site", (REPO / "site").as_posix())

    def build(self, name, build, extra=()):
        """A game's folder, whose web version only says which build it is."""
        folder = self.temp / f"{name}-{build}"
        (folder / "play").mkdir(parents=True)
        (folder / "game.json").write_text("{}")
        (folder / "play" / "index.html").write_text(f"{name} {build}")
        for file in extra:
            (folder / file).write_text("extra")
        return folder.as_posix()

    def served(self, path):
        return self.git("-C", str(self.remote), "show", f"gh-pages:{path}")

    def files(self):
        listed = self.git("-C", str(self.remote), "ls-tree", "-r", "--name-only", "gh-pages")
        return listed.splitlines()

    def test_pub_5_a_game_replaces_only_its_own_folder(self):
        self.publish_site()
        self.must_publish("game", "marbles", self.build("marbles", 1, ["old.txt"]))
        self.must_publish("game", "chess", self.build("chess", 1))
        self.must_publish("game", "marbles", self.build("marbles", 2))
        self.assertEqual(self.served("marbles/play/index.html"), "marbles 2")
        self.assertEqual(self.served("chess/play/index.html"), "chess 1")
        self.assertNotIn("marbles/old.txt", self.files(), "the last build's files are gone")
        self.assertIn("index.html", self.files())
        self.assertIn(".nojekyll", self.files())

    def test_pub_5_games_published_at_the_same_moment_all_get_there(self):
        self.publish_site()
        names = ["one", "two", "three"]
        running = [self.start("game", name, self.build(name, 1), tries="9") for name in names]
        said = [process.communicate(timeout=120)[0] for process in running]
        self.assertEqual([process.returncode for process in running], [0, 0, 0], said)
        for name in names:
            self.assertEqual(self.served(f"{name}/play/index.html"), f"{name} 1")

    def test_pub_5_a_push_that_loses_the_race_starts_again(self):
        """Another game's push lands after ours has started, which the remote's hook fakes."""
        self.publish_site()
        self.must_publish("game", "chess", self.build("chess", 1))
        other = self.git("-C", str(self.remote), "rev-parse", "gh-pages")
        self.must_publish("game", "marbles", self.build("marbles", 1))
        hook = self.remote / "hooks" / "pre-receive"
        hook.write_text(
            "#!/bin/sh\nunset GIT_QUARANTINE_PATH\n"
            f"[ -f raced ] || {{ touch raced; git update-ref refs/heads/gh-pages {other}; }}\n",
            newline="\n",
        )
        hook.chmod(0o755)
        code, said = self.publish("game", "marbles", self.build("marbles", 2))
        self.assertEqual(code, 0, said)
        self.assertIn("on try 2", said)
        self.assertEqual(self.served("marbles/play/index.html"), "marbles 2")
        self.assertEqual(self.served("chess/play/index.html"), "chess 1")

    def test_pub_6_the_served_branch_is_always_one_commit(self):
        self.publish_site()
        for build in range(3):
            self.must_publish("game", "marbles", self.build("marbles", build))
        count = self.git("-C", str(self.remote), "rev-list", "--count", "gh-pages")
        self.assertEqual(count, "1")

    def test_pub_3_a_build_with_nothing_to_play_leaves_the_site_alone(self):
        self.publish_site()
        self.must_publish("game", "marbles", self.build("marbles", 1))
        before = self.git("-C", str(self.remote), "rev-parse", "gh-pages")
        broken = self.temp / "broken"
        broken.mkdir()
        (broken / "game.json").write_text("{}")
        for arguments in [
            ("game", "marbles", broken.as_posix()),
            ("game", "marbles", (self.temp / "nowhere").as_posix()),
            ("game", "../marbles", self.build("marbles", 2)),
            ("game", "preview", self.build("marbles", 3)),
            ("site", broken.as_posix()),
        ]:
            code, said = self.publish(*arguments)
            self.assertNotEqual(code, 0, said)
        self.assertEqual(self.git("-C", str(self.remote), "rev-parse", "gh-pages"), before)

    def test_pub_9_a_preview_changes_nothing_players_get(self):
        self.publish_site()
        self.must_publish("game", "marbles", self.build("marbles", 1))
        self.must_publish("game", "marbles", self.build("marbles", 2), "--preview")
        self.assertEqual(self.served("marbles/play/index.html"), "marbles 1")
        self.assertEqual(self.served("preview/marbles/play/index.html"), "marbles 2")
        self.must_publish("game", "marbles", self.build("marbles", 3))
        self.assertEqual(self.served("marbles/play/index.html"), "marbles 3")
        self.assertFalse([f for f in self.files() if f.startswith("preview/marbles")])

    def test_sit_4_the_sites_pages_go_out_without_touching_a_game(self):
        self.publish_site()
        self.must_publish("game", "marbles", self.build("marbles", 1))
        pages = self.temp / "pages"
        shutil.copytree(REPO / "site", pages)
        (pages / "game.html").write_text("a new game page")
        (pages / "site.css").unlink()
        self.must_publish("site", pages.as_posix())
        self.assertEqual(self.served("marbles/play/index.html"), "marbles 1")
        self.assertEqual(self.served("marbles/index.html"), "a new game page")
        self.assertNotIn("site.css", self.files())

    def test_sit_9_no_commit_shows_a_private_address(self):
        self.publish_site()
        self.must_publish("game", "marbles", self.build("marbles", 1))
        addresses = self.git("-C", str(self.remote), "log", "--format=%ae %ce", "gh-pages")
        for address in addresses.split():
            self.assertTrue(address.endswith("@users.noreply.github.com"), "a public address")


if __name__ == "__main__":
    unittest.main()
