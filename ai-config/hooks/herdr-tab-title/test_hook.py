"""What the hook guarantees: title generation runs at most once per session and tab, even when it fails,
a later session can still name the tab, and a Codex title only goes to the tab showing that session."""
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
import herdr_pane

SESSION_A = "01a29d11-0723-7623-b0ba-d8c55aaaaaaa"
SESSION_B = "01a29d11-0778-7ba3-aa62-c7a57bbbbbbb"
SESSION_C = "01a29d11-0801-7cc3-bb62-d7a57ccccccc"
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


def codex_terminal_title(name, session_id):
    return f"{name} | {session_id[:29]}..."


class CodexTabSelectionTest(unittest.TestCase):
    def setUp(self):
        state_home = tempfile.TemporaryDirectory()
        self.addCleanup(state_home.cleanup)
        self.panes = [
            {"pane_id": "w1:p1", "tab_id": "w1:t1", "workspace_id": "w1", "terminal_title": codex_terminal_title("main", SESSION_A)},
            {"pane_id": "w2:p1", "tab_id": "w2:t1", "workspace_id": "w2", "terminal_title": codex_terminal_title("hackathon", SESSION_B)},
        ]
        self.tabs = {
            "w1:t1": {"tab_id": "w1:t1", "workspace_id": "w1", "label": "1"},
            "w2:t1": {"tab_id": "w2:t1", "workspace_id": "w2", "label": "1"},
        }
        self.summarize = mock.Mock(return_value="発言の振り返り")
        environment = {"HERDR_ENV": "1", "XDG_STATE_HOME": state_home.name, "LOCALAPPDATA": state_home.name}
        for patcher in (
            mock.patch.dict(os.environ, environment),
            mock.patch.dict(hook.SUMMARIZERS, {"codex": self.summarize}),
            mock.patch.object(herdr_pane, "PANE_TITLE_TIMEOUT_SECONDS", 0),
            mock.patch.object(hook, "current_pane", return_value=PANE),
            mock.patch.object(herdr_pane, "pane_list", side_effect=lambda: self.panes),
            mock.patch.object(hook, "tab_list", side_effect=lambda: [dict(tab) for tab in self.tabs.values()]),
            mock.patch.object(hook, "rename_tab", side_effect=self.rename),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)
        os.environ.pop(hook.NESTED_RUN_ENV, None)

    def rename(self, tab_id, title):
        self.tabs[tab_id]["label"] = title
        return True

    def submit(self, session_id):
        hook.handle_event("codex", {"session_id": session_id, "prompt": "発言を振り返って"})

    def labels(self):
        return [tab["label"] for tab in self.tabs.values()]

    def test_title_goes_to_the_tab_showing_the_session_not_the_inherited_pane(self):
        self.submit(SESSION_B)
        self.assertEqual(self.labels(), ["1", "発言の振り返り"])

    def test_no_tab_is_named_when_no_pane_shows_the_session(self):
        self.submit(SESSION_C)
        self.assertEqual(self.labels(), ["1", "1"])
        self.summarize.assert_not_called()

    def test_no_tab_is_named_when_several_panes_show_the_session(self):
        self.panes[0]["terminal_title"] = codex_terminal_title("main", SESSION_B)
        self.submit(SESSION_B)
        self.assertEqual(self.labels(), ["1", "1"])

    def test_no_tab_is_named_when_the_pane_switches_session_during_generation(self):
        def switch_session(prompt):
            self.panes[1]["terminal_title"] = codex_terminal_title("hackathon", SESSION_C)
            return "発言の振り返り"

        self.summarize.side_effect = switch_session
        self.submit(SESSION_B)
        self.assertEqual(self.labels(), ["1", "1"])

    def test_waits_until_the_session_appears_in_the_terminal_title(self):
        shown = self.panes
        not_yet_shown = [dict(pane, terminal_title="") for pane in shown]
        with (
            mock.patch.object(herdr_pane, "PANE_TITLE_TIMEOUT_SECONDS", 5),
            mock.patch.object(herdr_pane, "PANE_TITLE_POLL_SECONDS", 0),
            mock.patch.object(herdr_pane, "pane_list", side_effect=[not_yet_shown, shown, shown, shown]),
        ):
            self.submit(SESSION_B)
        self.assertEqual(self.labels(), ["1", "発言の振り返り"])


if __name__ == "__main__":
    unittest.main()
