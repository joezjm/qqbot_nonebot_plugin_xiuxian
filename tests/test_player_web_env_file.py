"""``infrastructure/config/env_file``：定位、解析、白名单校验、备份与原子写入。

测试文件名用 ``bot.env``（不是点文件）；定位规则中“文件是否存在”的分支通过替换 ``Path.exists`` 验证。
"""

from __future__ import annotations

import os
import stat
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock

from nonebot_plugin_xiuxian_2.infrastructure.config import env_file
from nonebot_plugin_xiuxian_2.infrastructure.config.env_file import (
    EnvFileError,
    locate_env_file,
    read_env_values,
    validate_env_value,
    write_env_values,
)

KEY = "XIUXIAN_PLAYER_WEB_PUBLIC_BASE_URL"
OTHER = "XIUXIAN_OTHER_KEY"
HEADER = "# 修仙玩家网页端（由管理面板写入，重启生效）"
NOW = datetime(2026, 12, 29, 18, 0, 0)


def _mode(path: Path) -> int:
    return stat.S_IMODE(path.stat().st_mode)


class _TempDir(unittest.TestCase):
    def setUp(self) -> None:
        self._directory = tempfile.TemporaryDirectory(prefix="xiuxian-env-file-")
        self.root = Path(self._directory.name)
        self.path = self.root / "bot.env"

    def tearDown(self) -> None:
        self._directory.cleanup()

    def write(self, text: str) -> None:
        self.path.write_bytes(text.encode("utf-8"))

    def save(self, updates: dict[str, str], **kwargs):
        options = {"allowed_keys": (KEY, OTHER), "header": HEADER, "now": NOW}
        options.update(kwargs)
        return write_env_values(self.path, updates, **options)

    def backups(self) -> list[Path]:
        return sorted(self.root.glob("bot.env.bak.*"))


class LocateTests(unittest.TestCase):
    def test_configured_string_and_relative_path(self) -> None:
        self.assertEqual(locate_env_file("/srv/bot/.env.prod", "/cwd"), Path("/srv/bot/.env.prod"))
        self.assertEqual(locate_env_file(".env.dev", "/cwd"), Path("/cwd/.env.dev"))
        self.assertEqual(locate_env_file(Path("conf/bot.env"), "/cwd"), Path("/cwd/conf/bot.env"))

    def test_tuple_uses_highest_priority_file(self) -> None:
        self.assertEqual(locate_env_file((".env", ".env.dev"), "/cwd"), Path("/cwd/.env.dev"))
        self.assertEqual(locate_env_file([".env", ""], "/cwd"), Path("/cwd/.env"))

    def test_fallback_prefers_existing_dev_then_env_then_new_dev(self) -> None:
        def exists_for(names):
            return lambda path: path.name in names

        with mock.patch.object(Path, "exists", exists_for({".env.dev", ".env"})):
            self.assertEqual(locate_env_file(None, "/cwd"), Path("/cwd/.env.dev"))
        with mock.patch.object(Path, "exists", exists_for({".env"})):
            self.assertEqual(locate_env_file(None, "/cwd"), Path("/cwd/.env"))
        with mock.patch.object(Path, "exists", exists_for(set())):
            self.assertEqual(locate_env_file((), "/cwd"), Path("/cwd/.env.dev"))


class ValueValidationTests(unittest.TestCase):
    def test_accepts_plain_url(self) -> None:
        self.assertIsNone(validate_env_value("https://xiuxian.example.com:8443"))
        self.assertIsNone(validate_env_value(""))

    def test_rejects_injection_characters(self) -> None:
        for value in ("a\nB=1", "a\rb", 'a"b', "a\\b", "a$b", "a`b", "a\x00b", "a\x1bb", "a\x7fb", "x" * 2049):
            with self.subTest(value=value[:12]):
                self.assertIsNotNone(validate_env_value(value))


class ReadTests(_TempDir):
    def test_reads_quoted_unquoted_export_and_comments(self) -> None:
        self.write(
            "# 注释 XIUXIAN_PLAYER_WEB_PUBLIC_BASE_URL=https://comment.example.com\n"
            "export XIUXIAN_OTHER_KEY='single' \n"
            'XIUXIAN_PLAYER_WEB_PUBLIC_BASE_URL="https://a.example.com" # 行尾注释\n'
            "PLAIN=value # 行尾注释\n"
        )
        values = read_env_values(self.path, (KEY, OTHER, "PLAIN", "MISSING"))
        self.assertEqual(values[KEY].value, "https://a.example.com")
        self.assertEqual(values[KEY].occurrences, 1)
        self.assertEqual(values[OTHER].value, "single")
        self.assertEqual(values["PLAIN"].value, "value")
        self.assertIsNone(values["MISSING"])

    def test_duplicate_reports_last_value_and_count(self) -> None:
        self.write(f"{KEY}=https://first.example.com\n{KEY}=https://last.example.com\n")
        value = read_env_values(self.path, (KEY,))[KEY]
        self.assertEqual((value.value, value.occurrences), ("https://last.example.com", 2))

    def test_key_inside_multiline_value_is_not_an_assignment(self) -> None:
        self.write(f"QQ_BOTS='[\n{KEY}=https://inside.example.com\n]'\n")
        self.assertIsNone(read_env_values(self.path, (KEY,))[KEY])

    def test_missing_file_reads_as_empty(self) -> None:
        self.assertEqual(read_env_values(self.root / "absent.env", (KEY,)), {KEY: None})

    def test_non_utf8_file_is_rejected(self) -> None:
        self.path.write_bytes(b"A=\xff\xfe\n")
        with self.assertRaises(EnvFileError) as raised:
            read_env_values(self.path, (KEY,))
        self.assertEqual(raised.exception.reason, "env_decode_failed")


class WriteTests(_TempDir):
    def test_replaces_existing_key_in_place_and_keeps_other_lines(self) -> None:
        original = f"# 头部注释\nDRIVER=~fastapi\n{KEY}=https://old.example.com\n\n# 尾部\nLOG_LEVEL=INFO\n"
        self.write(original)
        result = self.save({KEY: "https://new.example.com"})
        self.assertEqual(
            self.path.read_text(encoding="utf-8"),
            f'# 头部注释\nDRIVER=~fastapi\n{KEY}="https://new.example.com"\n\n# 尾部\nLOG_LEVEL=INFO\n',
        )
        self.assertEqual((result.replaced, result.appended, result.duplicates), ((KEY,), (), ()))
        self.assertEqual(result.backup.read_bytes(), original.encode("utf-8"))

    def test_appends_missing_key_under_header_and_reuses_header(self) -> None:
        self.write("DRIVER=~fastapi")
        self.save({KEY: "https://a.example.com"})
        self.assertEqual(
            self.path.read_text(encoding="utf-8"),
            f'DRIVER=~fastapi\n\n{HEADER}\n{KEY}="https://a.example.com"\n',
        )
        self.save({OTHER: "x"}, now=datetime(2026, 12, 29, 18, 0, 1))
        self.assertEqual(
            self.path.read_text(encoding="utf-8"),
            f'DRIVER=~fastapi\n\n{HEADER}\n{OTHER}="x"\n{KEY}="https://a.example.com"\n',
        )
        self.assertEqual(self.path.read_text(encoding="utf-8").count(HEADER), 1)

    def test_duplicate_key_replaces_last_occurrence_only(self) -> None:
        self.write(f"{KEY}=https://first.example.com\nA=1\n{KEY}=https://second.example.com\n")
        result = self.save({KEY: "https://new.example.com"})
        self.assertEqual(
            self.path.read_text(encoding="utf-8"),
            f'{KEY}=https://first.example.com\nA=1\n{KEY}="https://new.example.com"\n',
        )
        self.assertEqual(result.duplicates, (KEY,))
        self.assertEqual(read_env_values(self.path, (KEY,))[KEY].value, "https://new.example.com")

    def test_multiline_values_and_crlf_are_preserved(self) -> None:
        original = "QQ_BOTS='[\r\n  {\"id\": \"1\"}\r\n]'\r\nA=1\r\n"
        self.write(original)
        self.save({KEY: "https://a.example.com"})
        self.assertEqual(
            self.path.read_bytes(),
            (original + f'\r\n{HEADER}\r\n{KEY}="https://a.example.com"\r\n').encode("utf-8"),
        )

    def test_replacing_a_multiline_assignment_drops_its_continuation_lines(self) -> None:
        self.write(f"A=1\n{KEY}='https://a.example.com\ncontinued'\nB=2\n")
        self.save({KEY: "https://b.example.com"})
        self.assertEqual(self.path.read_text(encoding="utf-8"), f'A=1\n{KEY}="https://b.example.com"\nB=2\n')

    def test_clear_writes_empty_quoted_value(self) -> None:
        self.write(f"{KEY}=https://a.example.com\n")
        self.save({KEY: ""})
        self.assertEqual(self.path.read_text(encoding="utf-8"), f'{KEY}=""\n')
        self.assertEqual(read_env_values(self.path, (KEY,))[KEY].value, "")

    def test_rejections_leave_file_untouched_and_create_no_backup(self) -> None:
        original = f"{KEY}=https://a.example.com\n"
        self.write(original)
        cases = (
            ({"NOT_ALLOWED": "x"}, "env_key_not_allowed"),
            ({KEY: "https://a.example.com\nEVIL=1"}, "env_value_invalid"),
            ({KEY: 'x"y'}, "env_value_invalid"),
            ({KEY: "$(id)"}, "env_value_invalid"),
            ({KEY: "`id`"}, "env_value_invalid"),
        )
        for updates, reason in cases:
            with self.subTest(reason=reason, updates=updates):
                with self.assertRaises(EnvFileError) as raised:
                    self.save(updates)
                self.assertEqual(raised.exception.reason, reason)
        with self.assertRaises(EnvFileError) as raised:
            self.save({KEY: "x"}, header="not a comment")
        self.assertEqual(raised.exception.reason, "env_header_invalid")
        self.assertEqual(self.path.read_bytes(), original.encode("utf-8"))
        self.assertEqual(self.backups(), [])

    def test_backups_never_overwrite_and_are_private(self) -> None:
        self.write("A=1\n")
        first = self.save({KEY: "https://a.example.com"}).backup
        second = self.save({KEY: "https://b.example.com"}).backup
        self.assertNotEqual(first, second)
        self.assertEqual(first.name, "bot.env.bak.20261229180000")
        self.assertEqual(second.name, "bot.env.bak.20261229180000.1")
        self.assertEqual(first.read_text(encoding="utf-8"), "A=1\n")
        self.assertIn('"https://a.example.com"', second.read_text(encoding="utf-8"))
        for path in (first, second, self.path):
            self.assertEqual(_mode(path) & 0o077, 0, path)

    def test_new_file_is_created_with_mode_600_and_without_backup(self) -> None:
        result = self.save({KEY: "https://a.example.com"})
        self.assertIsNone(result.backup)
        self.assertEqual(_mode(self.path), 0o600)
        self.assertEqual(self.path.read_text(encoding="utf-8"), f'{HEADER}\n{KEY}="https://a.example.com"\n')

    def test_failed_replace_keeps_original_and_leaves_no_temporary_file(self) -> None:
        original = f"{KEY}=https://a.example.com\n"
        self.write(original)
        with mock.patch.object(env_file.os, "replace", side_effect=OSError(28, "No space left on device")):
            with self.assertRaises(EnvFileError) as raised:
                self.save({KEY: "https://b.example.com"})
        self.assertEqual(raised.exception.reason, "env_write_failed")
        self.assertIn("No space left on device", raised.exception.message)
        self.assertEqual(self.path.read_bytes(), original.encode("utf-8"))
        leftovers = [p.name for p in self.root.iterdir() if p.name != "bot.env" and ".bak." not in p.name]
        self.assertEqual(leftovers, [])

    def test_symlinked_env_file_keeps_the_link(self) -> None:
        real = self.root / "real.env"
        real.write_text("A=1\n", encoding="utf-8")
        os.symlink(real, self.path)
        self.save({KEY: "https://a.example.com"})
        self.assertTrue(self.path.is_symlink())
        self.assertIn(KEY, real.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
