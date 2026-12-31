import os
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / ".github" / "scripts" / "release.sh"
GIT = {
    "GIT_CONFIG_GLOBAL": os.devnull,
    "GIT_CONFIG_NOSYSTEM": "1",
    "GIT_AUTHOR_NAME": "test",
    "GIT_AUTHOR_EMAIL": "test@example.org",
    "GIT_COMMITTER_NAME": "test",
    "GIT_COMMITTER_EMAIL": "test@example.org",
}


class TestRelease(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(prefix="gitcon_release_")
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        inherited = {name: text for name, text in os.environ.items() if not name.startswith("GIT_")}
        self.env = {**inherited, **GIT, "GITHUB_OUTPUT": str(self.folder / "output")}
        self.git("init", "--quiet")
        self.older = self.commit()
        self.newer = self.commit()

    def git(self, *words):
        done = subprocess.run(
            ["git", *words],
            cwd=self.folder,
            env=self.env,
            check=True,
            capture_output=True,
            text=True,
        )
        return done.stdout.strip()

    def commit(self):
        self.git("commit", "--quiet", "--allow-empty", "--message", "state")
        return self.git("rev-parse", "HEAD")

    def decide(self, *words):
        output = self.folder / "output"
        output.write_text("")
        done = subprocess.run(
            ["bash", str(SCRIPT), *words], cwd=self.folder, env=self.env, capture_output=True
        )
        return done.returncode, output.read_text()

    def test_a_commit_that_is_no_release_ends_green_and_publishes_nothing(self):
        self.assertEqual(self.decide(self.newer), (0, "publish=false\n"))
        self.git("tag", "v1.2.3", self.older)
        self.git("tag", "stable", "v1.2.3")
        self.assertEqual(self.decide(self.newer), (0, "publish=false\n"))
        self.git("tag", "v1.2.4", self.newer)
        self.assertEqual(self.decide(self.newer), (0, "publish=false\n"))

    def test_a_commit_of_a_fork_that_is_not_here_ends_green_and_publishes_nothing(self):
        self.git("tag", "v1.2.3", self.newer)
        self.git("tag", "stable", "v1.2.3")
        self.assertEqual(self.decide(40 * "a"), (0, "publish=false\n"))

    def test_a_stable_commit_without_a_version_tag_ends_red(self):
        self.git("tag", "stable", self.newer)
        self.assertEqual(self.decide(self.newer), (1, ""))
        self.git("tag", "v1.2.3-rc1", self.newer)
        self.git("tag", "v1.2.3", self.older)
        self.assertEqual(self.decide(self.newer), (1, ""))

    def test_a_release_is_published_with_its_version_whatever_kind_its_tags_are(self):
        self.git("tag", "v1.2.3", self.older)
        self.git("tag", "stable", "v1.2.3")
        self.assertEqual(self.decide(self.older), (0, "publish=true\nversion=1.2.3\n"))
        self.git("tag", "--annotate", "--message", "release", "v1.2.4", self.newer)
        self.git("tag", "--force", "stable", "v1.2.4")
        self.assertEqual(self.decide(self.newer), (0, "publish=true\nversion=1.2.4\n"))

    def test_the_highest_of_several_versions_on_one_commit_is_published(self):
        for tag in ("v1.2.9", "v1.2.10", "v1.2.10-rc1", "stable"):
            self.git("tag", tag, self.newer)
        self.assertEqual(self.decide(self.newer), (0, "publish=true\nversion=1.2.10\n"))

    def test_a_question_that_cannot_be_answered_ends_red(self):
        code, output = self.decide()
        self.assertNotEqual(code, 0)
        self.assertEqual(output, "")
        self.git("tag", "stable", f"{self.newer}^{{tree}}")
        code, output = self.decide(self.newer)
        self.assertNotEqual(code, 0)
        self.assertEqual(output, "")
        (self.folder / ".git").rename(self.folder / "away")
        code, output = self.decide(self.newer)
        self.assertNotEqual(code, 0)
        self.assertEqual(output, "")


if __name__ == "__main__":
    unittest.main()
