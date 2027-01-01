# MCP と Claude.ai コネクタのツール別アクセス管理

## Slack を読むだけにする

Claude Code で次のように依頼します。

    /claude-policy-advisor Slack の権限を監査して、検索とスレッド閲覧だけ許可する案を見せて
    /claude-policy-advisor Slack は投稿、予約、編集、削除、リアクション、招待も禁止して
    /claude-policy-advisor GitHub の Issue 作成だけ毎回確認にして

最初に既存設定と、/mcp の各サーバーで実際に公開されているツールを照合します。サーバー名は表示名と異なる場合があります。Claude Code が直接取得したコネクタの例は mcp__claude_ai_Slack__slack_read_thread です。実際の大文字・小文字を含む完全名を使います。ここに挙げた Slack 名は説明用の仮名です。

次は同梱の模擬データを使うデモです。設定や外部サービスは変更しません。

```bash
advisor="$HOME/.claude/skills/claude-policy-advisor/mcp_policy.py"
python3 -I "$advisor" audit --demo --read slack_search_messages --read slack_read_thread
```

| 操作例 | 模擬設定 | 提案 | 理由 |
|---|---|---|---|
| メッセージ検索、スレッド閲覧 | サーバー全体の allow | 個別 allow | 読み取りを確認済みと仮定 |
| 送信 | ask | deny | 承認しても送信しない要望 |
| 予約投稿、リアクション | allow | deny | Slack 上の状態が変わる |
| 削除 | deny | 維持 | 既存の保護を残す |
| 複合管理ツール | allow | deny | 読み取りに限定できない |

既存の広域 allow は管理者が確認し、個別許可に置換してください。スキルは既存の広域ルールを削除しません。サーバー全体に deny を指定すると、読取の個別 allow も拒否されます。

## 何を確認できるか

- scan はファイル内の MCP 関連ルール候補を列挙し、引数条件の値や秘密の内容は出しません。audit は一覧内のツールごとに deny → ask → allow で照合し、確認元、広域指定、条件付きルール、推奨を表示します。規則なしは自動許可を意味しません。
- 対象は macOS または Linux の標準管理ファイルと追加ディレクトリ、個人・共有・個別設定です。--managed で管理者から受け取った JSON を追加できます。MDM、サーバー配信、セッション設定、起動フラグ、パラメータ条件、OAuth、別の親設定、特殊な glob の効果までは再現できません。スクリプトは接続や認証を行いません。/mcp、/permissions、/status を確認してください。
- Claude.ai の組織設定で blocked は呼び出し不可、ask は Claude Code が直接取得するセッションで毎回確認です。Desktop のローカル・SSH では組織の ask が届かず通常の権限ルールになります。Claude.ai チャット自体の設定変更は組織側で行います。
- 同梱の松竹梅では allowedMcpServers が空で、利用者追加のサーバーを制限します。まず対象接続の許可を管理者に確認します。松・竹は個人ルールが無効です。管理者が配布したサーバー等には例外があります。別経路の同じサービス、同名の別実装にも注意します。

## ツール定義の入力

```bash
python3 -I "$advisor" scan
python3 -I "$advisor" audit --server my_slack --tool read_thread --tool post_message
```

ツール数が多い場合は、承認済みの tools/list 結果（全ページ統合済み）または /mcp から必要なメタデータだけを抜き出した個人用 JSON を使います。Slack 投稿本文やトークンは不要です。ファイルは共有リポジトリ外に置きます。

```json
{
  "server": "my_slack",
  "tools": [
    {"name": "read_thread", "annotations": {"readOnlyHint": true}},
    {"name": "post_message", "org": "blocked"},
    {"name": "upload_file"},
    {"name": "manage"}
  ]
}
```

org は実際の組織表示に応じ blocked / ask / normal / unknown で任意指定。未記入は unknown。tools/list の result.tools 形式では --server を追加します。完全名が曖昧になる二重アンダースコア入りのサーバーやツール、一部の記号、128文字超は自動処理の対象外です。別のサーバーは別々に診断します。説明文や readOnlyHint だけで自動許可しません。読み取りでも閲覧可能な DM、非公開チャンネルや添付がモデルに渡り得ます。

## 提案・適用・取り消し

```bash
inv="$HOME/slack-tools.json"
python3 -I "$advisor" audit --inventory "$inv"
python3 -I "$advisor" readonly --inventory "$inv" --read read_thread --export
python3 -I "$advisor" readonly --inventory "$inv" --read read_thread --local-rules
python3 -I "$advisor" set --inventory "$inv" --rule upload_file=deny --local-rules
```

- readonly は --read で確認済みとした短名だけを allow にして、それ以外を deny にします。複数なら --read を繰り返します。省略時は全件拒否の提案です。変更を示す名前や矛盾するアノテーションがあれば読取許可を止めます。名前による分類は推定です。提供元の仕様、実装、引数が許す操作と副作用を確認します。
- confirm は確認済み読取以外を ask、不明な複合操作は deny。off は一覧内全件を deny。set は --rule を繰り返し、短名ごとに allow / ask / deny / base を指定。allow は同じツールの --read も必要。base はスキルが追加したルールだけを解除します。
- --export は審査用の permissions 断片を標準出力へ出し、説明は標準エラーへ出します。設定全体と置換しないでください。--local-rules は個人ルールが利用できると確認できた場合のプレビューです。承認後に同じ引数へ --apply と表示された ID を追加して保存します。適用前に一覧・設定が変われば再確認します。適用後は audit で再診断してください。
- Changes require a Git worktree root and an untracked `.claude/settings.local.json`; `/usr/bin/git` must be available. Restore individual MCP rules with `set --rule <tool>=base` using a reviewed inventory and `--local-rules`, then the preview ID. Generic `undo` refuses MCP changes and `reset` preserves MCP rules.
- Missing or `unknown` organizational state permits audit/export and adding a deny rule only. Local `allow`, `ask`, and `base` operations stop, including when a previously valid preview is supplied. Review the actual organizational state before updating the inventory; do not substitute `normal` to bypass this check. Inventory labels are attestations, not live authorization checks.

## 未登録ツールの追加に備える

個別の deny は将来の新ツールには一致しません。提供元で読取専用の権限を用意できる場合はそれを優先し、組織のツール制御も使います。管理者用に、特定のサーバー名について確認済みの完全名以外を拒否する PreToolUse フック設定を生成できます。

```bash
python3 -I "$advisor" readonly --inventory "$inv" --read read_thread --guard
```

1. Claude Code v2.1.295 以降の onFailure 対応を確認します。生成内容は審査用です。管理者が mcp_guard.py を利用者が変更できない /opt/claude-policy-advisor/ に配置し、実際の信頼済み Python 3 の絶対パスを確認します。設定断片は既存の管理フックへ統合します。
2. 一致したツールは通常の権限判定を続行します。新規・未確認ツールや不正入力は拒否します。--read が空なら対象サーバーの全操作が拒否されます。入力内容は記録しません。配置不備もブロックの原因になるため、先にテスト端末で試します。
3. 対象は同じ接頭辞の PreToolUse 呼び出しです。名前だけでは発行元や実装の同一性を保証できません。承認済みサーバーの接続先、配布元、認証権限を固定し、別名や別の連携、サービスの直接 API、同じツール名の仕様変更を別途点検します。Claude.ai チャットなど別のクライアントにはこのフックは適用されません。

## 公式資料
- https://code.claude.com/docs/en/permissions#mcp
- https://code.claude.com/docs/en/mcp#organization-controls-on-connector-tools
- https://code.claude.com/docs/en/managed-mcp
- https://code.claude.com/docs/en/hooks#match-mcp-tools
