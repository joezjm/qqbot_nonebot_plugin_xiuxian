from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.infrastructure.observability import (
    AuditLogger,
    current_context,
    elapsed_ms,
    observation_fields,
    trace_context,
)


class ObservabilityTests(unittest.TestCase):
    def test_trace_fields_include_redacted_scope_and_elapsed_time(self) -> None:
        with trace_context(
            request_id="req-1",
            operation_id="op-1",
            job_id="job-1",
            user_scope="user-1234",
        ):
            fields = observation_fields()
            self.assertEqual(fields["request_id"], "req-1")
            self.assertEqual(fields["operation_id"], "op-1")
            self.assertEqual(fields["job_id"], "job-1")
            self.assertEqual(fields["user_scope"], "us***34")
            self.assertGreaterEqual(fields["duration_ms"], 0)
            self.assertGreaterEqual(elapsed_ms(), 0)
        self.assertEqual(current_context(), {"request_id": "", "operation_id": "", "job_id": "", "user_scope": ""})


if __name__ == "__main__":
    unittest.main()
