"""No network access or real tool calls. Run with python3 -I test_mcp.py."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1] / "scripts"
PREFIX="mcp__claude_ai_Slack__"

class TestMcp(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home=Path(tmp.name)
        self.project=self.home/"repo"
        self.local=self.project/".claude/settings.local.json"
        self.local.parent.mkdir(parents=True)
        subprocess.run(["/usr/bin/git", "init", "--template=", "-q", str(self.project)],
                       check=True, capture_output=True)
        self.inv=self.home/"tools.json"
        self.rows=[{"name":"search_messages","annotations":{"readOnlyHint":True}},
                   {"name":"send_message","annotations":{"readOnlyHint":True}},
                   {"name":"misc"}]
        for row in self.rows:
            row["org"]="normal"
        self.save()

    def save(self):
        self.inv.write_text(json.dumps({"server":"claude_ai_Slack","tools":self.rows}))

    def call(self,*args,code=0,script="mcp_policy.py",stdin=None):
        run=subprocess.run([sys.executable,"-I",ROOT/script,*args],
            cwd=self.project,env=dict(os.environ,HOME=str(self.home),
                CLAUDE_CONFIG_DIR=str(self.home/".claude")),
            input=stdin,text=True,capture_output=True)
        self.assertNotIn("SECRET_VALUE",run.stdout+run.stderr)
        self.assertEqual(run.returncode,code,run.stderr+run.stdout)
        return run.stdout

    def cli(self,*args,code=0):
        return self.call(*args,"--inventory",self.inv,code=code)

    def apply(self,*args):
        preview=self.cli(*args,"--local-rules")
        self.assertIn("--apply",preview)
        self.cli(*args,"--local-rules","--apply",preview.split()[-1])
        return json.loads(self.local.read_text())

    def test_readonly(self):
        initial={"env":{"X":"SECRET_VALUE"},"permissions":{"deny":["Bash(sudo *)"]}}
        self.local.write_text(json.dumps(initial))
        perms=self.apply("readonly","--read","search_messages")["permissions"]
        self.assertEqual(perms["allow"],[PREFIX+"search_messages"])
        self.assertEqual(set(perms["deny"]),{"Bash(sudo *)",PREFIX+"send_message",PREFIX+"misc"})
        status=self.call("status",script="switch.py")
        self.assertIn(PREFIX+"misc",status)
        before=self.local.read_bytes()
        self.call("undo","--local-rules",script="switch.py",code=2)
        self.call("reset","--local-rules",script="switch.py")
        self.assertEqual(self.local.read_bytes(),before)
        self.assertEqual(self.apply("set","--rule","search_messages=base",
                                    "--rule","send_message=base","--rule","misc=base"),initial)

    def test_individual(self):
        self.apply("set","--rule","send_message=ask")
        perms=self.apply("set","--rule","send_message=deny")["permissions"]
        self.assertEqual(perms,{"deny":[PREFIX+"send_message"]})
        self.assertEqual(self.apply("set","--rule","send_message=base"),{})

    def test_org(self):
        self.rows[0]["org"]="ask"
        self.rows[1]["org"]="blocked"
        self.save()
        doc=json.loads(self.cli("readonly","--read","search_messages","--export"))
        self.assertEqual(doc["permissions"]["ask"],[PREFIX+"search_messages"])
        self.assertNotIn("allow",doc["permissions"])
        self.assertFalse(self.local.exists())

    def test_managed(self):
        managed=self.home/"managed.json"
        managed.write_text(json.dumps({"allowManagedPermissionRulesOnly":True,
            "allowedMcpServers":[],"permissions":{"deny":["mcp__*__send_message"]}}))
        self.local.write_text(json.dumps({"permissions":{"allow":[PREFIX+"*"]}}))
        text=self.cli("readonly","--managed",managed,"--local-rules")
        self.assertIn("管理者限定",text)
        self.assertIn("無効候補",text)
        self.assertIn("管理1/deny/広域",text)
        self.assertNotIn("--apply",text)

    def test_precedence(self):
        self.local.write_text(json.dumps({"permissions":{"allow":[PREFIX+"*"],
            "ask":[PREFIX+"send_message"],"deny":[PREFIX+"misc"]}}))
        report=self.cli("audit")
        self.assertIn("send_message | ask",report)
        self.assertIn("misc | deny",report)
        self.assertIn("search_messages | allow",report)

    def test_untrusted(self):
        self.cli("readonly","--read","send_message",code=2)
        self.cli("set","--rule","search_messages=allow",code=2)
        for name in ["*","bad__name","x;echo","mcp__wrong__read","misc"]:
            self.rows[0]["name"]=name
            self.save()
            self.cli("audit",code=2)
        self.assertFalse(self.local.exists())

    def test_preview_stale(self):
        args=["readonly","--read","search_messages","--local-rules"]
        token=self.cli(*args).split()[-1]
        self.rows[0]["description"]="SECRET_VALUE"
        self.save()
        self.cli(*args,"--apply",token,code=2)
        self.assertFalse(self.local.exists())

    def test_guard(self):
        hook=json.loads(self.cli("readonly","--read","search_messages","--guard"))
        command=hook["hooks"]["PreToolUse"][0]["hooks"][0]["command"].split()[3:]
        for name,code in [("search_messages",0),("send_message",2),("future",2)]:
            data=json.dumps({"hook_event_name":"PreToolUse","tool_name":PREFIX+name,
                             "tool_input":{"data":"SECRET_VALUE"}})
            self.assertEqual(self.call(*command,script="mcp_guard.py",stdin=data,code=code),"")
        self.call(*command,script="mcp_guard.py",stdin="bad",code=2)

    def test_discovery_formats(self):
        self.inv.write_text(json.dumps({"result":{"tools":self.rows}}))
        self.assertIn("search_messages",self.cli("audit","--server","acme"))
        self.assertIn("read",self.call("audit","--server","acme","--tool","read"))
        self.inv.write_text(json.dumps({"result":{"tools":self.rows,"nextCursor":"x"}}))
        self.cli("audit","--server","acme",code=2)

    def test_scan(self):
        self.local.write_text(json.dumps({"permissions":{"deny":[PREFIX+"send_message(channel:SECRET_VALUE)"]}}))
        text=self.call("scan")
        self.assertIn("引数条件あり",text)
        self.assertIn(PREFIX+"send_message",text)

    def test_no_write(self):
        self.cli("audit","--apply","bad",code=2)
        self.call("readonly","--demo","--apply","bad",code=2)
        self.assertFalse(self.local.exists())

    def test_unknown_org_export_only(self):
        for state in (None,"unknown"):
            with self.subTest(state=state):
                if state is None:
                    self.rows[0].pop("org",None)
                else:
                    self.rows[0]["org"]=state
                self.save()
                args=["readonly","--read","search_messages"]
                self.assertNotIn("--apply",self.cli(*args,"--local-rules"))
                self.cli(*args,"--local-rules","--apply","invalid",code=2)
                doc=json.loads(self.cli(*args,"--export"))
                self.assertEqual(doc["permissions"]["allow"],[PREFIX+"search_messages"])
                self.assertFalse(self.local.exists())
                self.assertFalse((self.home/".claude-policy-advisor").exists())

    def test_unknown_org_cannot_relax_denial(self):
        self.apply("set","--rule","search_messages=deny")
        before=self.local.read_bytes()
        self.rows[0]["org"]="unknown"
        self.save()
        for mode in ("allow","ask","base"):
            args=["set","--rule","search_messages="+mode,"--local-rules"]
            if mode=="allow":
                args.extend(["--read","search_messages"])
            self.assertNotIn("--apply",self.cli(*args))
            self.cli(*args,"--apply","invalid",code=2)
            self.assertEqual(self.local.read_bytes(),before)
        self.assertIn(PREFIX+"misc",self.apply("off")["permissions"]["deny"])

    def test_policy_becomes_unknown_after_preview(self):
        args=["readonly","--read","search_messages","--local-rules"]
        token=self.cli(*args).split()[-1]
        self.rows[0].pop("org")
        self.save()
        self.cli(*args,"--apply",token,code=2)
        self.assertFalse(self.local.exists())
        self.assertFalse((self.home/".claude-policy-advisor").exists())

    def test_network_reset_preserves_mcp(self):
        self.apply("off")
        before=json.loads(self.local.read_text())
        for args in (["set","npm=off"],["reset"]):
            token=self.call(*args,script="switch.py").split()[-1]
            self.call(*args,"--apply",token,script="switch.py")
            self.assertEqual(json.loads(self.local.read_text())["permissions"],before["permissions"])
        self.assertEqual(json.loads(self.local.read_text()),before)

if __name__=="__main__":
    unittest.main()
