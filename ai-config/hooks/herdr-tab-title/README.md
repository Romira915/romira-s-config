# Herdr タブタイトル Hook

Claude Code と Codex の UserPromptSubmit Hook から共通の hook.py を呼び出し、セッションの最初の依頼を短いタブ名にします。

## 動作

- Herdr のペイン内で動作しているときだけ実行します。
- 対象タブは Hook 実行時に Herdr へ問い合わせて特定します。タイトル生成中にペインが別のタブへ移動した場合は rename を中止します。
  - Claude Code: 起動時の `HERDR_TAB_ID` はペインを移動しても更新されないため、現在のペイン情報から特定します。
  - Codex: 端末タイトルにセッション ID（先頭29文字。Codex が以降を省略するため）を含むペインから特定します。Codex の Hook は全ペイン共有の app-server daemon で動き、環境変数が daemon を起動したペインのものになる（[openai/codex#64518](https://github.com/openai/codex/issues/64518)）ためです。`ai-config/codex/config.toml` の `tui.terminal_title` に `thread-id` が必要です。該当するペインを1つに絞れない場合は何も変更しません。daemon を Herdr の外で起動した場合は、Hook に `HERDR_ENV` が渡らないため実行しません。
- 最初の依頼を、そのセッションで使っている Claude Code または Codex CLI に渡し、依頼の言語で短いタイトルを生成します。
- タイトル生成用に追加のモデル呼び出しがセッションごとに一度発生します。Claude Code では `--safe-mode`（CLAUDE.md・スキル・プラグイン・Hook・MCP を読み込まない）と Haiku を指定してツール無効、Codex では `--ignore-user-config`（`config.toml` を読み込まない）と `gpt-6-luna` を指定して読み取り専用で実行します。
- Herdr が付けた連番ラベル、またはこの Hook が以前に付けたラベルだけを変更します。手動で付けた別名は保持します。
- Herdr CLI や生成 CLI が使えない場合、JSON を読めない場合、タイトルを生成できない場合は何も変更せず終了します。

Hook の共通実装は `ai-config/hooks/<hook-name>/` に配置し、各エージェントの設定ファイルから呼び出します。この Hook の構成は次のとおりです。

- 実装・説明: `ai-config/hooks/herdr-tab-title/`
- ペインの特定（他の Hook と共有）: `ai-config/hooks/lib/herdr_pane.py`
- Claude Code の登録: `ai-config/claude-code/settings.json`
- Codex の登録: `ai-config/codex/hooks.json`
- Codex for Windows の登録: `ai-config/codex/hooks.windows.json`

Hook 本体は各ツールの hooks ディレクトリに `herdr-tab-title.py` として配置します。Mac・WSL・Windows のリンク設定は `romira-arcadia-ops` が管理します。

Claude Code と Codex の設定ファイルは、それぞれのホームディレクトリからこのリポジトリ内のファイルへリンクされています。

## 状態ファイル

Hook が最後に設定したタブ名とセッション ID を記録します。設定の正本はリポジトリ内に置き、実行時の状態は OS のユーザーデータ領域へ保存します。

- macOS / Linux: XDG_STATE_HOME が未設定なら ~/.local/state/romira-s-config/herdr-tab-title/
- Windows: %LOCALAPPDATA%/romira-s-config/herdr-tab-title/

## Codex の信頼確認

Codex は新しい Hook を実行する前に /hooks で定義の確認と信頼を求めることがあります。確認が済むまでは Hook を実行しません。
