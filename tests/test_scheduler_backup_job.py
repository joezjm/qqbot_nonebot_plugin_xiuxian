"""The four-hourly database backup job must not report MySQL as a failure.

On MySQL, copying database files is unsupported by design (``create_backup``
returns ``_MYSQL_FILE_BACKUP_UNSUPPORTED``).  The job used to turn that into a
raised exception every four hours, which reads as a broken backup in the logs.
"""

from pathlib import Path

SOURCE = (
    Path(__file__).parents[1]
    / "nonebot_plugin_xiuxian_2/features/scheduler/presentation/scheduler_commands.py"
).read_text(encoding="utf-8")


def _job_body() -> str:
    start = SOURCE.index("async def backup_database_files():")
    # The job is the last function of the module; take everything up to its end.
    end = SOURCE.find("\n\n\n", start)
    return SOURCE[start:] if end == -1 else SOURCE[start:end]


def test_backup_job_skips_mysql_before_calling_the_backup_feature() -> None:
    body = _job_body()
    guard = 'if db_backend.get_active_database_backend() == "mysql":'
    assert guard in body
    # The guard returns before the backup feature is consulted, and nothing raises on that path.
    skip = body.index(guard)
    call = body.index("await asyncio.to_thread(UpdateManager().backup_db_files)")
    assert skip < call
    assert "return" in body[skip:call]
    assert "mysqldump" in body[skip:call], "the skip must tell the operator how to back up MySQL"


def test_backup_job_still_fails_loudly_for_real_errors() -> None:
    body = _job_body()
    assert 'raise RuntimeError(str(message or "数据库备份返回失败状态"))' in body
    assert "[定时任务失败] 数据库备份" in body
