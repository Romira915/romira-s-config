"""What the hook guarantees: title generation runs at most once per session and tab, even when it fails,
and a later session can still name the tab."""
import importlib.util
import os
import pathlib
import subprocess
import tempfile
import unittest
from unittest import mock

_spec = importlib.util.spec_from_file_location("hook", pathlib.Path(__file__).with_name("hook.py"))
hook = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(hook)

PANE = {"pane_id": "w1:p1", "tab_id": "w1:t1", "workspace_id": "w1"}


class TitleGenerationTest(unittest.TestCase):
    def setUp(self):
        state_home = tempfile.TemporaryDirectory()
        self.addCleanup(state_home.cleanup)
        self.tab = {"tab_id": "w1:t1", "workspace_id": "w1", "label": "1"}
        self.summarize = mock.Mock()
        environment = {"HERDR_ENV": "1", "XDG_STATE_HOME": state_home.name, "LOCALAPPDATA": state_home.name}
        for patcher in (
            mock.patch.dict(os.environ, environment),
            mock.patch.dict(hook.SUMMARIZERS, {"claude": self.summarize}),
            mock.patch.object(hook, "current_pane", return_value=PANE),
            mock.patch.object(hook, "tab_list", side_effect=lambda: [dict(self.tab)]),
            mock.patch.object(hook, "rename_tab", side_effect=self.rename),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)
        os.environ.pop(hook.NESTED_RUN_ENV, None)

    def rename(self, tab_id, title):
        self.tab["label"] = title
        return True

    def submit(self, session_id):
        hook.handle_event("claude", {"session_id": session_id, "prompt": "不具合を直して"})

    def test_failed_generation_is_not_repeated_in_the_same_session(self):
        self.summarize.return_value = None
        self.submit("a")
        self.submit("a")
        self.assertEqual(self.summarize.call_count, 1)

    def test_timed_out_generation_is_not_repeated_in_the_same_session(self):
        self.summarize.side_effect = subprocess.TimeoutExpired("claude", 20)
        with self.assertRaises(subprocess.TimeoutExpired):
            self.submit("a")
        self.submit("a")
        self.assertEqual(self.summarize.call_count, 1)

    def test_next_session_names_the_tab_after_a_failure(self):
        self.summarize.return_value = None
        self.submit("a")
        self.summarize.return_value = "不具合の修正"
        self.submit("b")
        self.assertEqual(self.tab["label"], "不具合の修正")

    def test_next_session_can_replace_its_own_title_after_a_failure(self):
        self.summarize.return_value = "最初の題名"
        self.submit("a")
        self.summarize.return_value = None
        self.submit("b")
        self.summarize.return_value = "次の題名"
        self.submit("c")
        self.assertEqual(self.tab["label"], "次の題名")


if __name__ == "__main__":
    unittest.main()
