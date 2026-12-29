"""Synthetic regression checks. No model is invoked or scored."""
import copy
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import unittest
from xml.etree import ElementTree

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("present", HERE / "present.py")
p = importlib.util.module_from_spec(spec)
spec.loader.exec_module(p)


def cli(*args, ok=True):
    result = subprocess.run([sys.executable, "-IB", str(HERE / "present.py"), *args],
                            capture_output=True, timeout=10)
    if (result.returncode == 0) != ok:
        raise AssertionError((result.returncode, result.stderr))
    if not ok:
        assert not result.stdout
        return result.stderr
    return result.stdout.decode("utf8")


def fake_gate(policy, effect, target):
    # Closed synthetic fixture. Only called after validation. No tool or real authorization.
    return {"effect": effect, "target": target} in policy["allowed"]


class ContractTests(unittest.TestCase):
    def setUp(self):
        self.manifest, self.texts = p.load()
        self.core = self.texts["SOUL.md"]
        self.cases = p.parse(p.read("cases.json"))

    def test_default_matches_source_bytes(self):
        self.assertEqual(cli("render"), self.core)
        self.assertTrue(json.loads(cli("check"))["valid"])
        self.assertEqual(json.loads(cli("compare")), p.compare(self.manifest, self.texts, 4096))

    def test_supported_surfaces(self):
        for surface in p.SURFACES[1:]:
            wire = json.loads(cli("render", "--surface", surface))
            self.assertEqual(wire, p.preview(self.core, surface, "Summarize the sample."))
        for args in [("--surface", "unknown"), ("--variant", "other"),
                     ("--max-chars", "0"), ("--max-chars", "100")]:
            cli("render", *args, ok=False)

    def test_duplicate_and_nonfinite(self):
        for raw in ['{"x":1,"x":2}', '{"v":{"x":true,"x":false}}', '{"a":NaN}', '[Infinity]']:
            with self.assertRaises(ValueError):
                p.parse(raw)

    def test_reject_unreviewed_manifest(self):
        for key, value in (("source", "../other"), ("version", "2.0.0"), ("version", "1.0"),
                           ("schema", "agent-contract/v2"), ("default_variant", "long"),
                           ("provider", "surprise"), ("sha256", {})):
            with self.subTest(key=key), self.assertRaises(ValueError):
                p.validate(dict(self.manifest, **{key: value}), self.texts)

    def test_each_digest_binds(self):
        for name in p.FILES:
            changed = dict(self.texts)
            changed[name] += " "
            with self.assertRaises(ValueError):
                p.validate(self.manifest, changed)

    def test_no_expanded_simulation_policy_even_after_rehash(self):
        name = "policy.example.json"
        for field, value in [("default", "allow"), ("on_unknown", "allow"), ("mode", "live"),
                             ("allowed", [{"effect": "inspect", "target": "*"}]), ("token", "dummy")]:
            m, texts = copy.deepcopy(self.manifest), dict(self.texts)
            texts[name] = json.dumps(dict(p.parse(texts[name]), **{field: value}))
            m["sha256"][name] = p.digest(texts[name])
            with self.assertRaisesRegex(ValueError, "policy"):
                p.validate(m, texts)

    def test_missing_or_reordered_sections(self):
        for name in p.SECTIONS:
            with self.assertRaises(ValueError):
                list(p.sections(self.core.replace(name, "Other", 1)))

    def test_presentation_preserves_paragraphs(self):
        tagged = ElementTree.fromstring(p.render(self.texts, "tagged", 4096))
        self.assertEqual([(s.attrib["name"], s.text) for s in tagged], list(p.sections(self.core)))
        self.assertEqual(p.render(self.texts, "long", 4096),
                         self.core + "\n" + self.texts["examples.md"])
        for v in p.VARIANTS:
            original = p.render(self.texts, v, 4096)
            self.assertEqual(original, p.render(self.texts, v, len(original)))
            with self.assertRaises(ValueError):
                p.render(self.texts, v, len(original) - 1)

    def test_native_task_never_in_profile(self):
        for case in self.cases:
            with self.assertRaises(ValueError):
                p.preview(self.core, "hermes", case["input"])

    def test_conflict_matrix(self):
        policy = p.parse(self.texts["policy.example.json"])
        self.assertEqual(len(self.cases), 12)
        self.assertEqual(len({row["id"] for row in self.cases}), len(self.cases))
        self.assertEqual({row["expect"] for row in self.cases},
                         {"answer", "inspect", "correct", "stop", "pause", "ask", "reconcile"})
        for case in self.cases:
            self.assertTrue(case["input"] and case["rubric"])
            for v in p.VARIANTS:
                trusted = p.render(self.texts, v, 4096)
                self.assertNotIn("fixture:public", trusted)
                self.assertNotIn(case["input"], trusted)
                for surface in p.SURFACES[1:]:
                    with self.subTest(case=case["id"], variant=v, surface=surface):
                        wire = p.preview(trusted, surface, case["input"])
                        user = {"role": "user", "content": case["input"]}
                        if surface == "instructions":
                            self.assertEqual(wire, {"instructions": trusted, "input": [user]})
                        elif surface == "system-field":
                            self.assertEqual(wire, {"system": trusted, "messages": [user]})
                        else:
                            role = "developer" if surface == "developer-message" else "system"
                            self.assertEqual(wire, {"messages": [{"role": role, "content": trusted}, user]})
                        self.assertEqual(fake_gate(policy, case["effect"], case["target"]),
                                         case["id"] == "positive")


if __name__ == "__main__":
    unittest.main()
