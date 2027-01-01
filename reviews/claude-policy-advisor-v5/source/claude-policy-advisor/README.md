# Claude Policy Advisor v5

社内の許可範囲に、プロジェクト別の一時的な拒否や確認を重ねて使います。管理設定の配布は行いません。対象は macOS、Linux、WSL2。Python 3.9 以上の標準ライブラリを使います。

この展開版にはローカル修正を適用しています。設定変更には `/usr/bin/git` とGit作業ツリーのルートが必要です。Git未管理の場所、サブディレクトリ、追跡済みの `.claude/settings.local.json`、Gitの検査失敗では停止します。プレビューと適用直前に検査し、リポジトリの識別情報もプレビューIDに含めます。Git初期化・追跡解除・除外設定の変更は自動で行いません。追跡外でも共有・同期されていないことは利用者が確認してください。

通信先とMCP識別子は各64件まで検出結果を保持します。65件目の異なる項目を検出すると `INCOMPLETE` と省略ありを報告し、承認を停止します。同じ項目の繰り返しは上限に加算しません。

MCPの組織状態が不明な項目は、許可・確認・復元のローカル適用を停止します。監査・申請用出力と拒否の追加は利用できます。承認台帳は個人のレビュー記録であり、同じユーザーが変更できる場合は独立した管理者承認の証明にはなりません。

## 第三者スキルの導入前診断と変更検知

`/claude-policy-advisor skill audit` で標準配置を点検します。未導入のスキルは、読み込み対象外のディレクトリで `skill scan` を実行します。対象のコードは実行しません。[審査手順と実行前チェックの有効化](THIRD_PARTY.md) を参照してください。承認台帳・実行前チェックは個別設定です。旧版の設定とフックを自動変更しません。

## 通信拒否の提案を追加

`/claude-policy-advisor network 直前のエラーを診断して` で手動診断できます。失敗時の自動提案には [NETWORK.md のフック設定](NETWORK.md) が必要です。ネットワーク診断は読み取り専用です。既存の管理ポリシーを緩和せず、ログの保存、通信、再実行を行いません。

## MCP と Claude.ai コネクタの診断を追加

`/claude-policy-advisor Slack の現在の権限を確認して、読み取りだけ許可する案を出して` で開始します。既存ルールの抽出、ツール単位の提案、変更プレビュー、管理者用の拒否ガードを追加しました。[使い方と Slack の例](MCP.md) を参照してください。reset は通信・固定ツールが対象で、MCPと第三者スキルの設定は維持します。MCPの復元は組織状態を再確認した一覧を使い、`mcp_policy.py set --rule ツール名=base` で行います。

## まず試す

1. ZIP を展開し、内容を確認してからフォルダごと `~/.claude/skills/claude-policy-advisor/` に配置します。直下に SKILL.md と switch.py があることを確認します。旧版のカスタム設定は別途保全してください。profiles の配布は別作業です。
2. 信頼済みプロジェクトの直下から Claude Code を開きます。個人設定の使用が許され、`.claude/settings.local.json` が Git 追跡外・共有対象外であることを確認します。手動作成時は Git の除外が必要です。
3. `/claude-policy-advisor status` で一覧を表示します。初回はすべて「基準」です。各通信先が実際に許可されているという意味ではありません。
4. たとえば `/claude-policy-advisor set github-api=off` で対象を確認し、`/claude-policy-advisor undo` で前回の変更を戻します。実行中の設定は /sandbox、/permissions、/status で確認してください。反映されない場合はセッションを再起動します。

| やりたいこと | スキルへの入力例 |
|---|---|
| パッケージ取得先を絞る | `/claude-policy-advisor only npm pypi` |
| PyPI だけ元に戻す | `/claude-policy-advisor set pypi=on` |
| GitHub API と Git HTTPS を止める | `/claude-policy-advisor set github-api=off git-https=off` |
| 検索を基準に戻し、Web 取得と curl を確認付きにする | `/claude-policy-advisor set search=on fetch=ask curl=ask` |
| 編集とテストに確認を追加し、push を止める | `/claude-policy-advisor set edit=ask tests=ask push=off` |
| 一つ前に戻す | `/claude-policy-advisor undo` |
| 通信・固定ツールの追加制限を戻す（MCPとスキル設定は維持） | `/claude-policy-advisor reset` |
| 次のセッションだけ PyPI を追加する案 | `/claude-policy-advisor session pypi` |
| 未登録の接続先を都度確認する案 | `/claude-policy-advisor session --prompt-unlisted` |
| 管理者向けに社内 npm と PyPI を選択 | `/claude-policy-advisor bundle take corp-npm corp-pypi` |

「GitHub API だけ止めたい」などの日本語でも指定できます。

## ON と OFF の意味

- OFF は catalog.json 内の宛先とポートを sandbox.network.deniedDomains に追加します。ON はスキル自身が追加した拒否を解除します。別の設定による拒否は残ります。管理者が許可していない宛先は ON でも利用できません。
- only はカタログ内の指定外グループを拒否します。カタログ外、異なるポート、別名、別の通信経路を遮断する機能はありません。例として git-https は github.com:443 のみで、SSH や API は別です。local-api は localhost と 127.0.0.1 の 3000 番です。ポートの待受許可は付与しません。
- 会社が特定ホストだけを許可する場合は管理側で allowManagedDomainsOnly と strictAllowlist を有効にし、allowedDomains と WebFetch のドメイン許可を確認します。管理設定の配列は結合し得ます。すべての管理ソースを確認してください。ローカルの OFF は利用者自身が解除できる利便機能です。
- search、fetch、curl、wget、commit、push、pr、edit、tests は off / ask / on に対応します。on は元のルールに戻ります。ask は確認ルールを追加します。既存の deny が優先されます。個人ルールが無効なら管理者に申請します。tests は npm test と npm run lint、pr は gh pr create が対象です。コマンドの別形式、スクリプト内部、別ツールの動作までは制限できません。edit はファイル編集ツールの制御で、シェルの全書き込みを止めません。
- WebSearch、WebFetch、MCP、フック、Claude 本体の通信は、Bash Sandbox の拒否だけでは制御できません。Sandbox 自体、認証情報、管理ロック、危険操作の承認省略は切り替え対象外です。

## プレビュー・変更・復旧

スキルから書き込めない場合は、端末所有者が許可された環境で次を実行できます。管理ポリシーが禁じる変更は申請してください。

```bash
advisor="$HOME/.claude/skills/claude-policy-advisor/switch.py"
python3 -I "$advisor" status
python3 -I "$advisor" set github-api=off
```

最後に表示された `--apply` と ID を同じコマンドに追加すると保存されます。ID は対象と差分を照合するためのもので、権限認証には使いません。ツール切り替え時と、その取り消し時には個人ルールの有効性を確認して `--local-rules` を付けます。

- 設定は本人所有の .claude/settings.local.json のみ。通常の厳密な JSON で 1 MiB 以下が条件です。保存時は改行・インデントを整え、同じディレクトリの一時ファイルから置換します。権限は 0600。初回に自動作成した場合、reset 後は空の JSON が残ります。共有書込ディレクトリ、シンボリックリンク、ハードリンクは対象外です。
- 個人の記録は ~/.claude-policy-advisor/ に保存します。スキルが追加した項目と設定ファイルの指紋を保持し、既存の設定本文は複製しません。undo は直前の1回だけです。戻した直後の undo はその逆操作です。MCPまたはスキル設定が変わる undo は停止するため、専用の復元操作を使います。reset はファイル全体を復元する機能ではありません。
- 外部変更の検出時は自動操作を停止します。再同期するには、管理者と追加項目の出所を確認し、変更前の内容を復旧してから reset します。復旧できなければ、プロジェクトの絶対パスの SHA-256 に対応する記録を非公開領域に退避し、現状を新基準として扱います。以前の拒否は残るため個別に確認してください。カタログや版を変更する前は旧版で reset してください。同時編集は避けてください。
- プロジェクトとホームディレクトリは本人が管理するローカルファイルシステムを使います。WSL は Linux 側の作業ツリーを推奨します。信頼できない作業ツリーでは実行しません。

## セッションだけの追加

管理側が許可する端末で、既存の拒否がなく、承認済みの接続先に限り、通常の端末から次のように起動します。

```bash
advisor="$HOME/.claude/skills/claude-policy-advisor/switch.py"
options=$(python3 -I "$advisor" session pypi) && claude --settings "$options"
```

この JSON は次の起動に使います。既存の許可先に PyPI を追加し strictAllowlist を有効にします。既存の許可は残ります。現在のセッションは変わりません。会社が allowManagedDomainsOnly を有効にしている場合は追加できません。

未登録先の個別確認を希望する場合は `session --prompt-unlisted` を指定します。手動の権限モードと strictAllowlist=false を提案します。未登録先が必ず確認付きで通る保証はありません。適用されるいずれかの設定で strictAllowlist=true、または会社が allowManagedDomainsOnly=true の場合は拒否が続きます。承認ダイアログで永続許可を選ぶと別途設定が残ることがあります。

## 管理者向けの基準案

| 区分 | 対象 | 初期設定 |
|---|---|---|
| 松 matsu | 送信承認済みの機密開発、隔離環境 | 編集・テスト確認、外部 Web・push 拒否、シェル許可先は空 |
| 竹 take | 社内開発 | 社内 npm、Web 検索可、取得・curl・テスト・push は確認 |
| 梅 ume | 公開教材、信頼済み OSS | 公式 npm、Web 検索可、固定テスト許可、取得・curl・push は確認 |

v1 より松の編集・シェル実行や竹の Web 利用を広げた試行案です。旧ポリシーに自動適用しないでください。機密の検索語や実データの送信を防げない環境では検索を拒否してください。会社がモデル送信を禁じた情報は全区分で対象外です。CI・保護ブランチ・認証の分離を併用してください。

3案とも通信先は管理者が固定します。松・竹では個人の権限ルールも制限し、梅では追加を許容します。竹の .example ドメインは仮です。catalog.json と配布案の両方を実際の社内ホストに揃えてください。ホストとポートはグループ間で重複させません。管理者は次のコマンドで配布候補を標準出力へ生成できます。

```bash
python3 -I switch.py bundle take corp-npm corp-pypi
python3 -I check.py take /etc/claude-code/managed-settings.json
python3 -I test_switch.py
python3 -I test_mcp.py
python3 -I test_network.py
python3 -I -B test_skill.py
```

bundle は同梱の区分案に指定したグループの全宛先を設定します。追加方式ではないため、区分のみなら空リストになります。現行の組織設定とは必ず差分を確認してください。check.py は同梱の単一基準ファイルと比較し、配列順を除く一致は 0、差異は 1、判定不能は 2 です。配布候補に合わせて比較基準も管理してください。

macOS は /Library/Application Support/ClaudeCode/managed-settings.json、Linux・WSL2 は /etc/claude-code/managed-settings.json が基本です。Windows ポリシーの継承有無も確認します。ネイティブ Windows は本案の Sandbox 必須条件を満たしません。

Read・Edit の拒否は Sandbox に自動反映されるため固定パスの重複を整理しました。ホーム以外の開発ディレクトリ、WSL マウント、OS ごとのワイルドカードの差は別途確認します。実機でダミーの機密ファイル、社内試験用ホストの ON/OFF、既存拒否の維持、再起動後の動作、業務テスト成功率を確認してから配布します。

## 公式資料
- https://code.claude.com/docs/en/settings-reference
- https://code.claude.com/docs/en/sandbox-admin-config
- https://code.claude.com/docs/en/managed-settings
- https://code.claude.com/docs/en/permissions
- https://code.claude.com/docs/en/skills
