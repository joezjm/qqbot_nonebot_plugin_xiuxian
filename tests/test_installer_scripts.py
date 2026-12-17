from __future__ import annotations

import os
import re
import shlex
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"


class LinuxMySQLInstallTests(unittest.TestCase):
    def _env(self, **values: str) -> dict[str, str]:
        env = {key: value for key, value in os.environ.items()
               if not key.startswith("XIUXIAN_") and key not in {"BASH_ENV", "MYSQL_PWD"}}
        env.update(values)
        return env

    def _shell(self, command: str, **values: str) -> subprocess.CompletedProcess[str]:
        script = shlex.quote(str(SCRIPTS / "install_linux.sh"))
        # An absolute path: some cases restrict PATH to hide installed tools.
        return subprocess.run(
            [shutil.which("bash") or "bash", "-c", f"source {script}; {command}"], cwd=ROOT,
            env=self._env(XIUXIAN_LINUX_INSTALLER_LIBRARY_ONLY="1", **values),
            capture_output=True, text=True, timeout=10,
        )

    def _mock_client(self, directory: Path) -> dict[str, str]:
        shell_env = directory / "bash_env"
        shell_env.write_text(
            'uv() { :; }\n'
            'flock() { shift 3; "$@"; }\n'
            'mysql() { cp -- "${1#--defaults-extra-file=}" "$CAPTURE_CNF"; '
            'printf "模拟连接中止\\n" >&2; return 1; }\n', encoding="utf-8",
        )
        return self._env(BASH_ENV=str(shell_env), TMPDIR=str(directory),
                         CAPTURE_CNF=str(directory / "captured.cnf"))

    def test_complete_config_preserves_password_and_permissions(self) -> None:
        with tempfile.TemporaryDirectory(dir=ROOT) as directory:
            private = Path(directory)
            temporary = private / "temporary.cnf"
            temporary.touch()
            target = private / "config dir" / "mysql.cnf"
            # Characters that need no quoting: the stored password must come out
            # byte for byte, because mysql-connector keeps it exactly as written.
            password = "Passw0rd!中文%&*+=:?<>~,./|()[]{}^_@"
            result = self._shell(
                'user=cloud_user; socket=""; mysql_host=db.example.test; mysql_port=3307; '
                'write_mysql_client_config "$TEMP_CNF"; '
                'save_mysql_client_config "$TEMP_CNF" "$TARGET_CNF"',
                TEMP_CNF=str(temporary), TARGET_CNF=str(target),
                XIUXIAN_INSTALL_PASSWORD=password,
            )
            self.assertEqual(0, result.returncode, result.stderr)
            self.assertEqual(
                '[client]\nuser="cloud_user"\npassword=' + password +
                '\nhost="db.example.test"\nport="3307"\n', target.read_text(),
            )
            self.assertEqual(0o600, target.stat().st_mode & 0o777)
            self.assertEqual(0o700, target.parent.stat().st_mode & 0o777)
            self.assertNotIn(password, result.stdout + result.stderr)

    def test_empty_password_and_socket_config(self) -> None:
        with tempfile.TemporaryDirectory(dir=ROOT) as directory:
            config = Path(directory) / "temporary.cnf"
            config.touch()
            result = self._shell(
                'user=root; socket=/tmp/example.sock; mysql_host=""; mysql_port=3306; '
                'write_mysql_client_config "$TEMP_CNF"', TEMP_CNF=str(config),
            )
            self.assertEqual(0, result.returncode, result.stderr)
            self.assertEqual('[client]\nuser="root"\npassword=\nsocket="/tmp/example.sock"\n',
                             config.read_text())

    def test_existing_file_and_symlink_are_not_overwritten(self) -> None:
        with tempfile.TemporaryDirectory(dir=ROOT) as directory:
            private = Path(directory)
            source, existing, link = (private / name for name in ("source", "existing", "link"))
            source.write_text("new")
            existing.write_text("keep")
            link.symlink_to(existing)
            for target in (existing, link):
                result = self._shell('save_mysql_client_config "$SOURCE" "$TARGET"',
                                     SOURCE=str(source), TARGET=str(target))
                self.assertNotEqual(0, result.returncode)
                self.assertIn("不会覆盖", result.stderr)
                self.assertEqual("keep", existing.read_text())

    def test_password_newlines_are_rejected_before_write(self) -> None:
        with tempfile.TemporaryDirectory(dir=ROOT) as directory:
            config = Path(directory) / "temporary.cnf"
            config.write_text("keep")
            result = self._shell(
                'user=root; socket=""; mysql_host=db.example.test; mysql_port=3306; '
                'write_mysql_client_config "$TEMP_CNF"', TEMP_CNF=str(config),
                XIUXIAN_INSTALL_PASSWORD="invalid\npassword",
            )
            self.assertNotEqual(0, result.returncode)
            self.assertIn("无法保存到配置文件", result.stderr)
            self.assertNotIn("invalid", result.stderr)
            self.assertEqual("keep", config.read_text())

    def test_passwords_an_option_file_cannot_hold_are_rejected(self) -> None:
        # mysql-connector never strips quotes from the password, and an option file
        # treats #, ; and surrounding whitespace as comments or padding. The mysql
        # CLI accepted all of these quoted; the plugin then failed to log in.
        unsafe = (
            " leading-space", "trailing-space ", "#starts-with-hash", ";starts-with-semicolon",
            "has # inside", "has ; inside", "quote\"inside", "back\\slash", "line\nbreak",
        )
        for password in unsafe:
            with self.subTest(password=password), tempfile.TemporaryDirectory(dir=ROOT) as directory:
                config = Path(directory) / "temporary.cnf"
                config.write_text("keep")
                result = self._shell(
                    'user=root; socket=""; mysql_host=db.example.test; mysql_port=3306; '
                    'write_mysql_client_config "$TEMP_CNF"', TEMP_CNF=str(config),
                    XIUXIAN_INSTALL_PASSWORD=password,
                )
                self.assertNotEqual(0, result.returncode)
                self.assertIn("无法保存到配置文件", result.stderr)
                self.assertIn("请修改数据库密码", result.stderr)
                self.assertNotIn(password.strip(), result.stderr)
                self.assertEqual("keep", config.read_text())

    def test_noninteractive_parameters_use_mock_client_and_clean_temporary_file(self) -> None:
        target = ROOT / "bin"
        if target.exists() or target.is_symlink():
            self.skipTest("installer target already exists")
        with tempfile.TemporaryDirectory(dir=ROOT) as directory:
            private = Path(directory)
            env = self._mock_client(private)
            env["XIUXIAN_MYSQL_INSTALL_PASSWORD"] = "not-a-real-password"
            result = subprocess.run(
                ["bash", str(SCRIPTS / "install_linux.sh"), "--non-interactive",
                 "--mysql-host", "db.example.test", "--mysql-port", "3307",
                 "--mysql-user", "cloud_user", "--mysql-config-file", str(private / "saved.cnf")],
                cwd=ROOT, env=env, capture_output=True, text=True, timeout=10,
            )
            self.assertNotEqual(0, result.returncode)
            self.assertIn("模拟连接中止", result.stderr)
            self.assertNotIn("首次安装：", result.stdout)
            self.assertNotIn("not-a-real-password", result.stdout + result.stderr)
            captured = (private / "captured.cnf").read_text()
            self.assertIn('host="db.example.test"', captured)
            self.assertIn('port="3307"', captured)
            self.assertIn("password=not-a-real-password", captured)
            self.assertEqual([], list(private.glob("tmp.*")))
            self.assertFalse((private / "saved.cnf").exists())
        self.assertFalse(target.exists())

    @unittest.skipUnless(sys.platform.startswith("linux"), "requires Linux pseudo-terminal")
    def test_default_terminal_install_prompts_once_and_hides_password(self) -> None:
        import pty
        import select

        target = ROOT / "bin"
        if target.exists() or target.is_symlink():
            self.skipTest("installer target already exists")
        with tempfile.TemporaryDirectory(dir=ROOT) as directory:
            private = Path(directory)
            master, slave = pty.openpty()
            process = subprocess.Popen(
                ["bash", str(SCRIPTS / "install_linux.sh")], cwd=ROOT,
                env=self._mock_client(private), stdin=slave, stdout=slave, stderr=slave,
            )
            os.close(slave)
            output = b""
            try:
                prompts = [
                    ("云 MySQL 地址", "db.example.test"),
                    ("MySQL 端口", ""), ("MySQL 用户名", "cloud_user"),
                    ("MySQL 密码（", "hidden-test-password"),
                    ("再次输入 MySQL 密码", "hidden-test-password"),
                    ("MySQL 配置保存文件", str(private / "saved.cnf")),
                ]
                offset = 0
                for prompt, answer in prompts:
                    deadline = time.monotonic() + 10
                    marker = prompt.encode()
                    while marker not in output[offset:]:
                        self.assertLess(time.monotonic(), deadline, output.decode(errors="replace"))
                        readable, _, _ = select.select([master], [], [], 0.1)
                        if readable:
                            output += os.read(master, 4096)
                    offset = len(output)
                    os.write(master, (answer + "\n").encode())
                while process.poll() is None:
                    readable, _, _ = select.select([master], [], [], 0.1)
                    if readable:
                        try:
                            output += os.read(master, 4096)
                        except OSError:
                            break
                    self.assertLess(time.monotonic(), deadline + 10)
                process.wait(timeout=5)
                self.assertNotEqual(0, process.returncode)
                text = output.decode(errors="replace")
                self.assertEqual(1, text.count("首次安装："))
                self.assertNotIn("hidden-test-password", text)
                self.assertIn("password=hidden-test-password", (private / "captured.cnf").read_text())
                self.assertEqual([], list(private.glob("tmp.*")))
            finally:
                if process.poll() is None:
                    process.kill()
                process.wait(timeout=5)
                os.close(master)
        self.assertFalse(target.exists())

    def _isolated_env(self, private: Path, extra_tools: tuple[str, ...] = ()) -> dict[str, str]:
        # Only whitelisted tools are reachable, so a tool installed on this machine
        # can never satisfy the check and nothing real gets installed.
        tools = private / "tools"
        tools.mkdir()
        required = ("python3", "git", "curl", "sh", "mktemp", "rm", "mkdir", "chmod", "uname",
                    "dirname", "basename", "timeout", *extra_tools)
        missing = sorted(name for name in required if shutil.which(name) is None)
        if missing:
            # e.g. macOS has no `timeout`; the installer targets Linux hosts.
            self.skipTest(f"tools missing on this machine: {', '.join(missing)}")
        for name in required:
            os.symlink(shutil.which(name), tools / name)
        # Optional stand-ins for tools this machine may not have.
        for name in extra_tools:
            os.symlink(shutil.which("sh"), tools / name)
        home = private / "home"
        home.mkdir()
        return self._env(PATH=str(tools), HOME=str(home), TMPDIR=str(private),
                         PM_LOG=str(private / "packages.log"), TMP_LOG=str(private / "tmp.log"))

    def test_dependencies_present_installs_nothing(self) -> None:
        with tempfile.TemporaryDirectory(dir=ROOT) as directory:
            private = Path(directory)
            env = self._isolated_env(private, ("mysql", "uv"))
            env["PM_LOG"] = str(private / "packages.log")
            env["DONE"] = str(private / "finished")
            result = self._shell('dnf() { : > "$PM_LOG"; }; ensure_install_dependencies && : > "$DONE"', **env)
            self.assertEqual(0, result.returncode, result.stderr)
            # It ran to the end without ever calling the package manager.
            self.assertTrue((private / "finished").exists())
            self.assertFalse((private / "packages.log").exists())

    def test_missing_tools_are_installed_automatically(self) -> None:
        with tempfile.TemporaryDirectory(dir=ROOT) as directory:
            private = Path(directory)
            installer = private / "uv-installer.sh"
            installer.write_text(
                '#!/bin/sh\nmkdir -p "$HOME/.local/bin"\n'
                'printf "#!/bin/sh\\n" > "$HOME/.local/bin/uv"\nchmod 700 "$HOME/.local/bin/uv"\n',
                encoding="utf-8",
            )
            env = self._isolated_env(private)
            env["XIUXIAN_UV_INSTALLER_URL"] = installer.as_uri()
            result = self._shell(
                'sudo() { "$@"; }\n'
                'dnf() { printf "%s\\n" "$@" >> "$PM_LOG"; eval "${!#}() { :; }"; }\n'
                'ensure_install_dependencies',
                **env,
            )
            self.assertEqual(0, result.returncode, result.stderr)
            self.assertIn("mysql", result.stdout + result.stderr)
            self.assertIn("uv", result.stdout + result.stderr)
            self.assertEqual(["install", "-y", "mysql"],
                             (private / "packages.log").read_text().splitlines())
            self.assertTrue((private / "home/.local/bin/uv").exists())
            self.assertEqual([], [name for name in os.listdir(private) if name.startswith("tmp.")])

    def test_failed_or_disabled_auto_install_stops_before_any_download_of_the_bot(self) -> None:
        with tempfile.TemporaryDirectory(dir=ROOT) as directory:
            private = Path(directory)
            env = self._isolated_env(private)
            # uv itself installs fine here, so each failure below is caused by the
            # package manager step, which is the step under test.
            (private / "uv-installer.sh").write_text(
                '#!/bin/sh\nmkdir -p "$HOME/.local/bin"\nprintf "#!/bin/sh\\n" > "$HOME/.local/bin/uv"\n',
                encoding="utf-8",
            )
            env["XIUXIAN_UV_INSTALLER_URL"] = (private / "uv-installer.sh").as_uri()
            disabled = self._shell(
                'dnf() { printf "%s\\n" "$@" >> "$PM_LOG"; }; install_deps=0; ensure_install_dependencies',
                **env,
            )
            self.assertNotEqual(0, disabled.returncode)
            self.assertIn("--no-install-deps", disabled.stderr)
            self.assertFalse((private / "packages.log").exists())

            broken = self._shell(
                'sudo() { "$@"; }; dnf() { return 7; }; ensure_install_dependencies', **env,
            )
            self.assertNotEqual(0, broken.returncode)
            self.assertIn("系统依赖安装失败", broken.stderr)

            still_missing = self._shell(
                'sudo() { "$@"; }; dnf() { :; }; ensure_install_dependencies', **env,
            )
            self.assertNotEqual(0, still_missing.returncode)
            self.assertIn("自动安装后仍缺少", still_missing.stderr)

    def test_uv_falls_back_to_pip_when_official_installer_does_not_deliver(self) -> None:
        # Seen on a real server: the official script itself downloads fine, but the
        # binary it fetches from GitHub trickles, so the first attempt must give up.
        with tempfile.TemporaryDirectory(dir=ROOT) as directory:
            private = Path(directory)
            pip_log = private / "pip.log"
            env = self._isolated_env(private)
            env["PIP_LOG"] = str(pip_log)
            # python3 is a stand-in that records pip calls and "installs" uv.
            (private / "tools/python3").unlink()
            (private / "tools/python3").write_text(
                '#!/bin/sh\nprintf "%s\\n" "$@" >> "$PIP_LOG"\n'
                'case " $* " in *" pip install "*) mkdir -p "$HOME/.local/bin"\n'
                'printf "#!/bin/sh\\n" > "$HOME/.local/bin/uv"\nchmod 700 "$HOME/.local/bin/uv"\n'
                'esac\n', encoding="utf-8",
            )
            os.chmod(private / "tools/python3", 0o700)
            for outcome, script in (("fails", "exit 1\n"), ("succeeds without a binary", "exit 0\n")):
                with self.subTest(outcome):
                    for path in (private / "home/.local/bin").glob("*"):
                        path.unlink()
                    pip_log.write_text("")
                    installer = private / "uv-installer.sh"
                    installer.write_text("#!/bin/sh\n" + script, encoding="utf-8")
                    env["XIUXIAN_UV_INSTALLER_URL"] = installer.as_uri()
                    result = self._shell(
                        'sudo() { "$@"; }\n'
                        'dnf() { eval "${!#}() { :; }"; }\n'
                        'install_deps=1; ensure_install_dependencies', **env)
                    self.assertEqual(0, result.returncode, result.stderr)
                    self.assertIn("改用 pip 安装 uv", result.stdout + result.stderr)
                    self.assertTrue((private / "home/.local/bin/uv").exists())
                    arguments = pip_log.read_text().splitlines()
                    self.assertIn("--user", arguments)
                    self.assertEqual(["--index-url", "https://pypi.tuna.tsinghua.edu.cn/simple", "uv"],
                                     arguments[-3:])
                    self.assertEqual([], [name for name in os.listdir(private) if name.startswith("tmp.")])

    @unittest.skipUnless(sys.platform.startswith("linux"), "requires Linux pseudo-terminal")
    def test_interactive_install_installs_missing_tools_before_asking(self) -> None:
        # The reported failure: a terminal install with no uv stopped right after the
        # questions, instead of installing it first.
        import pty
        import select

        target = ROOT / "bin"
        if target.exists() or target.is_symlink():
            self.skipTest("installer target already exists")
        with tempfile.TemporaryDirectory(dir=ROOT) as directory:
            private = Path(directory)
            env = self._isolated_env(private)
            (private / "uv-installer.sh").write_text(
                '#!/bin/sh\nmkdir -p "$HOME/.local/bin"\n'
                'printf "#!/bin/sh\\necho fake-uv >&2\\nexit 1\\n" > "$HOME/.local/bin/uv"\n'
                'chmod 700 "$HOME/.local/bin/uv"\n',
                encoding="utf-8",
            )
            env["XIUXIAN_UV_INSTALLER_URL"] = (private / "uv-installer.sh").as_uri()
            # Every package "installed" is a stand-in; the client one always fails the connection check.
            env["BASH_ENV"] = str(private / "bash_env")
            (private / "bash_env").write_text(
                'sudo() { "$@"; }\n'
                'flock() { shift 3; "$@"; }\n'
                'dnf() { printf "%s\\n" "$@" >> "$REPO_PACKAGES_LOG"; '
                'eval "${!#}() { echo simulated-client >&2; return 1; }"; }\n',
                encoding="utf-8",
            )
            env["REPO_PACKAGES_LOG"] = str(private / "packages.log")
            master, slave = pty.openpty()
            # The lock re-entry runs a fresh bash; BASH_ENV gives it the same stand-ins.
            process = subprocess.Popen(
                [shutil.which("bash"), str(SCRIPTS / "install_linux.sh")],
                cwd=ROOT, env=env, stdin=slave, stdout=slave, stderr=slave,
            )
            os.close(slave)
            output = b""
            try:
                deadline = time.monotonic() + 15
                while process.poll() is None and "首次安装：".encode() not in output:
                    self.assertLess(time.monotonic(), deadline, output.decode(errors="replace"))
                    readable, _, _ = select.select([master], [], [], 0.1)
                    if readable:
                        try:
                            output += os.read(master, 4096)
                        except OSError:
                            break
            finally:
                if process.poll() is None:
                    process.kill()
                process.wait(timeout=5)
                os.close(master)
            text = output.decode(errors="replace")
            self.assertIn("首次安装：", text)  # it got as far as the questions
            self.assertLess(text.index("开始自动安装"), text.index("首次安装："))
            self.assertLess(text.index("安装 uv"), text.index("首次安装："))
            self.assertNotIn("缺少 uv", text)
            self.assertTrue((private / "home/.local/bin/uv").exists())
            self.assertFalse(target.exists())

    def test_mysql_version_gate_opens_only_explicitly(self) -> None:
        # (version, --allow-older-mysql) -> expected exit status
        cases = {
            ("8.0.36", "0"): 0, ("8.0.46", "0"): 0, ("9.1.0", "0"): 0,
            # The real cloud engine that was reported as too old.
            ("8.0.30-cynos-3.1.19.002", "0"): 1, ("5.7.44", "0"): 1,
            ("8.0.30-cynos-3.1.19.002", "1"): 0, ("8.0.16", "1"): 0,
            # CHECK constraints are not enforced below 8.0.16: never allowed.
            ("8.0.15", "1"): 1, ("8.0.9", "1"): 1, ("5.7.44", "1"): 1,
        }
        for (version, allow), status in cases.items():
            with self.subTest(version=version, allow=allow):
                result = self._shell(f'allow_older_mysql={allow}; require_mysql_version "{version}"')
                self.assertEqual(status, result.returncode, result.stderr)
        refused = self._shell('allow_older_mysql=0; require_mysql_version "8.0.30-cynos-3.1.19.002"')
        self.assertIn("--allow-older-mysql", refused.stderr)
        self.assertIn("8.0.30-cynos-3.1.19.002", refused.stderr)
        too_old = self._shell('allow_older_mysql=1; require_mysql_version "8.0.9"')
        self.assertIn("至少 MySQL 8.0.16", too_old.stderr)
        accepted = self._shell('allow_older_mysql=1; require_mysql_version "8.0.30-cynos-3.1.19.002"')
        self.assertEqual(0, accepted.returncode, accepted.stderr)
        self.assertIn("没有在这个版本上验证过", accepted.stderr)

    def test_allow_older_mysql_flag_is_accepted_on_a_real_invocation(self) -> None:
        target = ROOT / "bin"
        if target.exists() or target.is_symlink():
            self.skipTest("installer target already exists")
        with tempfile.TemporaryDirectory(dir=ROOT) as directory:
            private = Path(directory)
            env = self._mock_client(private)
            env["XIUXIAN_MYSQL_INSTALL_PASSWORD"] = "not-a-real-password"
            result = subprocess.run(
                [shutil.which("bash"), str(SCRIPTS / "install_linux.sh"), "--non-interactive",
                 "--allow-older-mysql", "--mysql-host", "db.example.test", "--mysql-port", "3307",
                 "--mysql-user", "cloud_user", "--mysql-config-file", str(private / "saved.cnf")],
                cwd=ROOT, env=env, capture_output=True, text=True, timeout=10,
            )
            # The option is parsed; the mocked client stops it at the connection check.
            self.assertNotEqual(0, result.returncode)
            self.assertIn("模拟连接中止", result.stderr)
            self.assertNotIn("未知选项", result.stderr + result.stdout)
            self.assertFalse((private / "saved.cnf").exists())
        self.assertFalse(target.exists())

    def test_allow_older_mysql_survives_the_lock_re_entry(self) -> None:
        # The reported failure: the option was accepted, then dropped when the script
        # re-ran itself under the install lock, so the version gate refused again.
        target = ROOT / "bin"
        if target.exists() or target.is_symlink():
            self.skipTest("installer target already exists")
        with tempfile.TemporaryDirectory(dir=ROOT) as directory:
            private = Path(directory)
            shell_env = private / "version_env"
            # A client for an 8.0.30 engine that answers the version query only.
            shell_env.write_text(
                'uv() { :; }\n'
                'flock() { shift 3; "$@"; }\n'
                'mysql() { case "$*" in\n'
                '  *"SELECT @@version"*) cp -- "${1#--defaults-extra-file=}" "$CAPTURE_CNF"; '
                'printf "8.0.30-cynos-3.1.19.002\\t/data\\t1\\n" ;;\n'
                '  *) echo simulated-stop >&2; return 1 ;;\n'
                'esac; }\n',
                encoding="utf-8",
            )
            common = [shutil.which("bash"), str(SCRIPTS / "install_linux.sh"), "--non-interactive",
                      "--mysql-host", "db.example.test", "--mysql-port", "3307",
                      "--mysql-user", "cloud_user", "--mysql-config-file", str(private / "saved.cnf")]
            env = dict(self._mock_client(private), BASH_ENV=str(shell_env))
            without = subprocess.run(common, cwd=ROOT, env=env, capture_output=True,
                                     text=True, timeout=10)
            self.assertNotEqual(0, without.returncode)
            self.assertIn("要求 MySQL 8.0.36+", without.stderr)
            self.assertIn("8.0.30-cynos", without.stderr)

            with_flag = subprocess.run(common + ["--allow-older-mysql"], cwd=ROOT, env=env,
                                       capture_output=True, text=True, timeout=10)
            self.assertNotEqual(0, with_flag.returncode)
            self.assertNotIn("要求 MySQL 8.0.36+", with_flag.stderr + with_flag.stdout)
            self.assertIn("低于已验证的版本", with_flag.stderr + with_flag.stdout)
            self.assertIn("simulated-stop", with_flag.stderr)
            self.assertEqual([], list(private.glob("tmp.*")))
            self.assertFalse((private / "saved.cnf").exists())
        self.assertFalse(target.exists())

    def test_help_and_no_terminal_do_not_install(self) -> None:
        result = subprocess.run(["bash", str(SCRIPTS / "install_linux.sh"), "--help"],
                                cwd=ROOT, capture_output=True, text=True, timeout=10)
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertIn("--mysql-config-file PATH", result.stdout)
        # Isolated tools: this machine may lack the real ones, and the test must
        # never trigger a real download. An existing deployment stops the script first.
        target = ROOT / "bin"
        if target.exists() or target.is_symlink():
            self.skipTest("installer target already exists")
        with tempfile.TemporaryDirectory(dir=ROOT) as directory:
            private = Path(directory)
            result = subprocess.run(
                [shutil.which("bash"), str(SCRIPTS / "install_linux.sh"), "--interactive"],
                cwd=ROOT, env=self._isolated_env(private, ("mysql", "uv")), input="",
                capture_output=True, text=True, timeout=10,
            )
        self.assertNotEqual(0, result.returncode)
        self.assertIn("交互安装需要终端", result.stderr)


class InstallerScriptTests(unittest.TestCase):
    def test_shell_scripts_are_valid_bash(self) -> None:
        for name in ("install.sh", "install_macos.sh", "install_linux.sh"):
            subprocess.run(
                ["bash", "-n", str(SCRIPTS / name)],
                check=True,
                cwd=ROOT,
            )

    def test_background_bot_does_not_keep_the_install_lock_held(self) -> None:
        # The Bot and its watchdog outlive an install/update, which holds the
        # validation lock while it starts them; descriptors inherited from the
        # launcher kept that lock held for as long as the Bot ran.
        # The launcher and the lock helpers live in the file both installers share;
        # each installer only has to call them.
        common = (SCRIPTS / "install_common.sh").read_text(encoding="utf-8")
        text = common
        close = text.index("close_inherited_fds\n    nohup ./venv/bin/python ./bot.py")
        watchdog = text.index("(close_inherited_fds\n   nohup bash \"$local_dir/start.sh\" __watch")
        self.assertLess(close, watchdog)
        self.assertIn("[[ $fd =~ ^[0-9]+$ ]] && (( fd > 2 ))", text)
        self.assertIn("安装互斥锁正被其他安装、更新或测试进程占用", text)
        # A Bot started by an older launcher keeps the lock held; with --restart it is
        # stopped before the lock is taken, but only when it is the sole kind of holder.
        release = text.index("release_lock_held_by_bot() {")
        stop = text.index("bash \"${bin_dir}/start.sh\" stop", release)
        for guard in ('[[ \" $* \" == *\" --restart \"* ]]', '[[ ${cwd} == "${bin_dir}" ]] || return 0', '*) return 0 ;;'):
            self.assertLess(release, text.index(guard, release), guard)
            self.assertLess(text.index(guard, release), stop, guard)
        for name in ("install_linux.sh", "install_macos.sh"):
            installer = (SCRIPTS / name).read_text(encoding="utf-8")
            self.assertNotIn("nohup ./venv/bin/python ./bot.py", installer)
            self.assertIn('source "$(dirname "${BASH_SOURCE[0]}")/install_common.sh"', installer)
            self.assertLess(installer.index("release_lock_held_by_bot \"$@\""), installer.index("update --locked"))

    def test_shipped_start_script_closes_inherited_descriptors_too(self) -> None:
        shipped = ROOT / "bin" / "start.sh"
        if not shipped.exists():
            self.skipTest("bin/ is not installed on this machine")
        text = shipped.read_text(encoding="utf-8")
        self.assertLess(text.index("close_inherited_fds\n    nohup ./venv/bin/python ./bot.py"), text.index("(close_inherited_fds\n   nohup bash"))
        installer = SCRIPTS / "install_macos.sh"
        target = ROOT / "bin"
        existed = target.exists() or target.is_symlink()
        help_result = subprocess.run(
            ["bash", str(installer), "--help"], cwd=ROOT,
            capture_output=True, text=True, check=True,
        )
        self.assertIn("用法: bash scripts/install_macos.sh [选项]", help_result.stdout)
        self.assertIn("--mysql-datadir PATH", help_result.stdout)
        self.assertIn("--mysql-option-file PATH", help_result.stdout)
        self.assertIn("以 root 账号连接", help_result.stdout)
        invalid = subprocess.run(
            ["bash", str(installer), "--mysql-socket", "/missing/mysql.sock",
             "--mysql-user", "bad-user", "--mysql-datadir", "/missing/data"],
            cwd=ROOT, capture_output=True, text=True,
        )
        self.assertNotEqual(0, invalid.returncode)
        self.assertIn("用户名仅支持", invalid.stderr)
        self.assertEqual(existed, target.exists() or target.is_symlink())

    def test_macos_installer_detects_local_mysql_without_reusing_data(self) -> None:
        # The installer's own text plus the update path it shares with install_linux.sh.
        source = (SCRIPTS / "install_macos.sh").read_text(encoding="utf-8") + (SCRIPTS / "install_common.sh").read_text(encoding="utf-8")
        self.assertIn("socket='' user=root expected_datadir=''", source)
        self.assertIn('socket=$(mysql_config --socket)', source)
        self.assertIn('[[ ! -e $local_dir && ! -L $local_dir ]]', source)
        self.assertIn('[[ -z $expected_datadir || $actual_datadir == "$expected_datadir" ]]', source)
        self.assertIn('[[ $lower_case_tables == 1 || $lower_case_tables == 2 ]]', source)
        self.assertIn('[[ $existing_tables == 0 ]]', source)
        self.assertIn('[[ $latest == "$existing" ]]', source)
        self.assertIn('[[ $latest_tables == 0 ]]', source)
        # macOS stat %Lp omits the sticky bit; the installer must read %Mp for it.
        self.assertIn('special_mode=$(stat -f %Mp "$socket_dir")', source)
        self.assertIn('(( (8#$special_mode & 1) != 0 ))', source)
        # Runtime must match docker/entrypoint.sh: select dev env and the HTTP-capable driver.
        self.assertIn("printf 'ENVIRONMENT=dev\\nDRIVER=~fastapi+~httpx+~websockets+~aiohttp\\n'", source)
        self.assertIn('chmod 600 "$local_dir/.env" "$local_dir/.env.dev"', source)
        self.assertIn("requirements.lock\" nonebot-adapter-onebot websockets", source)
        # Fixed upgrade path for an existing bin/ deployment.
        self.assertIn("if [[ ${1:-} == update ]]; then", source)
        # --restart: stop -> update -> start, all inside the validation lock. The Bot is
        # started afterwards whether or not it was running. Shared by both installers.
        common = (SCRIPTS / "install_common.sh").read_text(encoding="utf-8")
        for name in ("install_macos.sh", "install_linux.sh"):
            text = common + (SCRIPTS / name).read_text(encoding="utf-8")
            self.assertIn("--restart) restart=1 ;;", text)
            self.assertIn('bash "$local_dir/start.sh" stop || fail', text)
            self.assertNotIn("was_running", text)
            self.assertIn('bash "$local_dir/start.sh" || fail', text)
            self.assertIn("update --restart 一键停止、更新、重启", text)
        self.assertIn("run_update \"$@\"", source)
        # After updating, the script must not fall through into the install option parser.
        self.assertIn("run_update \"$@\"\n  # Do not fall through into the install option parser with the update's own flags.\n  exit $?", source)
        self.assertIn("with_validation_lock update --locked \"$@\"", source)
        self.assertIn("backup-update-$stamp", source)
        # Update copies only files whose bytes differ and verifies every tracked file
        # byte for byte in one pass (same guarantee as the former cmp loop).
        self.assertIn("if dst.is_file() and src.read_bytes() == dst.read_bytes():", source)
        self.assertIn('if not dst.is_file() or src.read_bytes() != dst.read_bytes():', source)
        self.assertIn('> "$dest/mismatched.txt" <<\'PY\'', source)
        self.assertIn('(( mismatch == 0 )) || fail "有 $mismatch 个文件同步后与源码不一致', source)
        self.assertNotIn('cmp -s "$source_root/$sub" "$target_root/$sub"', source)
        # The update backup holds only what Git cannot: configuration, data and the
        # deployment's commit. Source code is not copied any more.
        # The update path is shared with install_linux.sh, which also backs up its client config.
        self.assertIn("local -a config_files=(.env .env.dev runtime.env mysql-client.cnf)", source)
        self.assertIn("> \"$dest/deployment.txt\"", source)
        self.assertIn("rev-parse HEAD", source)
        self.assertNotIn('"$dest/src-plugins"', source)
        # MySQL data is backed up on request, the same way install_linux.sh does it.
        self.assertIn("--mysql-backup[=DIR]", source)
        self.assertIn("mysqldump", source)
        # quotepath=off keeps non-ASCII resource paths real instead of octal-escaped.
        self.assertIn("git -C \"$repo\" -c core.quotepath=off ls-files -- nonebot_plugin_xiuxian_2 > \"$dest/tracked.txt\"", source)
        self.assertIn("m nonebot_plugin_xiuxian_2 migrate --data-dir \"$XIUXIAN_DATA_DIR\" --dry-run", source)
        # After success only the three newest update backups are kept; nothing else matches.
        self.assertIn("if ((${#backups[@]} > 3)); then", source)
        self.assertIn("for entry in \"${backups[@]:3}\"; do", source)
        self.assertIn("^backup-update-[0-9]{8}-[0-9]{6}$", source)
        self.assertIn("find \"$local_dir\" -maxdepth 1 -type d -name 'backup-update-*' | sort -r", source)
        self.assertIn('if [[ -n $existing ]]; then', source)
        # Core runtime objects the schema step owns on MySQL: imported on install
        # (table count includes xiuxian_schema_migrations) and re-imported on update.
        self.assertIn("90-indexes 91-core-runtime 95-triggers; do", source)
        self.assertIn("[[ $table_count == 602 ]]", source)
        # The launcher is regenerated on update too, never only on install.
        self.assertEqual(1, source.count("write_start_script() {"))
        self.assertEqual(2, len(re.findall(r"^  write_start_script$|^write_start_script$", source, re.M)))
        self.assertIn('chmod 700 "$local_dir/start.sh"', source)
        # Core objects are re-imported through the deployment's own client settings.
        self.assertIn("build_client_args", source)
        self.assertIn("command -v mysql >/dev/null", source)
        self.assertIn('mysql "${CLIENT_ARGS[@]}" < "$repo/docs-bk/database-info/mysql-db/91-core-runtime.sql"', source)
        self.assertIn('/tmp/nonebot-project-validation.lock', source)
        self.assertIn('git -C "$repo" ls-files --cached -z', source)
        self.assertNotIn('DROP DATABASE', source)

    @unittest.skipUnless(sys.platform == "darwin", "requires macOS stat and Unix socket")
    def test_macos_default_discovery_refuses_existing_tables_before_install(self) -> None:
        target = ROOT / "bin"
        if target.exists() or target.is_symlink():
            self.skipTest("installer target already exists")
        with tempfile.TemporaryDirectory() as directory:
            private = Path(directory)
            (private / "data").mkdir()
            socket_path = private / "mysql.sock"
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as server:
                server.bind(str(socket_path))
                shell_env = private / "bash_env"
                shell_env.write_text(
                    'mysql_config() { printf "%s\\n" "$FAKE_SOCKET"; }\n'
                    'mysql() { case "$*" in\n'
                    '  *"SELECT @@version"*) printf "8.0.46\\t%s\\t1\\t1\\n" "$FAKE_DATADIR" ;;\n'
                    '  *"SELECT schema_name"*) printf "game_data\\n" ;;\n'
                    '  *"SELECT COUNT(*)"*) printf "1\\n" ;;\n'
                    '  *) return 2 ;;\n'
                    'esac; }\n'
                    'uv() { :; }\n',
                    encoding="utf-8",
                )
                env = dict(os.environ, BASH_ENV=str(shell_env), FAKE_SOCKET=str(socket_path),
                           FAKE_DATADIR=str(private / "data"), XIUXIAN_MAC_INSTALL_LOCKED="1")
                result = subprocess.run(
                    ["bash", str(SCRIPTS / "install_macos.sh")], cwd=ROOT, env=env,
                    capture_output=True, text=True,
                )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("目标库已有表", result.stderr)
        self.assertFalse(target.exists() or target.is_symlink())

    @unittest.skipUnless(sys.platform == "darwin", "requires lsof on macOS")
    def test_macos_start_script_restarts_only_this_deployment_safely(self) -> None:
        # The launcher text is shared by both installers.
        source = (SCRIPTS / "install_common.sh").read_text(encoding="utf-8")
        start = re.search(r"cat > \"\$local_dir/start\.sh\" <<'BOT_START'\n(.*?)\nBOT_START\n", source, re.S)
        self.assertIsNotNone(start, "the shared installer must still generate start.sh")
        # The installer fills the platform's date(1) arguments in when it writes the launcher.
        script = start.group(1).replace("__XIUXIAN_PRUNE_DATE__", "-v-5d")
        self.assertNotIn("__XIUXIAN_PRUNE_DATE__", script)
        self.assertIn("pgrep -f 'venv/bin/python ([.]/)?bot[.]py'", script)
        # KILL is only reachable behind --force after the graceful wait times out.
        self.assertLess(script.index("kill -TERM $pids"), script.index("(( force )) || fail"))
        self.assertLess(script.index("(( force )) || fail"), script.index("kill -KILL $pids"))

        def deploy(parent: Path, name: str, trap: str) -> Path:
            home = parent / name  # a path with a space must not break PID discovery
            (home / "venv" / "bin").mkdir(parents=True)
            python = home / "venv" / "bin" / "python"
            python.write_text(
                "#!/bin/bash\n"
                # The launcher's port probe runs ``python -`` with a script on stdin and
                # must reach a real interpreter; only ``python ./bot.py`` is the fake Bot.
                'if [[ ${1:-} == - ]]; then exec "$XIUXIAN_TEST_REAL_PYTHON" "$@"; fi\n'
                f"{trap}\n"
            "trap 'kill $!' EXIT\n"
            # Lines written well after startup must still reach the day file: the
            # watchdog may not rename or delete the file the Bot is appending to.
            "( sleep 2; echo late-line-from-bot ) &\n"
            "sleep 300 &\n"
                "echo $! > ./bot.pid\n"
                "wait\n",
                encoding="utf-8",
            )
            python.chmod(0o700)
            (home / "bot.py").write_text("", encoding="utf-8")
            (home / ".env.dev").write_text("PORT = 65432\n", encoding="utf-8")
            (home / "runtime.env").write_text("XIUXIAN_WEB_PORT=65433\n", encoding="utf-8")
            (home / "start.sh").write_text(script, encoding="utf-8")
            return home

        # Foreground mode: the launcher execs the Bot, so the launched process *is*
        # the Bot and poll()/wait() on it describe the Bot itself.  (In background
        # mode the launcher returns after starting the Bot and is not the Bot.)
        launcher_env = {**os.environ, "XIUXIAN_STOP_TIMEOUT": "3", "XIUXIAN_TEST_REAL_PYTHON": sys.executable,
                        "XIUXIAN_FOREGROUND": "1"}

        def run(home: Path, *args: str, foreground: bool = True) -> subprocess.CompletedProcess:
            env = dict(launcher_env)
            if not foreground:
                env.pop("XIUXIAN_FOREGROUND", None)
            return subprocess.run(
                ["bash", str(home / "start.sh"), *args], cwd="/", capture_output=True, text=True, env=env,
            )

        def launch(home: Path, *, foreground: bool = True) -> subprocess.Popen:
            env = dict(launcher_env)
            if not foreground:
                env.pop("XIUXIAN_FOREGROUND", None)
            process = subprocess.Popen(
                ["bash", str(home / "start.sh")], cwd="/", start_new_session=True,
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env,
            )

            def kill_group() -> None:
                # The launcher forks subshells; take the whole group so no fake Bot survives.
                try:
                    os.killpg(process.pid, 9)
                except (ProcessLookupError, PermissionError):
                    pass  # the group already went away
                process.wait(timeout=30)

            self.addCleanup(kill_group)
            for _ in range(100):
                if (home / "bot.pid").exists():
                    return process
                time.sleep(0.1)
            self.fail("launcher did not start the Bot")

        graceful = "trap 'kill $!; echo stopped > ./stopped; exit 0' TERM"
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            home = deploy(root, "main deploy", graceful)
            self.assertIn("未在运行", run(home, "status").stdout)
            self.assertIn("未在运行", run(home, "stop").stdout)
            self.assertNotEqual(0, run(home, "--bogus").returncode)

            process = launch(home)
            duplicate = run(home)
            self.assertNotEqual(0, duplicate.returncode)
            self.assertIn("已在运行", duplicate.stderr)
            self.assertIn("正在运行", run(home, "status").stdout)
            self.assertIsNone(process.poll(), "a refused duplicate start must leave the Bot alone")
            self.assertFalse((home / "stopped").exists())

            # restart runs in background mode: the launcher returns and the Bot keeps running
            restarted = run(home, "restart", foreground=False)
            self.assertEqual(0, restarted.returncode, restarted.stdout + restarted.stderr)
            process.wait(timeout=30)
            self.assertEqual(0, process.returncode)
            self.assertTrue((home / "stopped").exists(), "restart must let the old Bot shut down on TERM")
            self.assertIn("已停止", restarted.stdout)
            self.assertIn("已在后台启动", restarted.stdout)
            self.assertIn("正在运行", run(home, "status").stdout)
            # The watchdog moves buffered output into the day file within about a second.
            day_log = home / "log" / f"bot-{time.strftime('%Y-%m-%d')}.log"
            for _ in range(50):
                if day_log.is_file() and "启动 Bot" in day_log.read_text(encoding="utf-8"):
                    break
                time.sleep(0.1)
            self.assertTrue(day_log.is_file(), "a background start writes the day log")
            self.assertIn("启动 Bot", day_log.read_text(encoding="utf-8"))
            for _ in range(100):
                if "late-line-from-bot" in day_log.read_text(encoding="utf-8"):
                    break
                time.sleep(0.1)
            self.assertIn("late-line-from-bot", day_log.read_text(encoding="utf-8"))
            self.assertEqual(0, run(home, "stop").returncode)
            # A Bot stopped during the startup check is a clean stop, not a reported crash.
            # Background mode: the launcher is still in its startup check when stop arrives.
            stopped_early = launch(home, foreground=False)
            self.assertEqual(0, run(home, "stop").returncode)
            stopped_early.wait(timeout=30)
            self.assertEqual(0, stopped_early.returncode)

            # Another deployment's Bot must not be stopped by this one.
            other = deploy(root, "other", graceful)
            other_process = launch(other)
            self.assertEqual(0, run(home, "stop").returncode)
            self.assertIsNone(other_process.poll(), "another deployment's Bot must keep running")
            self.assertEqual(0, run(other, "stop").returncode)
            other_process.wait(timeout=30)

            # A Bot that ignores TERM is left alone unless --force is given.
            stubborn = deploy(root, "stubborn", "trap '' TERM")
            stubborn_process = launch(stubborn)
            refused = run(stubborn, "restart")
            self.assertNotEqual(0, refused.returncode)
            self.assertIn("未强制终止", refused.stderr)
            self.assertIsNone(stubborn_process.poll(), "a refused stop must not kill the Bot")
            forced = run(stubborn, "stop", "--force")
            self.assertEqual(0, forced.returncode, forced.stdout + forced.stderr)
            stubborn_process.wait(timeout=30)
            self.assertIn("未在运行", run(stubborn, "status").stdout)

    def test_release_contract_and_proxy_fallback_are_explicit(self) -> None:
        install = (SCRIPTS / "install.sh").read_text(encoding="utf-8")
        workflow = (ROOT / ".github" / "workflows" / "main.yml").read_text(encoding="utf-8")
        for source in (install,):
            self.assertIn('RELEASE_TAG="${XIUXIAN_RELEASE_TAG:-latest}"', source)
            self.assertIn('RELEASE_ASSET="project.tar.gz"', source)
            self.assertIn(r"^v[0-9]+\.[0-9]+\.[0-9]+$", source)
            self.assertIn("validate_release_reference", source)
            self.assertIn("https://gh-proxy.com/", source)
            self.assertIn("https://ghfast.top/", source)
            self.assertIn("https://ghproxy.vip/", source)
            self.assertIn("https://gh-proxy.org/", source)
            self.assertNotIn("gh.jasonzeng.dev", source)
            self.assertNotIn("ghproxy.imciel.com", source)
            self.assertIn("tar -tzf", source)
        docker = (SCRIPTS / "install_docker.sh").read_text(encoding="utf-8")
        self.assertIn("https://gh-proxy.com/", docker)
        self.assertNotIn("https://ghproxy.net/", docker)
        self.assertIn("^v[0-9]+\\.[0-9]+\\.[0-9]+$", workflow)
        self.assertIn("workflow_dispatch 必须提供 tag_name", workflow)
        self.assertIn("project.tar.gz", workflow)
        self.assertIn('git archive --format=tar.gz --output=project.tar.gz "$GITHUB_SHA"', workflow)
        # Server CI owns the full-history/tag contract; Actions only publishes.
        self.assertNotIn("needs:", workflow)

    def test_installers_are_maintained_in_this_repository(self) -> None:
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertNotIn("nonebot_plugin_xiuxian_2_pmv_file", readme)
        self.assertIn("DEFAULT_PROJECT_NAME=\"xiu2\"", (SCRIPTS / "install.sh").read_text(encoding="utf-8"))

    def test_managed_update_entrypoints_fetch_current_installers(self) -> None:
        linux = (SCRIPTS / "install.sh").read_text(encoding="utf-8")
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        docs = (ROOT / "docs" / "installation.md").read_text(encoding="utf-8")

        self.assertIn(
            'curl -fsSL "https://raw.githubusercontent.com/$REPO_OWNER/$REPO_NAME/main/scripts/install.sh"',
            linux,
        )
        self.assertIn("main/scripts/install.sh", readme)
        self.assertIn("bash /root/install.sh update", docs)

    def test_linux_installer_lifecycle_and_option_contract(self) -> None:
        actions = ("install", "update", "uninstall", "start", "stop", "restart", "status", "logs", "login")
        options = ("--source-mode", "--source", "--mirror", "--target", "--venv")
        for name in ("install.sh",):
            source = (SCRIPTS / name).read_text(encoding="utf-8")
            with self.subTest(installer=name):
                for token in (*actions, *options):
                    self.assertIn(token, source)

    def test_linux_venv_defaults_and_generated_runtime_overrides(self) -> None:
        linux = (SCRIPTS / "install.sh").read_text(encoding="utf-8")

        self.assertIn('DEFAULT_VENV_PATH="/root/myenv"', linux)
        self.assertIn('VENV_PATH="${XIUXIAN_VENV_PATH:-${VENV_PATH:-$DEFAULT_VENV_PATH}}"', linux)
        self.assertIn('VENV_RUNTIME_PATH="\\${XIUXIAN_VENV_PATH:-$VENV_PATH}"', linux)
        self.assertIn('VENV_DIR="\\${XIUXIAN_VENV_PATH:-$VENV_PATH}"', linux)
        self.assertIn('XIUXIAN_VENV_PATH="\\$VENV_DIR" screen', linux)
        self.assertNotIn('.venv/bin', linux)


    def test_login_routes_to_qq_bind_panel_and_onebot_auth_is_optional(self) -> None:
        for name in ("install.sh",):
            source = (SCRIPTS / name).read_text(encoding="utf-8")
            with self.subTest(installer=name):
                self.assertIn('"QQ 官方机器人配置入口: http://127.0.0.1:5888/config"', source)
                self.assertIn("OneBot 登录仍由 NapCat 客户端处理", source)

        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        configuration = (ROOT / "docs" / "configuration.md").read_text(encoding="utf-8")
        installation = (ROOT / "docs" / "installation.md").read_text(encoding="utf-8")
        for document in (readme, configuration, installation):
            self.assertIn("可选鉴权", document)
            self.assertIn("ONEBOT_V11_ACCESS_TOKEN", document)
        self.assertIn("默认无需生成或填写", readme)
        self.assertIn("默认不启用，无需预先生成随机 token", configuration)

    def test_linux_installer_help_and_invalid_source_mode_exit_before_install(self) -> None:
        help_result = subprocess.run(
            ["bash", str(SCRIPTS / "install.sh"), "--help"],
            check=True,
            capture_output=True,
            text=True,
            cwd=ROOT,
        )
        self.assertIn("--source-mode release|source", help_result.stdout)
        self.assertIn("--target PATH", help_result.stdout)

        invalid = subprocess.run(
            ["bash", str(SCRIPTS / "install.sh"), "install", "--source-mode", "source"],
            capture_output=True,
            text=True,
            cwd=ROOT,
        )
        self.assertEqual(invalid.returncode, 2)
        self.assertIn("必须同时指定 --source PATH", invalid.stdout + invalid.stderr)


    def test_installers_connect_to_an_existing_mysql_instance_only(self) -> None:
        """插件只使用 MySQL：安装器连接已有实例，连不上时引导配置，不安装 MySQL 本体。"""
        linux = (SCRIPTS / "install.sh").read_text(encoding="utf-8")
        self.assertIn("configure_mysql ||", linux)
        self.assertIn("mysql_tool check", linux)
        self.assertIn("mysql_tool import", linux)
        self.assertIn("@@lower_case_table_names", linux)
        self.assertIn("mysql_failure_guidance", linux)
        for token in ("XIUXIAN_MYSQL_HOST", "XIUXIAN_MYSQL_PORT", "XIUXIAN_MYSQL_USER", "XIUXIAN_MYSQL_PASSWORD"):
            self.assertIn(token, linux)
        self.assertIn("mysql:8.0 --lower-case-table-names=1", linux)
        # 业务数据只在 MySQL：安装器不再备份或搬迁本地库文件。
        self.assertNotIn(".db*", linux)
        self.assertNotIn("apt", linux.split("CORE_PIP_PACKAGES=(")[0])

        docker = (SCRIPTS / "install_docker.sh").read_text(encoding="utf-8")
        self.assertIn("ensure_mysql", docker)
        self.assertIn("host.docker.internal:host-gateway", docker)
        self.assertIn("mysql:8.0 --lower-case-table-names=1", docker)
        self.assertIn("chmod 600", docker)

    def test_managed_start_commands_disable_development_reloader(self) -> None:
        for name in ("install.sh",):
            source = (SCRIPTS / name).read_text(encoding="utf-8")
            self.assertNotIn("nb run --reload", source)

    def test_managed_start_commands_load_plugin_runtime_env(self) -> None:
        for name in ("install.sh",):
            source = (SCRIPTS / name).read_text(encoding="utf-8")
            self.assertIn('runtime.env', source)
            self.assertIn('XIUXIAN_WEB_STATUS=true', source)
            self.assertIn('source "$DIR/runtime.env"', source)
            self.assertIn('set -a', source)

    def test_git_archive_layout_is_extracted_without_losing_top_directory(self) -> None:
        for name in ("install.sh",):
            with self.subTest(installer=name), tempfile.TemporaryDirectory() as temp:
                temp_path = Path(temp)
                archive = temp_path / "project.tar.gz"
                extracted = temp_path / "extracted"
                plugin_entry = extracted / "nonebot_plugin_xiuxian_2" / "__init__.py"
                subprocess.run(
                    [
                        "git",
                        "archive",
                        "--format=tar.gz",
                        f"--output={archive}",
                        "HEAD",
                    ],
                    check=True,
                    cwd=ROOT,
                )
                command = (
                    "set -e; "
                    "export XIUXIAN_INSTALLER_LIBRARY_ONLY=1; "
                    f"source {self._quote(SCRIPTS / name)}; "
                    f"extract_release_resource {self._quote(archive)} {self._quote(extracted)}; "
                    f"test -f {self._quote(plugin_entry)}"
                )
                subprocess.run(["bash", "-c", command], check=True, cwd=ROOT)

    def test_release_update_layout_excludes_test_fixture_but_rejects_runtime_import(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            temp_path = Path(temp)
            archive = temp_path / "project.tar.gz"
            subprocess.run(
                ["git", "archive", "--format=tar.gz", f"--output={archive}", "HEAD"],
                check=True,
                cwd=ROOT,
            )
            release_source = temp_path / "release-source"
            release_source.mkdir()
            subprocess.run(["tar", "-xzf", str(archive), "-C", str(release_source)], check=True)

            for installer in ("install.sh",):
                with self.subTest(installer=installer):
                    deployment = temp_path / installer / "deployment"
                    extracted = temp_path / installer / "extracted"
                    fixture = extracted / "tests/test_buff_closing_repository.py"
                    runtime_module = extracted / "nonebot_plugin_xiuxian_2/features/buff/repository.py"
                    command = (
                        "set -e; export XIUXIAN_INSTALLER_LIBRARY_ONLY=1; "
                        f"source {self._quote(release_source / 'scripts' / installer)}; "
                        f"VENV_PATH={self._quote(Path(sys.executable).parent.parent)}; "
                        f"DIR={self._quote(deployment)}; "
                        f"mkdir -p {self._quote(deployment / 'src/plugins')}; "
                        f"extract_release_resource {self._quote(archive)} {self._quote(extracted)} >/dev/null; "
                        f"test -f {self._quote(fixture)}; "
                        f"replace_plugin_source {self._quote(extracted / 'nonebot_plugin_xiuxian_2')}; "
                        "validate_deployment; "
                        f"printf '%s\\n' {self._quote('from nonebot_plugin_xiuxian_2.plugin import x')} "
                        f"> {self._quote(runtime_module)}; "
                        f"replace_plugin_source {self._quote(extracted / 'nonebot_plugin_xiuxian_2')}; "
                        "if validate_deployment; then exit 81; fi"
                    )
                    result = subprocess.run(["bash", "-c", command], cwd=ROOT, capture_output=True, text=True)
                    self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_invalid_archive_fails_before_deployment(self) -> None:
        for name in ("install.sh",):
            with self.subTest(installer=name), tempfile.TemporaryDirectory() as temp:
                temp_path = Path(temp)
                payload = temp_path / "payload"
                payload.mkdir()
                (payload / "README.txt").write_text("invalid", encoding="ascii")
                archive = temp_path / "project.tar.gz"
                extracted = temp_path / "out"
                subprocess.run(
                    ["tar", "-czf", str(archive), "-C", str(payload), "."],
                    check=True,
                )
                env = os.environ | {"XIUXIAN_INSTALLER_LIBRARY_ONLY": "1"}
                command = (
                    f"source {self._quote(SCRIPTS / name)}; "
                    f"extract_release_resource {self._quote(archive)} {self._quote(extracted)}"
                )
                result = subprocess.run(["bash", "-c", command], cwd=ROOT, env=env)
                self.assertNotEqual(result.returncode, 0)

    def _run_validate_deployment(self, installer: str, extra_files: dict[str, str]) -> int:
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            staged = directory / "src" / "plugins" / "nonebot_plugin_xiuxian_2"
            for name, content in {"__init__.py": "", **extra_files}.items():
                target = staged / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(content, encoding="utf-8")
            command = (
                "set -u; DIR=" + self._quote(directory) + "; "
                "export XIUXIAN_INSTALLER_LIBRARY_ONLY=1; "
                f"source {self._quote(SCRIPTS / installer)}; "
                "if validate_deployment; then exit 0; else exit 1; fi"
            )
            result = subprocess.run(["bash", "-c", command], cwd=ROOT, capture_output=True, text=True)
            return result.returncode

    def test_validate_deployment_allows_tests_fixtures_and_flags_runtime_imports(self) -> None:
        fixture = (ROOT / 'tests/test_buff_closing_repository.py').read_text(
            encoding="utf-8"
        )
        runtime_module = "from nonebot_plugin_xiuxian_2.plugin import x\n"
        for installer in ("install.sh",):
            with self.subTest(installer=installer):
                self.assertEqual(
                    0,
                    self._run_validate_deployment(
                        installer,
                        {"features/buff/tests/test_closing_repository.py": fixture},
                    ),
                    "the shipped recursive tests fixture must not block deploy",
                )
                self.assertEqual(
                    1,
                    self._run_validate_deployment(
                        installer,
                        {"features/buff/repository.py": runtime_module},
                    ),
                    "runtime absolute imports must still fail validate_deployment",
                )

    @staticmethod
    def _quote(path: Path) -> str:
        return shlex.quote(str(path))


if __name__ == "__main__":
    unittest.main()
