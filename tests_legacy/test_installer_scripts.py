from __future__ import annotations

import os
import re
import shlex
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"


class InstallerScriptTests(unittest.TestCase):
    def test_shell_scripts_are_valid_bash(self) -> None:
        for name in ("install.sh", "install_termux.sh", "install_macos.sh"):
            subprocess.run(
                ["bash", "-n", str(SCRIPTS / name)],
                check=True,
                cwd=ROOT,
            )

    def test_macos_installer_help_and_invalid_options_do_not_install(self) -> None:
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
        source = (SCRIPTS / "install_macos.sh").read_text(encoding="utf-8")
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
        self.assertIn("run_update \"$@\"", source)
        # After updating, the script must not fall through into the install option parser.
        self.assertIn("run_update \"$@\"\n  # Do not fall through into the install option parser with the update's own flags.\n  exit $?", source)
        self.assertIn("with_validation_lock \"$0\" update --locked \"$@\"", source)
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
        self.assertIn("local -a config_files=(.env .env.dev runtime.env)", source)
        self.assertIn("> \"$dest/deployment.txt\"", source)
        self.assertIn("rev-parse HEAD", source)
        self.assertNotIn('"$dest/src-plugins"', source)
        self.assertIn("MySQL 中的数据不在备份范围内", source)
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
        self.assertIn('"${cli[@]}" < "$repo/docs-bk/database-info/mysql-db/91-core-runtime.sql"', source)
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
        source = (SCRIPTS / "install_macos.sh").read_text(encoding="utf-8")
        start = re.search(r"cat > \"\$local_dir/start\.sh\" <<'EOF'\n(.*?)\nEOF\n", source, re.S)
        self.assertIsNotNone(start, "installer must still generate start.sh")
        script = start.group(1)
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
        termux = (SCRIPTS / "install_termux.sh").read_text(encoding="utf-8")
        workflow = (ROOT / ".github" / "workflows" / "main.yml").read_text(encoding="utf-8")
        for source in (install, termux):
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
        bat = (SCRIPTS / "install.bat").read_text(encoding="utf-8")
        self.assertIn("https://ghfast.top/", bat)
        self.assertIn("https://ghproxy.vip/", bat)
        self.assertIn("https://gh-proxy.org/", bat)
        self.assertNotIn("ghproxy.imciel.com", bat)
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
        termux = (SCRIPTS / "install_termux.sh").read_text(encoding="utf-8")
        self.assertNotIn("nonebot_plugin_xiuxian_2_pmv_file", readme)
        self.assertNotIn("nonebot_plugin_xiuxian_2_pmv_file", termux)
        self.assertIn("DEFAULT_PROJECT_NAME=\"xiu2\"", (SCRIPTS / "install.sh").read_text(encoding="utf-8"))

    def test_managed_update_entrypoints_fetch_current_installers(self) -> None:
        linux = (SCRIPTS / "install.sh").read_text(encoding="utf-8")
        termux = (SCRIPTS / "install_termux.sh").read_text(encoding="utf-8")
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        docs = (ROOT / "docs" / "installation.md").read_text(encoding="utf-8")

        self.assertIn(
            'curl -fsSL "https://raw.githubusercontent.com/$REPO_OWNER/$REPO_NAME/main/scripts/install.sh"',
            linux,
        )
        self.assertIn(
            'curl -fsSL "https://raw.githubusercontent.com/$REPO_OWNER/$REPO_NAME/main/scripts/install_termux.sh"',
            termux,
        )
        self.assertIn("main/scripts/install.bat", readme)
        self.assertIn("bash /root/install.sh update", docs)
        self.assertIn("已保存的批处理文件不会由 `project.tar.gz` 自动更新", docs)

    def test_linux_and_termux_installers_share_lifecycle_and_option_contract(self) -> None:
        actions = ("install", "update", "uninstall", "start", "stop", "restart", "status", "logs", "login")
        options = ("--source-mode", "--source", "--mirror", "--target", "--venv")
        for name in ("install.sh", "install_termux.sh"):
            source = (SCRIPTS / name).read_text(encoding="utf-8")
            with self.subTest(installer=name):
                for token in (*actions, *options):
                    self.assertIn(token, source)

    def test_linux_venv_defaults_and_generated_runtime_overrides(self) -> None:
        linux = (SCRIPTS / "install.sh").read_text(encoding="utf-8")
        termux = (SCRIPTS / "install_termux.sh").read_text(encoding="utf-8")

        self.assertIn('DEFAULT_VENV_PATH="/root/myenv"', linux)
        self.assertIn('VENV_PATH="${XIUXIAN_VENV_PATH:-${VENV_PATH:-$DEFAULT_VENV_PATH}}"', linux)
        self.assertIn('VENV_RUNTIME_PATH="\\${XIUXIAN_VENV_PATH:-$VENV_PATH}"', linux)
        self.assertIn('VENV_DIR="\\${XIUXIAN_VENV_PATH:-$VENV_PATH}"', linux)
        self.assertIn('XIUXIAN_VENV_PATH="\\$VENV_DIR" screen', linux)
        self.assertNotIn('.venv/bin', linux)

        self.assertIn('VENV_PATH="${XIUXIAN_VENV_PATH:-${VENV_PATH:-$TERMUX_HOME/myenv}}"', termux)
        self.assertIn('VENV_RUNTIME_PATH="\\${XIUXIAN_VENV_PATH:-$VENV_PATH}"', termux)
        self.assertIn('VENV_PATH="\\${XIUXIAN_VENV_PATH:-$VENV_PATH}"', termux)
        self.assertIn('XIUXIAN_VENV_PATH="\\$VENV_DIR" screen', termux)
        self.assertNotIn('.venv/bin', termux)

    def test_login_routes_to_qq_bind_panel_and_onebot_auth_is_optional(self) -> None:
        for name in ("install.sh", "install_termux.sh"):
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

    def test_termux_installer_help_is_safe_outside_termux(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            prefix = Path(temp) / "prefix"
            home = Path(temp) / "home"
            (prefix / "bin").mkdir(parents=True)
            (prefix / "bin" / "pkg").write_text("#!/bin/sh\nexit 0\n", encoding="ascii")
            (prefix / "bin" / "pkg").chmod(0o755)
            result = subprocess.run(
                ["bash", str(SCRIPTS / "install_termux.sh"), "--help"],
                check=True,
                capture_output=True,
                text=True,
                cwd=ROOT,
                env=os.environ | {"PREFIX": str(prefix), "HOME": str(home)},
            )
        self.assertIn("--source-mode release|source", result.stdout)
        self.assertIn("--venv PATH", result.stdout)

    def test_transient_databases_are_excluded_from_script_backups(self) -> None:
        for name in ("install.sh", "install_termux.sh"):
            source = (SCRIPTS / name).read_text(encoding="utf-8")
            self.assertIn("data/xiuxian/message.db*", source)
            self.assertIn("data/xiuxian/.message.db.*.migrating", source)
            self.assertIn("data/xiuxian/activity/activity.db*", source)

    def test_managed_start_commands_disable_development_reloader(self) -> None:
        for name in ("install.sh", "install_termux.sh", "install.bat"):
            source = (SCRIPTS / name).read_text(encoding="utf-8")
            self.assertNotIn("nb run --reload", source)

    def test_managed_start_commands_load_plugin_runtime_env(self) -> None:
        for name in ("install.sh", "install_termux.sh"):
            source = (SCRIPTS / name).read_text(encoding="utf-8")
            self.assertIn('runtime.env', source)
            self.assertIn('XIUXIAN_WEB_STATUS=true', source)
            self.assertIn('source "$DIR/runtime.env"', source)
            self.assertIn('set -a', source)

    def test_git_archive_layout_is_extracted_without_losing_top_directory(self) -> None:
        for name in ("install.sh", "install_termux.sh"):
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

            for installer in ("install.sh", "install_termux.sh"):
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
        for name in ("install.sh", "install_termux.sh"):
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
        for installer in ("install.sh", "install_termux.sh"):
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

    def test_windows_validate_deployment_excludes_nested_tests_only(self) -> None:
        source = (SCRIPTS / "install.bat").read_text(encoding="utf-8")
        scanner_line = next(
            line.strip()
            for line in source.splitlines()
            if line.strip().startswith('python -c "') and "XIUXIAN_PLUGIN_DIR" in line
        )
        self.assertTrue(scanner_line.endswith('"'))
        validator = scanner_line[len('python -c "') : -1]
        self.assertIn("if errorlevel 1 (", source[source.index(scanner_line) :])
        self.assertNotIn("if not errorlevel 1 (", source[source.index(scanner_line) :])
        self.assertIn("部署代码仍包含不兼容 src.plugins 命名空间的绝对导入", source)

        with tempfile.TemporaryDirectory() as temp:
            plugin_dir = Path(temp) / "src/plugins/nonebot_plugin_xiuxian_2"
            fixture = plugin_dir / "features/buff/tests/test_closing_repository.py"
            fixture.parent.mkdir(parents=True)
            fixture.write_text("from nonebot_plugin_xiuxian_2.plugin import x\n", encoding="utf-8")
            env = os.environ | {"XIUXIAN_PLUGIN_DIR": str(plugin_dir)}
            accepted = subprocess.run(
                [sys.executable, "-c", validator],
                cwd=ROOT,
                env=env,
                capture_output=True,
                text=True,
            )
            self.assertEqual(0, accepted.returncode, accepted.stdout + accepted.stderr)

            runtime_module = plugin_dir / "features/buff/repository.py"
            runtime_module.parent.mkdir(parents=True, exist_ok=True)
            runtime_module.write_text("from nonebot_plugin_xiuxian_2.plugin import x\n", encoding="utf-8")
            rejected = subprocess.run(
                [sys.executable, "-c", validator],
                cwd=ROOT,
                env=env,
                capture_output=True,
                text=True,
            )
            self.assertEqual(1, rejected.returncode)
            self.assertIn("repository.py", rejected.stdout)

    @staticmethod
    def _quote(path: Path) -> str:
        return shlex.quote(str(path))


if __name__ == "__main__":
    unittest.main()
