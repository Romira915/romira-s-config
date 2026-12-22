# Herdr Codex セッション紐付け Hook

Codex の SessionStart Hook から、セッションを表示しているペインを特定し、Herdr 付属の `~/.codex/herdr-agent-state.sh` に正しい `HERDR_PANE_ID` を渡して実行します。

- Codex の Hook は全ペイン共有の app-server daemon で動くため、付属スクリプトを直接登録すると、daemon を起動したペインにすべてのセッションが紐付きます（[openai/codex#64518](https://github.com/openai/codex/issues/64518)）。
- ペインの特定方法と前提の設定は `ai-config/hooks/herdr-tab-title/README.md` の Codex の項と同じです。実装は `ai-config/hooks/lib/herdr_pane.py` を共有します。
- ペインを1つに絞れない場合や、付属スクリプトがない場合は何も報告しません。
- 登録は `ai-config/codex/hooks.json`、リンク先は `~/.codex/hooks/herdr-codex-session.py` です。Codex for Windows（`hooks.windows.json`）には登録していません。
