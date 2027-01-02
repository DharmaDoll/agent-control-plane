"""Exercise the public CLI with disposable project and home directories."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1] / "scripts"

class TestSwitch(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.project = self.home / "repo"
        self.project.mkdir()
        subprocess.run(["/usr/bin/git", "init", "--template=", "-q", str(self.project)],
                       check=True, capture_output=True)
        self.file = self.project / ".claude/settings.local.json"
        self.file.parent.mkdir()

    def cli(self, *args, code=0):
        p = subprocess.run([sys.executable, "-I", ROOT/"switch.py", *args],
            cwd=self.project, env=dict(os.environ,HOME=str(self.home)),
            capture_output=True, text=True)
        self.assertNotIn("SECRET_VALUE", p.stdout+p.stderr)
        self.assertEqual(p.returncode, code, p.stderr+p.stdout)
        return p.stdout

    def apply(self, *args):
        preview = self.cli(*args)
        self.assertIn("--apply ",preview)
        self.cli(*args, "--apply",preview.strip().split()[-1])
        return json.loads(self.file.read_text())

    def test_preview_undo_reset(self):
        self.cli("status")
        self.cli("set","pypi=off")
        self.assertFalse(self.file.exists())
        initial=self.apply("set","pypi=off")
        self.assertEqual(len(initial["sandbox"]["network"]["deniedDomains"]),2)
        self.apply("set","npm=off")
        self.assertEqual(self.apply("undo"), initial)
        self.assertEqual(self.apply("reset"),{})
        self.assertEqual(self.file.stat().st_mode & 0o777,0o600)

    def test_existing(self):
        initial={"env":{"K":"SECRET_VALUE"},"sandbox":{"network":{
            "deniedDomains":["pypi.org:443"],"allowedDomains":["internal.example:443"]}}}
        self.file.write_text(json.dumps(initial))
        self.apply("set","pypi=off")
        self.assertEqual(self.apply("set","pypi=on"),initial)
        for file in (self.home/".claude-policy-advisor").glob("*"):
            self.assertNotIn("SECRET_VALUE",file.read_text())
        self.assertNotIn("--apply",self.cli("set","pypi=on"))

    def test_only(self):
        obj=self.apply("only","npm","pypi")
        hosts=obj["sandbox"]["network"]["deniedDomains"]
        self.assertIn("github.com:443",hosts)
        self.assertNotIn("registry.npmjs.org:443",hosts)
        self.assertNotIn("pypi.org:443",hosts)
        self.assertEqual(self.apply("reset"),{})

    def test_tools(self):
        self.cli("set","curl=ask",code=2)
        obj=self.apply("set","curl=ask","search=off","tests=ask","--local-rules")
        self.assertIn("WebSearch",obj["permissions"]["deny"])
        self.assertIn("Bash(curl *)",obj["permissions"]["ask"])
        self.assertEqual(self.apply("reset","--local-rules"),{})

    def test_conflicts(self):
        self.cli("set","npm=off","--apply","invalid",code=2)
        self.assertFalse(self.file.exists())
        self.apply("set","npm=off")
        self.file.write_text('{"custom":1}')
        self.cli("reset",code=2)
        self.assertEqual(self.file.read_text(),'{"custom":1}')

    def test_invalid(self):
        for bad in ['{"a":1,"a":2}', '{"a":NaN}', '["x"]','{"permissions":null}']:
            self.file.write_text(bad)
            self.cli("set","npm=off",code=2)
        self.file.unlink()
        self.file.symlink_to(self.home/"missing")
        self.cli("set","npm=off",code=2)
        self.assertFalse((self.home/"missing").exists())

    def test_session(self):
        for prompt in (False,True):
            doc=json.loads(self.cli("session","pypi",*(["--prompt-unlisted"] if prompt else [])))
            self.assertIs(doc["sandbox"]["network"]["strictAllowlist"],not prompt)
        self.cli("session","corp-npm",code=2)
        self.cli("set","unapproved=on",code=2)
        self.assertFalse(self.file.exists())

    def test_bundle(self):
        doc=json.loads(self.cli("bundle","take","npm","pypi"))
        network=doc["sandbox"]["network"]
        self.assertTrue(network["allowManagedDomainsOnly"])
        self.assertEqual(len(network["allowedDomains"]),3)
        self.assertFalse(self.file.exists())

    def test_wrong_project_root(self):
        self.project=self.project/"nested"
        self.project.mkdir()
        self.cli("set","npm=off",code=2)
        self.assertFalse((self.project/".claude").exists())
        self.assertFalse((self.home/".claude-policy-advisor").exists())

    def test_non_git_target(self):
        self.project=self.home/"plain"
        self.project.mkdir()
        self.cli("status")
        self.cli("set","npm=off",code=2)
        self.assertFalse((self.project/".claude").exists())

    def test_tracked_settings_after_preview(self):
        self.file.write_text("{}")
        token=self.cli("set","npm=off").split()[-1]
        subprocess.run(["/usr/bin/git","-C",str(self.project),"add","--",
                        ".claude/settings.local.json"],check=True,capture_output=True)
        self.cli("set","npm=off","--apply",token,code=2)
        self.cli("set","npm=off",code=2)
        self.assertEqual(self.file.read_text(),"{}")
        self.assertFalse((self.home/".claude-policy-advisor").exists())

    def test_unreadable_git_index(self):
        self.file.write_text("{}")
        (self.project/".git/index").write_bytes(b"invalid-index")
        self.cli("set","npm=off",code=2)
        self.assertEqual(self.file.read_text(),"{}")
        self.assertFalse((self.home/".claude-policy-advisor").exists())

    def test_replaced_repository_invalidates_preview(self):
        token=self.cli("set","npm=off").split()[-1]
        (self.project/".git").rename(self.project/"previous-git")
        subprocess.run(["/usr/bin/git","init","--template=","-q",str(self.project)],
                       check=True,capture_output=True)
        self.cli("set","npm=off","--apply",token,code=2)
        self.assertFalse(self.file.exists())
        self.assertFalse((self.home/".claude-policy-advisor").exists())

if __name__=="__main__":
    unittest.main()
