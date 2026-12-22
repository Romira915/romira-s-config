---
name: pr-jira-task
description: 個人の Jira (Read で個人情報ファイルから取得) に開発タスクを起票する。テンプレート規約 (本文カスタムフィールド, Why ベース背景, issue link 連結) に従う。新規チケット起票やまとめて子チケット作成の依頼に使う。
allowed-tools: ToolSearch, AskUserQuestion, Read, mcp__claude_ai_Atlassian_MCP__createJiraIssue, mcp__claude_ai_Atlassian_MCP__editJiraIssue, mcp__claude_ai_Atlassian_MCP__getJiraIssue, mcp__claude_ai_Atlassian_MCP__discover
argument-hint: '[親エピック key] [summary] — 引数なしで起動して対話的に詰めても可'
---

# pr-jira-task

個人の Jira インスタンスに **開発タスク** を起票する。Jira インスタンスのドメイン・projectKey・カスタムフィールド ID は個人情報のためスキル内に直書きせず、ランタイムで `~/.claude/personal.md` から読み込む。

## Instructions

### 0. 個人情報読み込み（必須・最初に実行）

`~/.claude/personal.md` を Read で読み、以下の値を取得する:

- `Jira cloudId`
- `Jira projectKey`
- `開発タスク issueTypeName`（および `issueTypeId`）
- `本文を入れるカスタムフィールド ID`（例: `customfield_XXXXX`、テナント固有）
- `Jira チケット URL プレフィックス`

`personal.md` の「スキル別デフォルト値」セクション → `pr-jira-task` 配下にこれらが集約されている。値が無い場合はユーザーに確認する（スキル内には直書きしない）。

### 1. 入力収集

既存チケットの追加作業として起票する場合は、元チケットの現在の状態と親エピックを取得する。新規PRの対象チケット選定は `pr` の「チケット確認」に従い、終了済みチケットの再利用で代用しない。

引数または対話で以下を集める。不足は `AskUserQuestion` で詰める。

| 項目 | 必須 | 内容 |
|---|---|---|
| 親エピック key | 任意 | 指定または適切な親がある場合に設定する。親がなければ省略する |
| summary | ✅ | チケットタイトル。1 行で「何のチケットか」がわかる粒度 |
| 概要 | ✅ | 1〜2 文で「何をするか」 |
| ゴール | ✅ | 箇条書き 2〜5 個の達成条件。STG/PROD など環境別の合格条件も含めて具体に |
| 背景 (Why) | ✅ | 「やる価値（ユーザー / プロダクトにとっての価値）」「やらないと何が起きるか」を 1〜2 段落。**事実羅列で済ませない** |
| 注意事項 | 任意 | スコープ外・既知の制約・運用注意 |
| 対象URL/スクショ | バグ修正時のみ | 変更対象のURL、画面の状態 |
| 関連チケット keys | 任意 | 配列。**Relates** で issue link を貼る |
| 外部参考リンク | 任意 | Slack / Confluence / Design Doc 等、**Jira UI からたどれないもののみ** |

### 2. 規約チェック（書く前に思い出す）

- **本文は customfield (personal.md の値) に書く**。標準 `description` は空のままにする
- **参考リンクに Jira UI で見える情報を書かない**（親エピック、関連 PR、関連子チケット等は Jira UI 右ペインや development integration で自動表示される）→ 代わりに issue link で連結
- **タイトルの接頭辞は変更対象で判断する**。ユーザーまたは対象プロジェクトが指定した分類に従い、バックエンドのリポジトリ変更、管理画面Actionのみの変更、両方の変更を区別する。取得方式が未確定なら、SQLのみと断定する接頭辞を付けない。固有の接頭辞・リポジトリ対応は作業時の指示やプロジェクト規約から取得する。
- **背景は Why ベース**（事実だけ列挙しない）
- **煽り強調マーカー禁止**（`【最重要】` `最大ポイント` `深刻化` 等）
- **編集者主張禁止**（根拠ない断定）
- 概要・ゴールは簡潔に、見て即わかる粒度

### 3. ドラフト確認

集めた情報からチケット ドラフト（概要・ゴール・背景・注意事項）をユーザーに見せ、起票前に確認を取る。

### 4. 起票

`mcp__claude_ai_Atlassian_MCP__createJiraIssue` を以下で呼ぶ（`<cloudId>` 等は personal.md から取得した値で置換）:

```
cloudId: <cloudId>
projectKey: <projectKey>
issueType: <開発タスクの issueTypeName>
parent: <親エピック key>  # 親がある場合のみ指定
summary: <summary>
fields:
  - id: <本文カスタムフィールド ID>
    value: <Markdown の本文>
```

`description` は渡さない。本文の値がエラーになった場合は、返された `repairHint` に従って値の形式を直す。エラー時は起票されていないことを確認してから再実行し、二重起票を避ける。

起票後に `getJiraIssue` を `fields: ["description", "<本文カスタムフィールド ID>"]` で呼び、本文カスタムフィールドに見出しとリストが反映され、`description` が空であることを確認する。

### 5. issue link 作成

リンク作成は直接のツールとして公開されていないため、`discover` で `createJiraIssueLink` の入力を確認し、関連チケットごとに `executeWrite` で実行する:

```
name: "createJiraIssueLink"
cloudId: <cloudId>
inputs:
  linkType: "Relates"
  inwardIssue: <起票したチケット key>
  outwardIssue: <関連チケット key>
```

`Relates` は双方向。明確な作業順依存があれば `Blocks` も検討する（`inwardIssue` が `outwardIssue` をブロックする向き）。リンク種別が不明なら `executeRead` の `listJiraIssueLinkTypes` で確認する。

### 6. 報告

起票結果を簡潔に報告:

```
[<key>](<URL プレフィックス><key>) 起票完了
Relates: <関連 key リスト>
```

## テンプレート構造（本文カスタムフィールドの中身）

```markdown
## 概要
<1〜2 文>

## ゴール
- <達成条件 2〜5 個>

## 背景
<Why（価値）>

<Why（やらないと何が起きるか）>

## 注意事項
- <スコープ外 / 制約>

## 参考リンク
- <Slack / Confluence / Design Doc>
```

`注意事項` は任意、`参考リンク` は外部リンクがある場合だけ書く。

`参考リンク` セクションを **Jira UI で見える情報（親エピック、子チケット、関連 PR）で埋めない**。それらは issue link または development integration に任せる。

## 既知のハマりどころ

- `description` 標準フィールドに本文を入れるとテンプレートフィールドが空になる。**必ず本文カスタムフィールドに書く**
- `description` に本文を書いてしまっても、`editJiraIssue` の `fields` で本文カスタムフィールドに移し、`description` に `""` を設定すれば直せる
- `parent` 指定で「リンクされた作業項目」として親エピックが自動表示される（description に書く必要なし）
