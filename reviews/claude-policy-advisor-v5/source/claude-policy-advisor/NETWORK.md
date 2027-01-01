# 通信拒否時のサジェスト

## 使い始める

ZIP の claude-policy-advisor フォルダを確認し、~/.claude/skills/claude-policy-advisor/ に配置します。旧版の社内向け catalog.json や配布設定は保全してください。

**手動診断** は Claude Code で次のように依頼します。

    /claude-policy-advisor network 先ほどの pip の通信拒否を調べて
    /claude-policy-advisor network session files.pythonhosted.org:443

**自動診断** はスキルの配置に加えてフックの登録が必要です。個人のフックが許可された環境で、信頼済みの Python 3 を使い、プロジェクト直下の通常のターミナルで次を実行します。

```bash
advisor="$HOME/.claude/skills/claude-policy-advisor/network.py"
options=$(python3 -I -B "$advisor" hook-config) && claude --settings "$options"
```

この起動だけフックを追加します。信頼確認が出たら対象コマンドと絶対パスを確認します。/hooks で PostToolUseFailure を確認します。終了後、通常の方法で起動すればこの指定は残りません。

**会社配布の場合** は、同梱の3案すべてが allowManagedHooksOnly=true です。個人の起動オプションではフックを有効化できません。管理者が利用者に変更できない場所にスキルのファイル一式とカタログを配置し、配布先で network.py hook-config の出力を取得します。信頼済み Python とスクリプトの絶対パスを点検し、管理設定の hooks.PostToolUseFailure 配列に追記してください。既存フックの保持、exec 形式の args 対応、対象版、再起動後の /hooks での登録を確認してください。管理ロックの解除は不要です。停止時には追加した項目だけを取り除きます。

## どう動くか

Bash、PowerShell、Monitor で実行開始後に失敗したとき、PostToolUseFailure の error をローカルで解析し、additionalContext に対処候補を返します。Claude が会話で提案する仕組みです。専用ポップアップの表示はありません。エラーは形式が一定でないため、ホストやポートが判明しない場合は /sandbox での確認を促します。失敗がフックに届かないときは手動診断を利用してください。

| 状況 | 提案 |
|---|---|
| 会社の許可先にない、仮の社内宛先、未登録のホストやポート | 承認済みミラーの利用、必要なら申請案。申請は未送信 |
| deniedDomains / WebFetch の拒否 | 設定元を表示。allow の追加では解消しない旨を提示 |
| 本スキルによる OFF が確認できる | グループの復元プレビュー。併せて戻る宛先も表示 |
| 許可リスト外の明示的なエラーで登録済みの宛先 | 承認後の1セッション用候補。プロジェクトの許可設定が有効なら追加案も提示 |
| すでに許可が見つかる | プロキシ、リダイレクト先、実効設定を再確認 |
| CONNECT 403 のみ | Sandbox と組織プロキシのどちらかを確かめる。許可追加は保留 |
| DNS・TLS・認証・レート制限・接続拒否・タイムアウト | 手動診断で切り分け。自動フックは通常のエラーには介入しない |

権限判定で実行前に拒否されたケース、正常終了扱いのコマンド、WebFetch、MCP の独自通信にはこのフックは対応しません。自動診断はすべての接続を監視するものではありません。Claude Code が返す情報が不足する場合は、エラー原文全体を共有せず拒否先と理由だけを確認します。

## 動作例

標準入力を使うと実際の通信なしで確認できます。

```bash
printf '%s\n' 'Connection blocked by network allowlist: files.pythonhosted.org:443' | python3 -I -B "$advisor" diagnose
python3 -I -B "$advisor" diagnose --reason policy --endpoint files.pythonhosted.org:443 --managed "$HOME/.claude/skills/claude-policy-advisor/profiles/take.json"
```

後者は同梱の竹の管理ポリシーを加えた模擬診断です。--managed は実ファイルと追加で照合するための引数です。--json で機械可読の結果も取得できます。--reason はエラー理由を確認済みの場合に限り使います。通常の HTTP 403 を policy として扱わないでください。

### 選択後の操作

- **一時許可** は登録済みのホストとポートの1件だけを次回セッションに追加します。例示のコマンドは業務許可と組織の適用状況を別途確認した後に使います。既存の許可を残し、Sandbox と strictAllowlist を有効にします。現在のセッションは変えません。
- **プロジェクトで継続利用** は project で追加案を生成します。生成結果は JSON 断片で、永続設定には書き込みません。既存の .claude/settings.local.json を置換せず、審査後に該当する配列へ統合してください。strictAllowlist などによりプロジェクトの許可が無視される構成では生成を保留します。
- **グループの復元** は既存の set pypi=on などで確認・適用します。他者や他の設定で追加した拒否は解除しません。
- **管理者申請** は確認済みの接続先、ポート、目的、送信するデータ、情報区分、必要期間、責任者、代替手段を記載します。拒否先が承認済みであることをログだけで判断しないでください。
- **変更しない** 場合は操作不要です。

```bash
# 必要な方だけを実行する
options=$(python3 -I -B "$advisor" session --endpoint files.pythonhosted.org:443) && claude --settings "$options"
python3 -I -B "$advisor" project --endpoint files.pythonhosted.org:443
```

## 診断の境界

ローカルから読める管理・ユーザー・プロジェクト・個別ファイルとスキルの変更記録を静的に照合します。MDM、サーバー配信、別セッションの CLI 指定、実際の社内プロキシや FW の状態を確定することはできません。/status、/sandbox、/permissions で確認してください。実効判定は Claude Code と組織側が行います。

診断処理は外部通信、コマンド再実行、ログ保存、設定の自動変更を行いません。tool_input.command と履歴ファイルを解析せず、失敗時のフック出力には原文、認証情報、URL パス、クエリ、未登録ホスト名を転記しません。Claude Code 本体の記録や元のエラーの取り扱いは別です。コードやカタログは信頼済みの場所で管理してください。

## 公式資料

- https://code.claude.com/docs/en/hooks#posttoolusefailure
- https://code.claude.com/docs/en/sandbox-troubleshooting#connection-blocked-by-network-allowlist
- https://code.claude.com/docs/en/sandbox-admin-config
- https://code.claude.com/docs/en/settings-reference#allowmanagedhooksonly
