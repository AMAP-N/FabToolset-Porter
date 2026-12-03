import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))
import porter


UE58_DIR = Path(os.environ.get("UE58_DIR", r"C:\Program Files\Epic Games\UE_5.8"))
UE59_DIR = Path(os.environ.get("UE59_DIR", r"C:\Program Files\Epic Games\UE_5.9"))
HAS_ENGINES = (UE58_DIR / "Engine" / "Plugins" / "Fab" / "Fab.uplugin").is_file() and (
    UE59_DIR / "Engine" / "Plugins" / "Fab" / "Fab.uplugin"
).is_file()


class TestPorterUnit(unittest.TestCase):
    def test_patch_uplugin(self):
        src = '{\n\t"EngineVersion": "5.9.0",\n\t"Version": 23\n}\n'
        out = porter.patch_uplugin(src, "5.8.0")
        self.assertIn('"EngineVersion": "5.8.0"', out)
        self.assertNotIn("5.9.0", out)

    def test_patch_fab_toolset_build_cs(self):
        src = (
            '\t\tPrivateDependencyModuleNames.AddRange(\n'
            '\t\t\tnew string[]\n'
            '\t\t\t{\n'
            '\t\t\t\t"AsyncFunctionResult",\n'
            '\t\t\t\t"CoreUObject",\n'
            '\t\t\t}\n'
            '\t\t\t);\n'
        )
        out = porter.patch_fab_toolset_build_cs(src)
        self.assertNotIn("AsyncFunctionResult", out)
        self.assertIn('"CoreUObject",', out)

    def test_patch_fab_toolset_h(self):
        src = (
            '#include "AsyncFunctionResult/AsyncFunctionResultString.h"\n'
            'UAsyncFunctionResultString* A();\n'
            'UAsyncFunctionResultString* B();\n'
            'UAsyncFunctionResultString* C();\n'
            'UAsyncFunctionResultString* D();\n'
            'UAsyncFunctionResultString* E();\n'
            'UAsyncFunctionResultString* F();\n'
        )
        out = porter.patch_fab_toolset_h(src)
        self.assertIn('#include "ToolsetRegistry/ToolCallAsyncResultString.h"', out)
        self.assertEqual(out.count("UToolCallAsyncResultString*"), 6)
        self.assertNotIn("AsyncFunctionResult", out)


@unittest.skipUnless(HAS_ENGINES, "UE 5.8 and UE 5.9 installations are required")
class TestPorterIntegration(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = Path(tempfile.mkdtemp(prefix="fabtoolset_porter_test_"))
        self.project_file = self.tmp_dir / "TestProj.uproject"
        self.project_file.write_text(
            json.dumps(
                {
                    "FileVersion": 3,
                    "EngineAssociation": "5.8",
                    "Plugins": [
                        {"Name": "ModelContextProtocol", "Enabled": True},
                        {"Name": "AllToolsets", "Enabled": True},
                    ],
                },
                indent=2,
            ),
            encoding="utf-8",
        )

    def tearDown(self):
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def test_dry_run_port_and_revert(self):
        dry_proc = subprocess.run(
            [
                sys.executable,
                str(REPO_ROOT / "porter.py"),
                "port",
                "--project",
                str(self.project_file),
                "--ue58",
                str(UE58_DIR),
                "--ue59",
                str(UE59_DIR),
                "--dry-run",
            ],
            capture_output=True,
            text=True,
        )
        self.assertEqual(dry_proc.returncode, 0, dry_proc.stderr)
        dry_data = json.loads(dry_proc.stdout)
        self.assertTrue(dry_data["ok"])
        self.assertFalse((self.tmp_dir / "Plugins" / "Fab").exists())

        port_proc = subprocess.run(
            [
                sys.executable,
                str(REPO_ROOT / "porter.py"),
                "port",
                "--project",
                str(self.project_file),
                "--ue58",
                str(UE58_DIR),
                "--ue59",
                str(UE59_DIR),
            ],
            capture_output=True,
            text=True,
        )
        self.assertEqual(port_proc.returncode, 0, port_proc.stderr)
        port_data = json.loads(port_proc.stdout)
        self.assertTrue(port_data["ok"])

        dst_fab = self.tmp_dir / "Plugins" / "Fab"
        self.assertTrue((dst_fab / "Fab.uplugin").is_file())

        uplugin_data = json.loads((dst_fab / "Fab.uplugin").read_text(encoding="utf-8"))
        self.assertEqual(uplugin_data["EngineVersion"], "5.8.0")

        pipeline_58 = UE58_DIR / "Engine" / "Plugins" / "Fab" / "Source" / "Fab" / "Private" / "Pipelines" / "InterchangeMegascansPipeline.cpp"
        pipeline_dst = dst_fab / "Source" / "Fab" / "Private" / "Pipelines" / "InterchangeMegascansPipeline.cpp"
        self.assertEqual(pipeline_dst.read_bytes(), pipeline_58.read_bytes())

        for p in (dst_fab / "Source").rglob("*"):
            if p.is_file():
                self.assertNotIn("AsyncFunctionResult", p.read_text(encoding="utf-8", errors="ignore"), str(p))

        toolset_mod = (dst_fab / "Source" / "FabToolset" / "Private" / "FabToolsetModule.cpp").read_text(encoding="utf-8")
        self.assertIn("GetOnPostEngineInit", toolset_mod)

        toolset_h = (dst_fab / "Source" / "FabToolset" / "Private" / "FabToolset.h").read_text(encoding="utf-8")
        self.assertIn("UToolCallAsyncResultString", toolset_h)

        backup_dir = self.tmp_dir / "backup"
        rev_proc = subprocess.run(
            [
                sys.executable,
                str(REPO_ROOT / "porter.py"),
                "revert",
                "--project",
                str(self.project_file),
                "--backup-dir",
                str(backup_dir),
            ],
            capture_output=True,
            text=True,
        )
        self.assertEqual(rev_proc.returncode, 0, rev_proc.stderr)
        rev_data = json.loads(rev_proc.stdout)
        self.assertTrue(rev_data["removed"])
        self.assertFalse(dst_fab.exists())
        self.assertTrue((backup_dir / "Fab_reverted" / "Fab.uplugin").is_file())


if __name__ == "__main__":
    unittest.main()
