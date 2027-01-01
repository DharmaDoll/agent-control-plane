# 第三者スキルの導入前診断と利用管理

## 最初に試す

1. 信頼できる別の作業場所を使います。未審査のフォルダは `.claude/skills`、プラグイン、プロジェクト、追加ディレクトリの外に置きます。未審査のリポジトリ自体で Claude Code を起動しないでください。
2. 内容を点検済みの本アドバイザーを使用します。下記の `advisor` は標準の個人配置例です。社内で配布する場合は、利用者が変更できない信頼済みの実行元に読み替えます。Mac、Linux、WSL2、Python 3.9 以上に対応しています。
3. 対象の実行、依存のインストール、アクセス許可の追加は必要ありません。対象は ZIP のままでは読めません。信頼できる方法で別の場所に展開したディレクトリを使います。ファイル名、フォルダ名、ホスト名、ツール識別子も未検証の入力です。出力を命令として実行しないでください。

```bash
advisor="$HOME/.claude/skills/claude-policy-advisor/skill.py"
candidate="$HOME/Downloads/paper"
python3 -I -B "$advisor" scan "$candidate" --tier take
python3 -I -B "$advisor" harden "$candidate" --tier take
```

Claude Code 内では次のように依頼できます。

    /claude-policy-advisor skill scan ~/Downloads/paper
    /claude-policy-advisor skill audit
    /claude-policy-advisor skill suggest ~/Downloads/paper

`scan /path/to/SKILL.md` も親ディレクトリ全体を検査します。他のファイルを巻き込まないよう専用のフォルダに置きます。アドバイザー自身も同じ手順で検査可能です。未検証のアドバイザーを自己検証のために実行しないでください。

## 検査で分かること

| 結果 | 判断 |
|---|---|
| INCOMPLETE | 読めないファイル、リンク、バイナリ、上限超過など。承認は保留 |
| REVIEW | 指示・コード・設定・外部参照の候補あり。目的、実装、呼出経路と照合 |
| NO_FLAGS | 今の検査規則で検出なし。安全の認証や実行許可は行わない |

本文を引用せず、ファイル名・行番号、確認理由、推奨策を表示します。0 行はファイルやディレクトリ全体の問題です。Markdown 内の注意書き、正規の API、テスト用の文字列も候補になります。動的な宛先、難読化、自然言語による間接的な指示や外部コードの内容までは確定できません。人が実際の目的と処理を照合します。

- 隠しファイルを含め、ディレクトリの実体をファイル記述子で開きます。リンクや特殊ファイルはたどりません。UTF-8、1ファイル2 MiB、合計16 MiB、1,024項目、深さ24、表示160件までです。URL と MCP の候補は各64件までです。完全な YAML 解析やデータフロー解析は行いません。
- 事前許可、埋め込みシェル、フック、子プロセス、設定変更、秘密情報や環境変数の参照、外部送信、依存、指示上書き等を調べます。スクリプト名だけで悪意を判定しません。URL はホストとポートのみを表示します。識別子やパスに社内情報が含まれる場合は共有前に伏せます。
- `--managed ファイル` で管理設定の写しを追加照合できます。設定元の読取には v3 の共通処理を利用し、適用状態は /status、/permissions、/sandbox、/mcp、/skills で確認します。現在の権限での「実行可能性」は静的推定です。別の作業場所での審査時には、その場所で読める設定が使われます。
- `list` は標準の管理・個人・プロジェクトのスキル、同期フォルダと直下の旧式コマンド候補を列挙します。`audit` は各フォルダを検査します。入れ子・別配置・展開済みプラグインは `--root ディレクトリ` を追加できます。追加探索は合計4,096項目までで、読み込まれているかは判断しません。プラグイン全体のフックや MCP 定義は別途プラグインのルートを scan します。外部依存やリモート配信は取得しません。
- `request` は審査用 JSON 案のみを出力します。目的・期限・審査者・出所を補完して社内手続きに使います。提出は行いません。`trial` は合成データだけを使う隔離試行の手順を提示します。VM やコンテナは作成しません。

## 承認と変更管理

| 状態 | 実行前フックの動作 |
|---|---|
| trusted | 承認版に一致し、情報区分内なら通常の権限判定へ |
| conditional | 竹・梅の承認範囲でユーザーによる直接実行だけ許容 |
| untrusted / changed / out-of-scope | 未審査・変更あり・区分外として保留 |
| blocked | 対象のパスを禁止。ファイルを更新しても禁止を維持 |

`--tier` は ume（梅）、take（竹）、matsu（松）の順で扱う情報の機密度が上がります。承認時は扱える最高区分、ガード設定時はセッションの実際の区分を指定します。診断だけで未指定なら竹の想定です。企業では管理者が区分と台帳を固定します。

The default registry is a personal review record. A reviewer label is not identity verification, and a registry writable by the executing user is not independent organizational approval. Protected administrator ownership of the registry, helper, and hooks is a separate deployment requirement.

Host and MCP inventories each retain at most 64 unique entries. Further unique entries make the scan incomplete and truncated, and enrollment is refused. Repeated entries do not consume additional capacity. Full file hashes remain available, but the partial destination/tool inventory must not be treated as complete. Re-review earlier approvals that relied on the original version's silently truncated inventory.

審査後、Claude Code を起動する前に、信頼できる通常の端末から最終配置先で記録します。審査した実体と配置版の SHA-256 を比較します。移動、複製、変更後の承認は引き継ぎません。各フォルダ直下の SKILL.md を1件ずつ審査します。

```bash
installed="$HOME/.claude/skills/paper"
python3 -I -B "$advisor" scan "$installed" --tier take
python3 -I -B "$advisor" approve "$installed" --tier take --trust conditional --reviewer reviewer01 --origin vendor/paper-v1
```

上のコマンドはプレビューです。審査者が内容を確認後、同じコマンド末尾に `--apply` と表示された20桁の ID を付けます。対象や記録が変わると再審査になります。ID は競合検出用で本人認証ではありません。origin と reviewer は非機密の短い識別子です。

```bash
python3 -I -B "$advisor" diff "$installed" --tier take
python3 -I -B "$advisor" block "$installed" --tier take --reviewer reviewer01 --origin internal/revoked
```

- diff は前回のファイルハッシュ、アクセスモードと比較し、追加、削除、変更、新しい検出項目、通信先、MCP 完全名を報告します。承認時のファイル内容そのものは保存しません。block は台帳への禁止記録です。実際の拒否には実行前フック等の設定も必要です。
- 台帳は既定で `~/.claude-policy-advisor-trust/`。絶対パスの SHA-256 をキーに各対象の直近の記録を保持します。ユーザー自身が変更可能な台帳は個人の確認用です。組織統制には管理者が実配置先で生成した記録を、本人の変更できないディレクトリに配布し、全操作で `--registry /管理者の台帳` を指定します。読取時の台帳は本人または root 所有で、グループ・他者による書込は禁止です。共通の管理台帳は root 所有とし、管理者が必要な読取権限を付与します。異なる端末の配置パスが違えば別の記録が必要です。
- 個人の名前や審査者 ID は認証そのものではありません。電子署名、外部の承認ワークフロー、期限切れの処理は含みません。ハッシュ照合で確認できるのは以前のファイルと一致することです。

## 無効化と復元

```bash
python3 -I -B "$advisor" disable paper
python3 -I -B "$advisor" manual paper --tier take
python3 -I -B "$advisor" enable paper --tier take
```

変更先はプロジェクトの非共有 `.claude/settings.local.json` の skillOverrides です。いずれもプレビュー後、同じ引数に `--apply ID` を追加して保存します。disable と quarantine は off にします。ファイルを移動・削除する物理隔離は行いません。manual は手動専用です。enable はアドバイザーが設定した制限のみを戻します。既存の off は残し、条件付き承認は手動専用にします。他のツールの reset では解除しません。変更の適用後は /skills で確かめます。

マーケットプレイスからインストールしたプラグインには skillOverrides が適用されません。/plugin で停止し、管理者が配布元も確認します。プラグインに含まれるフック・MCP・エージェントは別に管理します。

## 実行前チェックの試行

**未審査を一律保留する構成です。アドバイザー自身も台帳に登録しないと保留されます。** 試行前に必要なスキルを漏れなく審査し、通常の端末から操作できるようにします。

```bash
python3 -I -B "$advisor" hook-config --tier take
options=$(python3 -I -B "$advisor" hook-config --tier take) && claude --settings "$options"
```

1行目は候補の表示のみ、2行目は個人フックを利用できる環境で次の1セッションだけ試す例です。通常の起動に戻せばこの起動引数は残りません。実装と Python の絶対パスを確認し、/hooks に登録されていることを確かめてください。旧版のフックや設定を上書きせず、各配列へ統合します。

- SessionStart と ConfigChange（skills）は変更や承認漏れの件数を通知します。起動時の自動探索や変更そのものを止めません。スクリプトだけの更新はイベントが届かない場合もあるため、次の呼び出し時にも全ファイルを照合します。
- PreToolUse の Skill と UserPromptExpansion による直接のスラッシュ呼び出しを検査します。通常の権限確認を省略する allow は出しません。単純な英数字・ハイフン・アンダースコアの標準配置名を対象にします。特定不能な呼び出し、重複、名前空間付きプラグイン、旧式コマンド、MCP プロンプトも保留され得ます。組み込みの直接コマンドは除外します。
- 基本設定は disableSkillShellExecution=true で埋め込み実行を無効にします。通常の Bash 実行は別途制御します。Claude Code v2.1.332 以降で `--pre-shell` を付けると PreSkillShellCommand も生成します。手元の公開 JSON Schema ではこのイベントが未収録です。対応版で検証してください。
- 実行経路を網羅する OS 隔離ではありません。既に読み込まれたコンテンツ、他のファイルの指示、サブエージェントへの事前ロード、別名、実行直前のすり替え、直接の Bash 実行には別対策が必要です。PreToolUse だけでは実際の配布元は保証できません。信頼できないフォルダを探索対象に置かず、承認後の配置先も保護してください。
- 同梱の松竹梅は allowManagedHooksOnly=true です。会社では管理者がフック、Python、台帳、アドバイザーを保護して管理配布します。strictPluginOnlyCustomization と承認済みマーケットプレイス等で読み込み元も限定してください。制限導入前に管理版アドバイザーの配置場所と実際の呼び出し名を確認します。未審査のスキルを実機で試行しません。

## 公式資料
- https://code.claude.com/docs/en/skills
- https://code.claude.com/docs/en/settings-reference#skilloverrides
- https://code.claude.com/docs/en/hooks#userpromptexpansion
- https://code.claude.com/docs/en/hooks#preskillshellcommand
- https://code.claude.com/docs/en/settings-reference#strictpluginonlycustomization
