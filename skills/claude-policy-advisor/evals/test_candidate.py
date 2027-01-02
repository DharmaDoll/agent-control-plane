"""Offline candidate lifecycle tests; all inputs and outputs are disposable."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/candidate.py"


class CandidateTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.workspace = self.root / "project"
        self.workspace.mkdir()
        self.source = self.root / "proposal.json"
        self.source.write_text('{"permissions":{"deny":["mcp__fixture__write"]}}')
        self.output = self.root / "candidate.json"

    def call(self, action, token=None, code=0, **overrides):
        options = dict(source=self.source, output=self.output, workspace=self.workspace,
                       purpose="mcp-policy")
        options.update(overrides)
        cmd = [sys.executable, "-I", "-B", str(SCRIPT), action]
        for key, value in options.items():
            cmd.extend(["--" + key.replace("_", "-"), str(value)])
        if token:
            cmd.extend(["--plan-id", token])
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, code, result.stdout + result.stderr)
        self.assertNotIn("SECRET_VALUE", result.stdout + result.stderr)
        return json.loads(result.stdout)

    def test_lifecycle_and_no_activation(self):
        first = self.call("plan")
        self.assertEqual(first, self.call("plan"))
        self.assertFalse(self.output.exists())
        token = first["plan_id"]
        self.assertEqual(self.call("export", token)["status"], "EXPORTED")
        self.assertEqual(self.output.stat().st_mode & 0o777, 0o600)
        self.assertEqual(json.loads(self.output.read_bytes()), json.loads(self.source.read_bytes()))
        result = self.call("verify", token)
        self.assertEqual(result["status"], "ARTIFACT_MATCH")
        self.assertEqual(result["runtime"], "NOT_VERIFIED")
        self.assertEqual(result["policy"], "REVIEW_REQUIRED")
        self.assertEqual(list(self.workspace.iterdir()), [])

    def test_no_overwrite(self):
        token = self.call("plan")["plan_id"]
        self.output.write_text("unrelated")
        self.call("export", token, code=2)
        self.assertEqual(self.output.read_text(), "unrelated")

    def test_stale_plan(self):
        token = self.call("plan")["plan_id"]
        self.source.write_text('{"permissions":{"deny":["other"]}}')
        self.call("export", token, code=2)
        self.assertFalse(self.output.exists())

    def test_modified_candidate(self):
        token = self.call("plan")["plan_id"]
        self.call("export", token)
        self.output.write_text('{"permissions":{"allow":["*"]}}')
        self.call("verify", token, code=2)

    def test_workspace_and_active_config_rejected(self):
        for output in (self.workspace / "out.json", self.root / "settings.json"):
            self.call("plan", output=output, code=2)
            self.assertFalse(output.exists())

    def test_links_and_public_parent(self):
        alias = self.root / "alias"
        alias.symlink_to(self.root, target_is_directory=True)
        self.call("plan", output=alias / "out.json", code=2)
        self.output.symlink_to(self.root / "missing")
        self.call("plan", code=2)
        self.output.unlink()
        self.root.chmod(0o755)
        self.call("plan", code=2)
        self.root.chmod(0o700)

    def test_invalid_json_and_purpose(self):
        for text in ('{"permissions":{},"permissions":{}}', '{"x":NaN}',
                     '{"hooks":{"SECRET_VALUE":[]}}', '[]'):
            self.source.write_text(text)
            self.call("plan", code=2)
        self.assertFalse(self.output.exists())

    def test_version_and_destination_bound_to_plan(self):
        token = self.call("plan")["plan_id"]
        self.call("export", token, claude_version="fixture-v2", code=2)
        self.call("export", token, output=self.root / "other.json", code=2)
        self.assertFalse(self.output.exists())

    def test_source_symlink_hardlink_and_size_limit(self):
        real = self.root / "real.json"
        self.source.rename(real)
        self.source.symlink_to(real)
        self.call("plan", code=2)
        self.source.unlink()
        os.link(real, self.source)
        self.call("plan", code=2)
        self.source.unlink()
        self.source.write_bytes(b" " * (1024 * 1024 + 1))
        self.call("plan", code=2)
        self.assertFalse(self.output.exists())

    def test_other_metadata_and_private_mode(self):
        for name in (".git", ".CLAUDE", ".claude-policy-advisor-trust"):
            folder = self.root / name
            folder.mkdir(mode=0o700)
            self.call("plan", output=folder / "out.json", code=2)
            self.assertEqual(list(folder.iterdir()), [])
        token = self.call("plan")["plan_id"]
        self.call("export", token)
        self.output.chmod(0o644)
        self.call("verify", token, code=2)


if __name__ == "__main__":
    unittest.main()
