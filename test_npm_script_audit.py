import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from npm_script_audit import audit, main


class NpmScriptAuditTests(unittest.TestCase):
    def test_valid_scripts_and_existing_node_target(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "build.js").write_text("// synthetic", encoding="utf-8")
            self.assertEqual(audit({"scripts": {"build": "node build.js"}}, root), [])

    def test_quoted_node_target_with_spaces(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "scripts" / "build tools.mjs"
            target.parent.mkdir()
            target.write_text("// synthetic", encoding="utf-8")
            for command in ('node "scripts/build tools.mjs"', "node 'scripts/build tools.mjs'"):
                with self.subTest(command=command):
                    self.assertEqual(audit({"scripts": {"build": command}}, root), [])

    def test_missing_quoted_node_target_with_spaces(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            findings = audit({"scripts": {"build": 'node "scripts/build tools.mjs"'}}, root)
            self.assertTrue(any("does not exist: scripts/build tools.mjs" in f["message"] for f in findings))

    def test_wrong_scripts_type_and_empty_command(self):
        self.assertIn("scripts must be an object", audit({"scripts": []}, Path.cwd())[0]["message"])
        self.assertTrue(any("non-empty" in f["message"] for f in audit({"scripts": {"test": " "}}, Path.cwd())))

    def test_missing_node_target(self):
        findings = audit({"scripts": {"start": "node src/missing.js"}}, Path.cwd())
        self.assertTrue(any("does not exist" in f["message"] for f in findings))

    def test_dynamic_node_targets_are_not_resolved(self):
        commands = (
            "node $ENTRY.js",
            'node "${ENTRY}.js"',
            "node $(resolve-entry).js",
            "node %ENTRY%.js",
            "node !ENTRY!.js",
        )
        for command in commands:
            with self.subTest(command=command):
                findings = audit({"scripts": {"build": command}}, Path.cwd())
                self.assertFalse(any(f["level"] == "error" for f in findings))

    def test_node_target_after_unspaced_shell_separator_is_checked(self):
        findings = audit({"scripts": {"build": "npm run lint&&node missing.js"}}, Path.cwd())
        self.assertTrue(any("does not exist: missing.js" in f["message"] for f in findings))

    def test_node_target_text_in_quoted_output_is_ignored(self):
        findings = audit({"scripts": {"docs": 'echo "node missing.js"'}}, Path.cwd())
        self.assertFalse(any(f["level"] == "error" for f in findings))

    def test_quoted_shell_separator_does_not_start_node_command(self):
        findings = audit({"scripts": {"docs": 'echo "example && node missing.js"'}}, Path.cwd())
        self.assertFalse(any(f["level"] == "error" for f in findings))

    def test_chained_shell_command_is_review_only(self):
        findings = audit({"scripts": {"build": "npm run lint && node build.js"}}, Path.cwd())
        self.assertTrue(any(f["level"] == "review" for f in findings))

    def test_single_ampersand_shell_command_is_review_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ("first.js", "second.js"):
                (root / name).write_text("// synthetic", encoding="utf-8")
            findings = audit({"scripts": {"build": "node first.js & node second.js"}}, root)
            self.assertTrue(any(f["level"] == "review" for f in findings))

    def test_quoted_ampersand_is_not_reported_as_shell_chaining(self):
        self.assertEqual(audit({"scripts": {"label": "echo 'A&B'"}}, Path.cwd()), [])

    def test_path_escape(self):
        findings = audit({"scripts": {"run": "node ../outside.js"}}, Path("C:/synthetic/project"))
        self.assertTrue(any("escapes" in f["message"] for f in findings))

    def test_cli_json_and_invalid_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "package.json"
            path.write_text(json.dumps({"scripts": {"ok": "echo hi"}}), encoding="utf-8")
            with patch("sys.stdout") as output:
                self.assertEqual(main([str(path), "--json"]), 0)
                self.assertTrue(json.loads("".join(call.args[0] for call in output.write.call_args_list))["valid"])
            path.write_text("{", encoding="utf-8")
            self.assertEqual(main([str(path)]), 2)


if __name__ == "__main__":
    unittest.main()
