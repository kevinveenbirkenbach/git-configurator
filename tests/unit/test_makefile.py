import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RECORDER = Path(__file__).with_name("recorder.sh")
DISCOVER = ["discover", "-s", "tests", "-p", "test_*.py"]
VERBOSE = ["discover", "-v", "-s", "tests", "-p", "test_*.py"]
CHECK = ["check", "src", "tests"]


class TestMakefile(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(prefix="gitcon_make_")
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.venv = self.folder / "venv"
        self.program("venv/bin/python")

    def program(self, name):
        path = self.folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(RECORDER, path)
        path.chmod(0o755)
        return path

    def make(self, target, **given):
        inherited = {name: text for name, text in os.environ.items() if not name.startswith("M")}
        words = [f"{name}={text}" for name, text in {"VENV": self.venv, **given}.items()]
        done = subprocess.run(
            ["make", "-C", str(ROOT), target, *words],
            env=inherited,
            capture_output=True,
            text=True,
        )
        self.assertEqual(done.returncode, 0, done.stderr)

    def words(self, program):
        return Path(f"{program}.words").read_text().splitlines()

    def test_the_default_runs_the_module_with_its_arguments(self):
        python = self.venv / "bin" / "python"
        self.make("test")
        self.assertEqual(self.words(python), ["-m", "unittest", *DISCOVER])
        self.make("test-verbose")
        self.assertEqual(self.words(python)[7:], ["-m", "unittest", *VERBOSE])

    def test_a_program_given_with_a_blank_in_its_path_is_run(self):
        program = self.program("my tools/unittest")
        self.make("test", UNITTEST=program)
        self.make("test-verbose", UNITTEST=program)
        self.assertEqual(self.words(program), DISCOVER + VERBOSE)

    def test_a_program_given_with_arguments_is_run_with_them(self):
        program = self.program("tools/python")
        self.make("test", UNITTEST=f"{program} -m other")
        self.assertEqual(self.words(program), ["-m", "other", *DISCOVER])

    def test_lint_runs_the_default_and_given_programs_with_a_blank(self):
        self.make("lint")
        install = ["-m", "pip", "install", "-U", "ruff"]
        self.assertEqual(
            self.words(self.venv / "bin" / "python"), [*install, "-m", "ruff", *CHECK]
        )
        pip, ruff = self.program("my tools/pip"), self.program("my tools/ruff")
        self.make("lint", PIP=pip, RUFF=ruff)
        self.assertEqual(self.words(pip), install[2:])
        self.assertEqual(self.words(ruff), CHECK)

    def test_a_virtualenv_and_a_python_with_a_blank_in_their_path_are_used(self):
        python = self.program("my venv/bin/python")
        for given in ({"VENV": self.folder / "my venv"}, {"PYTHON": python}):
            with self.subTest(given=given):
                self.make("test", **given)
                self.assertEqual(self.words(python), ["-m", "unittest", *DISCOVER])
                Path(f"{python}.words").unlink()

    def test_a_path_whose_first_word_is_a_program_of_its_own_is_taken_as_a_whole(self):
        python = self.program("my venv/bin/python")
        other = self.program("my")
        self.make("test", VENV=self.folder / "my venv")
        self.assertEqual(self.words(python), ["-m", "unittest", *DISCOVER])
        self.assertFalse(Path(f"{other}.words").exists())

    def test_a_quote_in_the_path_of_a_program_is_part_of_it(self):
        program = self.program("the owner's tools/unittest")
        self.make("test", UNITTEST=program)
        self.assertEqual(self.words(program), DISCOVER)


if __name__ == "__main__":
    unittest.main()
