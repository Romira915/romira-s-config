"""What the hook guarantees: a Codex session is reported only for the pane showing it,
and the original event reaches Herdr's own report script unchanged."""
import importlib.util
import json
import os
import pathlib
import tempfile
import unittest
from unittest import mock

_spec = importlib.util.spec_from_file_location("session_hook", pathlib.Path(__file__).with_name("hook.py"))
hook = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(hook)

EVENT = json.dumps({"hook_event_name": "SessionStart", "session_id": "session-b"})


class SessionReportTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.report = pathlib.Path(directory.name) / "report"
        script = pathlib.Path(directory.name) / "herdr-agent-state.sh"
        script.write_text(f'{{ echo "$1 $HERDR_PANE_ID"; cat; }} > "{self.report}"\n')
        for patcher in (
            mock.patch.dict(os.environ, {"HERDR_ENV": "1", "HERDR_PANE_ID": "w1:p1"}),
            mock.patch.object(hook, "report_script", return_value=script),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_reports_the_pane_showing_the_session_not_the_inherited_pane(self):
        with mock.patch.object(hook, "codex_pane", return_value={"pane_id": "w2:p1"}):
            hook.report_session(EVENT)
        self.assertEqual(self.report.read_text(), f"session w2:p1\n{EVENT}")

    def test_reports_nothing_when_the_pane_is_unknown(self):
        with mock.patch.object(hook, "codex_pane", return_value=None):
            hook.report_session(EVENT)
        self.assertFalse(self.report.exists())


if __name__ == "__main__":
    unittest.main()
