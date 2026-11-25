"""What the hook guarantees: a Japanese conversation cannot end a turn with English prose shown to the
user, while Japanese prose with technical terms, code, and explicit English requests pass."""
import importlib.util
import pathlib
import unittest

_spec = importlib.util.spec_from_file_location("hook", pathlib.Path(__file__).with_name("hook.py"))
hook = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(hook)


def user(text):
    return {"type": "user", "message": {"role": "user", "content": text}}


def tool_result():
    return {"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "content": "ok"}]}}


def assistant(text):
    return {"type": "assistant", "message": {"role": "assistant", "content": [{"type": "text", "text": text}]}}


ENGLISH_PROGRESS = "The tag build passed, and the ops PR was created. I'll update image_verify on that branch."
JAPANESE_REPORT = (
    "`v0.23.1-r3` のビルドと公開は終わり、ops PR #63 に `image_verify` の更新を入れました。\n"
    "- Actions: https://github.com/example/repo/actions/runs/1 → 成功\n"
    "- Hermes の replygate と factgate と formatgate を ansible-lint と unittest で確認しました。"
)


class VerdictTest(unittest.TestCase):
    def test_english_progress_note_in_a_japanese_turn_blocks(self):
        rows = [user("ビルドして"), assistant(ENGLISH_PROGRESS), tool_result(), assistant(JAPANESE_REPORT)]
        self.assertIn("The tag build passed", hook.verdict(rows, False))

    def test_english_final_report_blocks(self):
        rows = [user("報告して"), assistant("I built and published the image and updated the pull request with the new digests.")]
        self.assertIsNotNone(hook.verdict(rows, False))

    def test_japanese_report_with_technical_terms_passes(self):
        self.assertIsNone(hook.verdict([user("報告して"), assistant(JAPANESE_REPORT)], False))

    def test_code_blocks_are_ignored(self):
        text = "次のコマンドを実行しました。\n```\ngit commit -m 'Update the image digest and verify the files in CI'\n```"
        self.assertIsNone(hook.verdict([user("やって"), assistant(text)], False))

    def test_only_the_current_turn_is_checked(self):
        rows = [user("前の質問"), assistant(ENGLISH_PROGRESS), user("次の質問"), assistant("日本語で答えました。")]
        self.assertIsNone(hook.verdict(rows, False))

    def test_tool_results_and_meta_rows_do_not_start_a_turn(self):
        meta = {"type": "user", "isMeta": True, "message": {"content": [{"type": "text", "text": "Base directory for this skill"}]}}
        rows = [user("やって"), assistant(ENGLISH_PROGRESS), tool_result(), meta, assistant("完了しました。")]
        self.assertIsNotNone(hook.verdict(rows, False))

    def test_english_requested_by_the_user_passes(self):
        self.assertIsNone(hook.verdict([user("英語で返信文を書いて"), assistant(ENGLISH_PROGRESS)], False))

    def test_english_conversation_passes(self):
        self.assertIsNone(hook.verdict([user("Please build it"), assistant(ENGLISH_PROGRESS)], False))

    def test_second_stop_in_the_same_turn_is_not_blocked(self):
        rows = [user("ビルドして"), assistant(ENGLISH_PROGRESS)]
        self.assertIsNone(hook.verdict(rows, True))


if __name__ == "__main__":
    unittest.main()
