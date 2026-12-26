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

    def test_wrong_scripts_type_and_empty_command(self):
        self.assertIn("scripts must be an object", audit({"scripts": []}, Path.cwd())[0]["message"])
        self.assertTrue(any("non-empty" in f["message"] for f in audit({"scripts": {"test": " "}}, Path.cwd())))

    def test_missing_node_target(self):
        findings = audit({"scripts": {"start": "node src/missing.js"}}, Path.cwd())
        self.assertTrue(any("does not exist" in f["message"] for f in findings))

    def test_node_target_after_unspaced_shell_separator_is_checked(self):
        findings = audit({"scripts": {"build": "npm run lint&&node missing.js"}}, Path.cwd())
        self.assertTrue(any("does not exist: missing.js" in f["message"] for f in findings))

    def test_quoted_node_target_can_contain_spaces(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "build tools.js").write_text("// synthetic", encoding="utf-8")
            self.assertEqual(audit({"scripts": {"build": 'node "build tools.js"'}}, root), [])

    def test_chained_shell_command_is_review_only(self):
        findings = audit({"scripts": {"build": "npm run lint && node build.js"}}, Path.cwd())
        self.assertTrue(any(f["level"] == "review" for f in findings))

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
