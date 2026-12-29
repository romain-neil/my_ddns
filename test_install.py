"""Offline installation tests: no network, DNS updates or OS package changes."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile


INSTALLER = Path(__file__).resolve().with_name("install.sh")
REPO = "https://github.com/romain-neil/my_ddns"


@unittest.skipUnless(sys.platform.startswith("linux"), "Linux installer")
class InstallerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.dest = self.root / "installed release"
        self.bin = self.root / "bin"
        self.bin.mkdir()
        self.archive = self.root / "release.zip"
        self.log = self.root / "curl.log"
        self.make_archive()
        self.env = dict(os.environ, PATH=f"{self.bin}:{os.environ['PATH']}",
                        ARCHIVE=str(self.archive), CURL_LOG=str(self.log),
                        LATEST_URL=f"{REPO}/releases/tag/2.1.0",
                        REAL_PYTHON=sys.executable, PIP_FAIL="0")
        self.write_stub("curl", '''
import os, shutil, sys
args = sys.argv[1:]
url = next(arg for arg in args if arg.startswith("https://"))
with open(os.environ["CURL_LOG"], "a") as log:
    log.write(url + "\\n")
if url.endswith("/releases/latest"):
    print(os.environ["LATEST_URL"], end="")
else:
    shutil.copyfile(os.environ["ARCHIVE"], args[args.index("-o") + 1])
''')
        self.write_stub("python3", '''
import os, pathlib, sys
if sys.argv[1:3] == ["-m", "venv"]:
    target = pathlib.Path(sys.argv[3]) / "bin" / "python"
    target.parent.mkdir(parents=True)
    target.write_text("#!/bin/sh\\nexit \\"$PIP_FAIL\\"\\n")
    target.chmod(0o755)
else:
    os.execv(os.environ["REAL_PYTHON"], [os.environ["REAL_PYTHON"], *sys.argv[1:]])
''')

    def write_stub(self, name, code):
        path = self.bin / name
        path.write_text(f"#!{sys.executable}\n{code}")
        path.chmod(0o755)

    def make_archive(self, extra=None):
        with zipfile.ZipFile(self.archive, "w") as archive:
            archive.writestr("my_ddns-2.1.0/main.py", "# test fixture\n")
            archive.writestr("my_ddns-2.1.0/requirements.txt", "")
            if extra:
                archive.writestr(extra, "unexpected")

    def install(self, *args):
        return subprocess.run(["bash", str(INSTALLER), "--dest", str(self.dest), *args],
                              text=True, capture_output=True, env=self.env)

    def test_install_uses_latest_release_and_isolated_venv(self):
        result = self.install()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((self.dest / "main.py").is_file())
        self.assertTrue((self.dest / "venv/bin/python").is_file())
        self.assertEqual(self.log.read_text().splitlines(), [
            f"{REPO}/releases/latest", f"{REPO}/archive/refs/tags/2.1.0.zip"])
        self.assertIn("Installed my_ddns 2.1.0", result.stdout)

    def test_existing_destination_is_preserved(self):
        self.dest.mkdir()
        sentinel = self.dest / "config.txt"
        sentinel.write_text("keep this")
        result = self.install()
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(sentinel.read_text(), "keep this")
        self.assertFalse(self.log.exists())

    def test_invalid_latest_redirect_does_not_download(self):
        self.env["LATEST_URL"] = "https://example.invalid/releases/tag/2.1.0"
        result = self.install()
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(self.dest.exists())
        self.assertEqual(len(self.log.read_text().splitlines()), 1)

    def test_unsafe_zip_is_rejected(self):
        self.make_archive("my_ddns-2.1.0/../../escaped")
        result = self.install()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Unsafe release archive path", result.stderr)
        self.assertFalse(self.dest.exists())

    def test_failed_pip_does_not_leave_partial_installation(self):
        self.env["PIP_FAIL"] = "1"
        result = self.install()
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(self.dest.exists())


if __name__ == "__main__":
    unittest.main()
