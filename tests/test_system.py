"""Windows 연동 · 업데이트 · 명령줄 · 저장소 규칙 (실제 시작프로그램 폴더는 안 건드림)"""
import io
import os
import re
import sys
import subprocess
import unittest
from contextlib import redirect_stdout

from helpers import ROOT, TempDataCase, write
from widget import config as cfg, winapi, updater, main


class AutostartTest(TempDataCase):
    def setUp(self):
        tmp = self.make_tmp()
        self.patch(winapi, "startup_dir", lambda: tmp)

    def test_state(self):
        self.assertEqual(winapi.autostart_state(), "off")
        with open(winapi.autostart_lnk(), "wb") as f:
            f.write(b"xx" + cfg.SCRIPT.upper().encode("utf-16-le") + b"yy")
        self.assertEqual(winapi.autostart_state(), "on")
        with open(winapi.autostart_lnk(), "wb") as f:
            f.write(r"C:\other\schedule_widget.pyw".encode("utf-16-le"))
        self.assertEqual(winapi.autostart_state(), "other")
        self.assertTrue(winapi.write_autostart(False))
        self.assertEqual(winapi.autostart_state(), "off")

    @unittest.skipUnless(os.name == "nt", "Windows 전용")
    def test_real_shortcut(self):
        self.assertTrue(winapi.write_autostart(True))
        self.assertEqual(winapi.autostart_state(), "on")

    def test_cli(self):
        calls = []
        self.patch(main, "write_autostart", lambda on: calls.append(on) or True)
        with redirect_stdout(io.StringIO()):
            codes = [main.autostart_cli(v) for v in ("on", "off", "maybe")]
        self.assertEqual(codes, [0, 0, 2])
        self.assertEqual(calls, [True, False])

    def test_cli_through_entry_file(self):
        r = subprocess.run([sys.executable, os.path.join(ROOT, "schedule_widget.pyw"),
                            "--autostart", "maybe"], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertIn("usage", r.stdout)


class ExternalProgramTest(unittest.TestCase):
    def test_absolute_paths(self):
        self.assertTrue(os.path.isabs(winapi.POWERSHELL))
        git = winapi.find_exe("git")
        self.assertTrue(git is None or os.path.isabs(git))


class UpdaterTest(TempDataCase):
    """코드 묶음(실행 파일 + widget/ 패키지)을 한 덩어리로 검사 · 보관하는지"""

    def setUp(self):
        self.tmp = self.make_tmp()
        self.patch(cfg, "APP_DIR", self.tmp)
        self.patch(cfg, "FALLBACK_DIR", os.path.join(self.tmp, "data", "fallback"))
        self.patch(cfg, "FALLBACK_MODE", False)
        self.patch(cfg, "LOG_FILE", os.path.join(self.tmp, "data", "error.log"))
        for rel in ("schedule_widget.pyw", "widget/__init__.py", "widget/ui/app.py",
                    "widget/__pycache__/x.py", "tests/test_x.py"):
            self.put(rel, "x = 1\n")

    def put(self, rel, text):
        write(os.path.join(self.tmp, *rel.split("/")), text)

    def test_code_files_and_signature(self):
        self.assertEqual(updater.code_files(self.tmp),
                         ["schedule_widget.pyw", "widget/__init__.py", "widget/ui/app.py"])
        before = updater.code_signature()
        self.put("widget/ui/app.py", "x = 2\n")             # 패키지 안만 바뀌어도 감지
        self.assertNotEqual(before, updater.code_signature())
        self.assertTrue(updater.script_compiles())
        self.put("widget/ui/app.py", "x = (\n")
        self.assertFalse(updater.script_compiles())

    def test_fallback_copies_whole_bundle(self):
        updater.save_fallback()
        self.assertEqual(updater.code_files(cfg.FALLBACK_DIR), updater.code_files(self.tmp))
        self.assertEqual(updater.code_signature(cfg.FALLBACK_DIR), updater.code_signature())
        launched = []
        self.patch(updater, "spawn", lambda args: launched.append(args) or True)
        self.assertFalse(updater.launch_fallback())         # 지금 코드와 같으면 실행 안 함
        self.put("widget/ui/app.py", "x = 2\n")
        self.assertTrue(updater.launch_fallback())
        self.assertEqual(launched[0][0], os.path.join(cfg.FALLBACK_DIR, "schedule_widget.pyw"))
        self.assertIn("--fallback", launched[0])

    def test_failing_tests_block_update(self):
        self.put("tests/test_x.py", "import unittest\n\nclass T(unittest.TestCase):\n"
                                    "    def test_x(self):\n        self.fail('no')\n")
        self.assertFalse(updater.tests_pass())
        self.put("tests/test_x.py", "import unittest\n\nclass T(unittest.TestCase):\n"
                                    "    def test_x(self):\n        pass\n")
        self.assertTrue(updater.tests_pass())

    def test_git_pull_without_repo(self):
        self.assertEqual(updater.git_pull(), "no_git")


class RepoRulesTest(unittest.TestCase):
    """저장소 규칙 — 어기면 설치 · 실행이 깨지거나 위험해지는 것들"""

    def scripts(self, ext):
        dirs = (ROOT, os.path.join(ROOT, "scripts"))
        return [os.path.join(d, n) for d in dirs if os.path.isdir(d)
                for n in sorted(os.listdir(d)) if n.endswith(ext)]

    def test_batch_files_are_ascii(self):
        """cmd 는 UTF-8 .bat 의 한글을 읽다가 중간에 멈춤"""
        for p in self.scripts(".bat"):
            with open(p, "rb") as f:
                self.assertTrue(f.read().isascii(), os.path.basename(p))

    def test_paths_not_pasted_into_powershell(self):
        """경로를 PowerShell 명령 글자에 '%VAR%' 로 끼우면 ' 가 든 폴더 이름에서 깨지거나 명령이 섞임"""
        for p in self.scripts(".bat"):
            with open(p, encoding="ascii") as f:
                self.assertIsNone(re.search(r"'%\w+%", f.read()), os.path.basename(p))

    def test_personal_data_ignored(self):
        """개인 일정(data/)은 공개 저장소에 올라가면 안 됨 (git 저장소에서만 확인)"""
        path = os.path.join(ROOT, ".gitignore")
        if not os.path.exists(path):
            self.skipTest("git 저장소가 아님")
        with open(path, encoding="utf-8") as f:
            self.assertIn("data/", f.read().split())


if __name__ == "__main__":
    unittest.main()
