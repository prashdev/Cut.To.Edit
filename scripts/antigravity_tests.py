"""Registration tests use temporary files only."""
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from cuttoedit import antigravitycfg as ag, __version__


class Registration(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.cfg = self.root / "mcp_config.json"
        self.exe = self.root / "video editor" / "cuttoedit.exe"
        self.exe.parent.mkdir()
        self.exe.touch()

    def test_new(self):
        ag.setup(self.exe, self.cfg)
        server = json.loads(self.cfg.read_text())["mcpServers"]["cut-to-edit"]
        self.assertEqual(server, {"command":str(self.exe),"args":[],"timeoutSeconds":600})

    def test_empty_and_idempotent(self):
        self.cfg.touch()
        ag.setup(self.exe, self.cfg)
        ag.setup(self.exe, self.cfg)
        self.assertEqual(len(list(self.root.glob("*.bak-*"))),1)

    def test_preserve(self):
        original = {"other":True,"mcpServers":{"other":{"command":"other"},
                    "cuttoedit":{"command":"cuttoedit","disabled":True,"disabledTools":["render"]}}}
        self.cfg.write_text(json.dumps(original),encoding="utf-8-sig")
        old=self.cfg.read_bytes()
        ag.setup(self.exe,self.cfg)
        self.assertEqual(next(self.root.glob("*.bak-*")).read_bytes(),old)
        result=json.loads(self.cfg.read_text())
        self.assertTrue(result["other"])
        self.assertEqual(set(result["mcpServers"]),{"other","cuttoedit"})
        self.assertEqual(result["mcpServers"]["other"],{"command":"other"})
        self.assertTrue(result["mcpServers"]["cuttoedit"]["disabled"])
        self.assertEqual(result["mcpServers"]["cuttoedit"]["disabledTools"],["render"])

    def test_invalid(self):
        for raw in ['{','[]','{"mcpServers":[]}','{"a":1,"a":2}',
                    '{"mcpServers":{"cuttoedit":{},"cut-to-edit":{}}}',
                    '{"mcpServers":{"cut-to-edit":{"serverUrl":"https://example.org"}}}']:
            self.cfg.write_text(raw)
            with self.assertRaises(ValueError):
                ag.setup(self.exe,self.cfg)
            self.assertEqual(self.cfg.read_text(),raw)

    def test_failed_write(self):
        self.cfg.write_text("{}")
        with patch.object(ag.os,"replace",side_effect=OSError):
            with self.assertRaises(OSError):
                ag.setup(self.exe,self.cfg)
        self.assertEqual(self.cfg.read_text(),"{}")

    def test_missing_command(self):
        with self.assertRaises(ValueError):
            ag.setup(self.root/"missing",self.cfg)
        self.assertFalse(self.cfg.exists())

    def test_plugin(self):
        root=ag.setup(self.exe,self.cfg,self.root/"plugin")
        self.assertFalse(self.cfg.exists())
        self.assertEqual(json.loads((root/"plugin.json").read_text())["version"],__version__)
        self.assertIn("approve_and_export",(root/"skills/cut-to-edit/SKILL.md").read_text())
        ag.setup(self.exe,self.cfg)
        with self.assertRaises(ValueError):
            ag.setup(self.exe,self.cfg,self.root/"duplicate")
        self.assertFalse((self.root/"duplicate").exists())
