"""No network, container engine, secrets, hypervisor or live IdP."""
import copy
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch, Mock
import pilot as p

EX = "pilot.example.json"
ARC = "/var/lib/vz/dump/vzdump-qemu-9501-2026_01_02-10_00_00.vma.zst"
TEMPLATE = "template: 1\nide2: local:vm-9000-cloudinit,media=cdrom\n"


def cli(*args, ok=True):
    r = subprocess.run([sys.executable, "-IB", "pilot.py", *args], capture_output=True, text=True)
    if (r.returncode == 0) != ok:
        raise AssertionError((r.returncode, r.stderr))
    return json.loads(r.stdout) if ok else r.stderr


class Tests(unittest.TestCase):
    def setUp(self):
        self.c = p.read(EX)
        self.c.update(template_sha256=p.digest(TEMPLATE.encode()),
                      issuer="https://auth.pilot.test", origin="https://web.pilot.test",
                      image="registry.pilot.test/hermes@sha256:" + "a"*64)
        self.e = p.auth(self.c)
        self.calls = []
        self.occupied = []
        self.status = "stopped"
        self.raw = ("name: {0}\ndescription: {0}\ncores: 4\nmemory: 8192\n"
                    "net0: virtio,bridge=vmbr42,firewall=1\n").format(p.identity(self.c))

    def fake(self, *args):
        self.calls.append(args)
        if args[0] == "pvesh":
            return json.dumps([dict(vmid=v) for v in self.occupied])
        if args[:2] == ("qm", "status"):
            return "status: " + self.status
        if args[:2] == ("qm", "config"):
            return {"9000": TEMPLATE, "9501": self.raw, "9502": "onboot: 0"}[args[2]]
        return ""

    def host(self, op):
        opts = (9502, ARC, p.digest(b"file")) if op == "restore" else ()
        return p.host(self.c, op, p.plan(self.c, op, *opts), opts[-1] if opts else None, self.fake)

    def test_entrypoints(self):
        for op in p.ACTIONS:
            extra = ["--restore-id", "9502", "--archive", ARC, "--sha256", "b"*64] if op == "restore" else []
            plan = cli("plan", EX, op, *extra)
            self.assertEqual(plan["action"], op)
            self.assertEqual(len(plan["confirm"]), 64)
            self.assertIn("replace example", cli("apply", EX, op, *extra, "--confirm", plan["confirm"], ok=False))
        self.assertEqual(cli("idp", EX), p.auth(p.read(EX)))
        cli("verify-idp", EX, "--evidence", EX, ok=False)
        cli("plan", EX, "erase", ok=False)

    def test_review_required(self):
        with patch.object(p, "read", return_value=self.c), patch.object(p, "host") as host:
            with self.assertRaisesRegex(ValueError, "review"):
                p.main(["apply", EX, "clone", "--confirm", "x"])
            host.assert_not_called()

    def test_verify_entry(self):
        with patch.object(p, "read", side_effect=[self.c, self.e]), patch("sys.stdout", new=io.StringIO()):
            p.main(["verify-idp", EX, "--evidence", "subset"])

    def test_invalid_manifest(self):
        p.validate(self.c, True)
        for field, bad in [("vmid", True), ("vmid", 9000), ("bridge", "vmbr0"),
                           ("image", "image:latest"), ("version", 2), ("issuer", "http://id.test"),
                           ("client", "-x"), ("operator", "*"), ("secret", "unexpected"),
                           ("origin", self.c["issuer"]), ("origin", "https://x.test/auth?abc"),
                           ("operator", "a\nb"), ("storage", "--force")]:
            with self.subTest(field=field), self.assertRaises(ValueError):
                p.validate(dict(self.c, **{field: bad}))
        with self.assertRaises(ValueError):
            p.unique([("a", 1), ("a", 2)])

    def test_policy(self):
        p.check_auth(self.c, self.e)
        for field, bad in [("require_pkce", False), ("public", 1), ("pkce_challenge_method", "plain"),
                           ("redirect_uris", ["https://other.test/auth/callback"]),
                           ("authorization_policy", "two_factor"), ("grant_types", ["implicit"])]:
            e = copy.deepcopy(self.e)
            e["identity_providers"]["oidc"]["clients"][0][field] = bad
            with self.assertRaises(ValueError):
                p.check_auth(self.c, e)
        for k, bad in [("default_policy", "one_factor"), ("rules", []),
                       ("rules", [dict(policy="two_factor", subject="group:staff")])]:
            e = copy.deepcopy(self.e)
            next(iter(e["identity_providers"]["oidc"]["authorization_policies"].values()))[k] = bad
            with self.assertRaises(ValueError):
                p.check_auth(self.c, e)
        with self.assertRaises(ValueError):
            p.guest(self.c, "activate", None, self.fake)
        self.assertFalse(self.calls)

    def test_service(self):
        unit = p.service(self.c)
        for flag in ("--read-only", "--cap-drop=ALL", "127.0.0.1:9120:9120",
                     "--pull=never", "10001:10001", self.c["image"]):
            self.assertIn(flag, unit)
        for bad in ("--privileged", "docker.sock", "--network=host", "CLIENT_SECRET"):
            self.assertNotIn(bad, unit)
        self.assertEqual(p.config(self.c)["dashboard"]["oauth"]["provider"], "self-hosted")
        self.assertEqual(p.config(self.c)["webapp"]["public_url"], self.c["origin"])

    def test_clone_and_repeat(self):
        self.host("clone")
        self.assertEqual([a[1] for a in self.calls[2:]], ["clone", "set", "config"])
        self.occupied = [9501]
        self.calls.clear()
        self.assertEqual(self.host("clone"), "already provisioned")
        self.assertEqual(len(self.calls), 2)
        self.host("start")
        self.assertEqual(self.calls[-1], ("qm", "start", "9501"))
        self.status = "running"
        self.assertEqual(self.host("start"), "already running")

    def test_foreign_and_drift(self):
        self.occupied = [9501]
        for raw in ("name: other", self.raw + "\nnet1: virtio", self.raw.replace("firewall=1", "firewall=0")):
            with patch.object(self, "raw", raw), self.assertRaises(ValueError):
                self.host("clone")
        self.occupied = []
        self.c["template_sha256"] = "b"*64
        with self.assertRaises(ValueError):
            self.host("clone")
        self.assertFalse(any(a[1] in ("clone", "set") for a in self.calls))

    def test_backup(self):
        self.occupied = [9501]
        self.status = "running"
        with self.assertRaises(ValueError):
            self.host("backup")
        self.status = "stopped"
        self.host("backup")
        self.assertEqual(self.calls[-1][0], "vzdump")

    def test_restore(self):
        for target, path in [(9501, ARC), (9000, ARC), (9502, "/tmp/bad")]:
            with self.assertRaises(ValueError):
                p.plan(self.c, "restore", target, path, "b"*64)
        self.occupied = [9502]
        with self.assertRaises(ValueError):
            self.host("restore")
        self.occupied = []
        with patch("builtins.open", return_value=io.BytesIO(b"bad")), self.assertRaises(ValueError):
            self.host("restore")
        with patch("builtins.open", return_value=io.BytesIO(b"file")):
            self.host("restore")
        self.assertIn(("qm", "set", "9502", "--onboot", "0", "--delete", "net0",
                       "--description", "quarantine-" + p.identity(self.c)), self.calls)
        self.assertFalse(any("start" in step for step in self.calls))

    def test_guest_repeat_and_drift(self):
        files = {p.ROOT / "owner": p.identity(self.c),
                 p.ROOT / "config.yaml": p.dump(p.config(self.c)), p.UNIT: p.service(self.c)}
        with patch.object(p, "image_check"), patch.object(p, "safe"), \
             patch.object(Path, "exists", return_value=True), \
             patch.object(Path, "read_text", autospec=True, side_effect=lambda x, **kw: files[x]), \
             patch.object(os.path, "lexists", return_value=False) as exists:
            p.guest(self.c, "install", self.e, self.fake)
            self.assertEqual(self.calls, [])
            p.guest(self.c, "activate", self.e, self.fake)
            self.assertEqual(self.calls[1][1], "enable")
            self.calls.clear()
            exists.return_value = True
            with self.assertRaises(ValueError):
                p.guest(self.c, "activate", self.e, self.fake)
            exists.return_value = False
            files[p.UNIT] += "drift"
            with self.assertRaises(ValueError):
                p.guest(self.c, "activate", self.e, self.fake)
            self.assertEqual(self.calls, [])

    def test_artifact(self):
        meta = dict(RepoDigests=[self.c["image"]], Os="linux", Architecture="amd64", Config=dict(Env=[]))
        for rev, version in [(p.REV, "3.51.3"), (None, "3.51.3"), (p.REV, "3.51.2")]:
            fake = Mock(side_effect=["28.0", json.dumps([meta]), json.dumps([rev, version])])
            if rev and version == "3.51.3":
                p.image_check(self.c, fake)
            else:
                with self.assertRaises(ValueError):
                    p.image_check(self.c, fake)
        meta["Config"]["Env"] = ["HERMES_DASHBOARD_SESSION_TOKEN=synthetic"]
        with self.assertRaises(ValueError):
            p.image_check(self.c, Mock(side_effect=["28.0", json.dumps([meta])]))


if __name__ == "__main__":
    unittest.main()
