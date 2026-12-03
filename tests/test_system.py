"""Windows 연동 · 업데이트 · 명령줄 · 저장소 규칙 (실제 시작프로그램 폴더는 안 건드림)"""
import io
import os
import re
import sys
import shutil
import subprocess
import unittest
from contextlib import redirect_stdout
from unittest import mock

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


class ExternalProgramTest(TempDataCase):
    """현재 폴더(= 위젯 폴더)에 놓인 같은 이름의 파일이 대신 실행되지 않는지"""
    SKIP_CWD = "NoDefaultCurrentDirectoryInExePath"

    def setUp(self):
        self.tmp = self.make_tmp()
        # 이 변수가 켜진 터미널에서는 문제가 가려지므로 빼고 시험
        self.env = {k: v for k, v in os.environ.items() if k.upper() != self.SKIP_CWD.upper()}

    def test_powershell_is_absolute(self):
        self.assertTrue(os.path.isabs(winapi.POWERSHELL))

    def test_find_exe_ignores_current_folder(self):
        ext = ".exe" if os.name == "nt" else ""
        good = os.path.join(self.tmp, "bin", "tool" + ext)
        write(good, "")
        write(os.path.join(self.tmp, "cwd", "tool" + ext), "")
        os.chmod(good, 0o700)
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(os.path.join(self.tmp, "cwd"))
        with mock.patch.dict(os.environ, self.env, clear=True):
            os.environ["PATH"] = os.pathsep.join(["", ".", "cwd", os.path.dirname(good)])
            self.assertEqual(winapi.find_exe("tool"), good)
            os.environ["PATH"] = os.pathsep.join(["", "."])
            self.assertIsNone(winapi.find_exe("tool"))

    @unittest.skipUnless(os.name == "nt", "Windows 전용")
    def test_batch_files_ignore_current_folder(self):
        marker = os.path.join(self.tmp, "planted.txt")
        for name in ("git", "python", "py"):
            write(os.path.join(self.tmp, name + ".bat"), f'@echo {name}>> "{marker}"\n')
        shutil.copytree(os.path.join(ROOT, "scripts"), os.path.join(self.tmp, "scripts"))
        shutil.copy2(os.path.join(ROOT, "update.bat"), self.tmp)      # git 저장소가 아니라 받기에서 멈춤
        for bat in ("scripts\\find_python.bat", "update.bat"):
            subprocess.run([os.environ["COMSPEC"], "/c", os.path.join(self.tmp, bat)], cwd=self.tmp,
                           env=self.env, stdin=subprocess.DEVNULL, capture_output=True, timeout=60)
        self.assertFalse(os.path.exists(marker), "현재 폴더의 파일이 실행됨")


class UpdaterTest(TempDataCase):
    """코드 묶음(실행 파일 + widget/ 패키지)을 한 덩어리로 검사 · 보관하는지"""

    def setUp(self):
        self.tmp = self.make_tmp()
        self.patch(cfg, "APP_DIR", self.tmp)
        self.patch(cfg, "FALLBACK_DIR", os.path.join(self.tmp, "data", "fallback"))
        self.patch(cfg, "FALLBACK_MODE", False)
        self.patch(cfg, "DATA_DIR", os.path.join(self.tmp, "data"))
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
        self.assertEqual(updater.git_pull(), ("no_git", None))


@unittest.skipUnless(winapi.find_exe("git"), "git 없음")
class CheckedPullTest(TempDataCase):
    """새 버전은 검사를 통과해야만 설치 폴더에 반영되는지 (임시 저장소로 실제 git 실행)"""
    OK = "import unittest\n\n\nclass T(unittest.TestCase):\n    def test_x(self):\n        pass\n"
    FAIL = OK.replace("pass", "self.fail()")

    def setUp(self):
        tmp = self.make_tmp()
        self.dev, self.app = os.path.join(tmp, "dev"), os.path.join(tmp, "app")
        self.git(tmp, "init", "-q", "--bare", "-b", "main", "remote")
        self.git(tmp, "init", "-q", "-b", "main", "dev")
        self.git(self.dev, "remote", "add", "origin", "../remote")
        self.release({".gitattributes": "* text=auto eol=lf\n", "schedule_widget.pyw": "x = 1\n",
                      "widget/app.py": "x = 1\n", "tests/test_x.py": self.OK})
        self.git(tmp, "clone", "-q", "remote", "app")
        self.patch(cfg, "APP_DIR", self.app)
        self.patch(cfg, "DATA_DIR", os.path.join(tmp, "data"))
        self.patch(cfg, "LOG_FILE", os.path.join(tmp, "data", "error.log"))
        self.running = updater.code_signature()

    def git(self, cwd, *args):
        env = dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
        subprocess.run([winapi.find_exe("git"), "-c", "user.name=t", "-c", "user.email=t@example.com",
                        *args], cwd=cwd, env=env, check=True, capture_output=True, timeout=60)

    def release(self, files):
        """개발 폴더에서 고쳐 GitHub(임시 저장소)에 올림"""
        for rel, text in files.items():
            write(os.path.join(self.dev, *rel.split("/")), text)
        self.git(self.dev, "add", "-A")
        self.git(self.dev, "commit", "-qm", "x")
        self.git(self.dev, "push", "-q", "-u", "origin", "main")

    def edit_installed(self, text):
        write(os.path.join(self.app, "widget", "app.py"), text)

    def installed(self):
        with open(os.path.join(self.app, "widget", "app.py"), encoding="utf-8") as f:
            return f.read()

    def test_nothing_new(self):
        self.assertEqual(updater.update(self.running), ("none", False, True))

    def test_good_version_applied_and_checked_once(self):
        self.release({"widget/app.py": "x = 2\n"})
        roots, real = [], updater.tests_pass
        self.patch(updater, "tests_pass", lambda root=None: roots.append(root) or real(root))
        self.assertEqual(updater.update(self.running), ("pulled", True, True))
        self.assertEqual(self.installed(), "x = 2\n")
        self.assertEqual(len(roots), 1)
        self.assertNotIn(roots[0], (None, self.app))                # 설치 폴더가 아닌 곳에서 검사
        self.assertFalse(os.path.exists(roots[0]))                  # 검사용 폴더는 지움

    def test_failing_version_never_reaches_install_folder(self):
        for bad in ({"widget/app.py": "x = (\n"},
                    {"widget/app.py": "x = 3\n", "tests/test_x.py": self.FAIL}):
            self.release(bad)
            self.assertEqual(updater.update(self.running), ("rejected", False, True))
            self.assertEqual(self.installed(), "x = 1\n")
        self.release({"widget/app.py": "x = 4\n", "tests/test_x.py": self.OK})    # 고친 버전은 받음
        self.assertEqual(updater.update(self.running), ("pulled", True, True))
        self.assertEqual(self.installed(), "x = 4\n")

    def test_local_edit_is_kept(self):
        self.release({"widget/app.py": "x = 2\n"})
        self.edit_installed("x = 99\n")
        self.assertEqual(updater.update(updater.code_signature()), ("conflict", False, True))
        self.assertEqual(self.installed(), "x = 99\n")

    def test_local_edit_mixed_with_new_version_is_checked_again(self):
        self.release({"widget/new.py": "y = 1\n"})
        self.edit_installed("x = (\n")
        self.assertEqual(updater.update(self.running), ("pulled", True, False))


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

    def test_batch_files_skip_current_folder_before_running_programs(self):
        """cmd 는 git · python 을 현재 폴더에서 먼저 찾음 → 실행 전에 그 동작을 꺼야 함"""
        for p in self.scripts(".bat"):
            with open(p, encoding="ascii") as f:
                lines = [x.strip() for x in f if not x.strip().upper().startswith(("REM", "ECHO"))]
            off = next((i for i, x in enumerate(lines) if "NoDefaultCurrentDirectoryInExePath=1" in x), None)
            run = next((i for i, x in enumerate(lines) if re.search(r"(^|['&(]\s*)(git|python|py|where) ", x)), None)
            if run is not None:
                self.assertTrue(off is not None and off < run, os.path.basename(p))

    def test_personal_data_ignored(self):
        """개인 일정(data/)은 공개 저장소에 올라가면 안 됨 (git 저장소에서만 확인)"""
        path = os.path.join(ROOT, ".gitignore")
        if not os.path.exists(path):
            self.skipTest("git 저장소가 아님")
        with open(path, encoding="utf-8") as f:
            self.assertIn("data/", f.read().split())


if __name__ == "__main__":
    unittest.main()
