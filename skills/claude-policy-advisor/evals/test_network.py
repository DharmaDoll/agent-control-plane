"""Offline end-to-end tests against disposable project and home directories."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

HERE=Path(__file__).resolve().parents[1] / "scripts"
HOST="files.pythonhosted.org:443"
ERROR="Exit code 1\nConnection blocked by network allowlist: "+HOST

class NetworkTest(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home=Path(temp.name)
        self.repo=self.home/"working tree"
        self.local=self.repo/".claude/settings.local.json"
        self.local.parent.mkdir(parents=True)
        subprocess.run(["/usr/bin/git", "init", "--template=", "-q", str(self.repo)],
                       check=True, capture_output=True)
        self.admin=self.home/"managed.json"
        self.env=dict(os.environ,HOME=str(self.home),CLAUDE_CONFIG_DIR=str(self.home/".claude"),
                      CLAUDE_PROJECT_DIR=str(self.repo))

    def cli(self,*args,stdin="",code=0,script="network.py"):
        p=subprocess.run([sys.executable,"-I","-B",HERE/script,*args],input=stdin,text=True,
                         env=self.env,cwd=self.repo,capture_output=True,timeout=10)
        self.assertNotIn("SECRET_VALUE",p.stdout+p.stderr)
        self.assertEqual(p.returncode,code,p.stderr+p.stdout)
        return p.stdout

    def diagnostic(self,error=ERROR,*args):
        return json.loads(self.cli("diagnose","--json",*args,stdin=error))

    def hook(self,error=ERROR,**extra):
        event={"hook_event_name":"PostToolUseFailure","tool_name":"Bash","error":error,
               "tool_input":{"command":"SECRET_VALUE"},"transcript_path":"SECRET_VALUE"}
        event.update(extra)
        return self.cli("hook",stdin=json.dumps(event))

    def test_generated_hook(self):
        cfg=json.loads(self.cli("hook-config"))
        command=cfg["hooks"]["PostToolUseFailure"][0]["hooks"][0]
        event={"hook_event_name":"PostToolUseFailure","tool_name":"Bash","error":ERROR}
        run=subprocess.run([command["command"],*command["args"]],input=json.dumps(event),
                           env=self.env,cwd=self.repo,text=True,capture_output=True,check=True)
        data=json.loads(run.stdout)["hookSpecificOutput"]
        self.assertEqual(data["hookEventName"],"PostToolUseFailure")
        self.assertIn(HOST,data["additionalContext"])
        self.assertFalse(self.local.exists())

    def test_minimal_session(self):
        item=self.diagnostic()
        self.assertEqual((item["action"],item["group"]),("session","pypi"))
        network=json.loads(self.cli("session","--endpoint",HOST))["sandbox"]["network"]
        self.assertEqual(network["allowedDomains"],[HOST])
        self.assertTrue(network["strictAllowlist"])
        self.assertFalse(self.local.exists())

    def test_project(self):
        candidate=json.loads(self.cli("project","--endpoint",HOST))
        self.assertEqual(candidate,{"sandbox":{"network":{"allowedDomains":[HOST]}}})
        self.admin.write_text(json.dumps({"sandbox":{"network":{"strictAllowlist":True}}}))
        self.cli("project","--endpoint",HOST,"--managed",self.admin,code=2)
        self.assertFalse(self.local.exists())

    def test_credential_redaction(self):
        msg="Connection blocked by network allowlist: https://test:SECRET_VALUE@files.pythonhosted.org/SECRET_VALUE?a=SECRET_VALUE"
        self.assertIn(HOST,self.hook(msg))
        self.assertNotIn("SECRET_VALUE",self.cli("diagnose",stdin=msg))
        bad="Connection blocked by network allowlist: SECRET_VALUE.do-not-disclose.net:443"
        self.assertNotIn("do-not-disclose",self.hook(bad))

    def test_unknown_host_port(self):
        for host in ["assets.example.org:443","pypi.org:8443","sub.pypi.org:443","npm.corp.example:443"]:
            self.assertEqual(self.diagnostic("Connection blocked by network allowlist: "+host)["action"],"request")
            self.cli("session","--endpoint",host,code=2)

    def test_managed(self):
        args=["--managed",HERE.parent/"assets/profiles/ume.json"]
        self.assertEqual(self.diagnostic(ERROR,*args)["action"],"request")
        self.cli("session","--endpoint",HOST,*args,code=2)
        self.assertIn("申請",self.hook("only managed settings can add it: "+HOST))
        self.assertEqual(self.diagnostic(ERROR.replace(HOST,"registry.npmjs.org:443"),*args)["action"],"check")

    def test_recovery(self):
        args=["set","pypi=off"]
        plan=self.cli(*args,script="switch.py").split()[-1]
        self.cli(*args,"--apply",plan,script="switch.py")
        before=self.local.read_bytes()
        data=self.diagnostic()
        self.assertEqual(data["action"],"restore")
        self.assertCountEqual(data["restore"],[HOST,"pypi.org:443"])
        self.assertIn("pypi=on",self.hook())
        self.cli("session","--endpoint",HOST,code=2)
        self.assertEqual(before,self.local.read_bytes())
        self.local.write_bytes(before+b" ")
        self.assertEqual(self.diagnostic()["action"],"review")

    def test_denials_and_webfetch(self):
        self.local.write_text(json.dumps({"sandbox":{"network":{"deniedDomains":[HOST]}}}))
        self.assertEqual(self.diagnostic()["action"],"review")
        self.local.write_text(json.dumps({"permissions":{"deny":["WebFetch(domain:*.pythonhosted.org)"]}}))
        self.assertEqual(self.diagnostic()["action"],"review")
        self.local.write_text(json.dumps({"permissions":{"allow":["WebFetch(domain:files.pythonhosted.org)"]}}))
        self.assertEqual(self.diagnostic()["action"],"check")

    def test_repository_ignored(self):
        self.admin.write_text(json.dumps({"sandbox":{"enabled":True,"allowUnsandboxedCommands":False}}))
        self.local.write_text(json.dumps({"sandbox":{"network":{"allowedDomains":[HOST]}}}))
        self.assertEqual(self.diagnostic(ERROR,"--managed",self.admin)["action"],"session")

    def test_unrelated_errors(self):
        for text,kind in [("HTTP 403 Forbidden","auth"),("HTTP 401","auth"),
                          ("Could not resolve host: pypi.org","dns"),
                          ("SSL certificate problem","tls"),("ECONNREFUSED","connect"),
                          ("Timeout: command timed out","connect"),("HTTP 429","rate"),
                          ("npm test failed","other")]:
            self.assertEqual(self.diagnostic(text)["signal"],kind)
            self.assertEqual(self.hook(text),"")
        self.assertEqual(self.hook(is_interrupt=True),"")
        self.assertEqual(self.hook(tool_name="WebFetch"),"")
        self.assertEqual(self.hook(hook_event_name="PostToolUse"),"")
        self.assertEqual(self.cli("hook",stdin="not JSON"),"")

    def test_no_guessing(self):
        self.assertEqual(self.diagnostic(ERROR+" pypi.org:443")["action"],"identify")
        self.assertEqual(self.diagnostic("CONNECT tunnel failed, response 403 "+HOST)["action"],"check")
        self.assertEqual(self.diagnostic(ERROR.replace(":443",""))["group"],"pypi")
        self.assertEqual(self.diagnostic(ERROR.replace(":443",""))["action"],"identify")
        self.assertEqual(self.diagnostic("host is on the deny list "+HOST)["action"],"review")
        self.assertEqual(self.diagnostic("not in this command's allowed_domains "+HOST)["action"],"check")
        self.assertEqual(self.diagnostic("CONNECT tunnel failed, response 403")["action"],"identify")

    def test_malformed(self):
        self.local.write_text('{"sandbox":null}')
        self.assertEqual(self.diagnostic()["action"],"check")
        self.cli("session","--endpoint",HOST,code=2)
        for host in ["*.example.org:443","x:70000","https://example.org:443","pypi.org:443;echo"]:
            self.cli("diagnose","--reason","policy","--endpoint",host,code=2)

if __name__=="__main__":
    unittest.main()
