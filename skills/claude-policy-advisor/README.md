# Claude Policy Advisor

第三者Skillの検査、通信拒否の診断、MCP権限の照合を行うSkillです。Python 3.10以上の標準ライブラリで動作します。Linux・macOS・WSL2が対象で、ローカル設定の変更には `/usr/bin/git` が必要です。

初期のsandbox設定を用途別に作る役割は `claude-code-hardening` に残し、このSkillは診断と変更管理を担当します。相互の実行時依存はありません。このフォルダだけを配置して利用できます。

## 利用例

> /claude-policy-advisor この第三者Skillを導入前に検査して。対象のコードは実行せず、根拠と未検査範囲を示して。

> /claude-policy-advisor PyPIへの通信拒否を診断して。設定変更はまだ行わないで。

> /claude-policy-advisor MCPの一覧を照合して、読み取りだけ許可する候補を作って。有効化せず、保存した候補の一致まで確認して。

`claude-code-hardening` の用途別選択、候補と有効化の分離、実効設定の確認、復旧手順を取り入れています。JSON候補は `scripts/candidate.py` の `plan → export → verify` で新規ファイルに保存・照合できます。既存の設定ファイルへは書き込みません。

**Claude実機で検証済みの版はありません。** `ARTIFACT_MATCH` はレビューした入力から作ったファイルとの一致であり、設定の安全性や実効権限の保証ではありません。実機確認には版・設定の継承元・合成データでの拒否試験が別途必要です。

| 資料 | 内容 |
| --- | --- |
| [SKILL.md](SKILL.md) | エージェント向け手順 |
| [用途の選択](references/scenarios.md) | 診断・候補生成・ローカル変更の使い分け |
| [操作と有効化](references/operations.md) | plan/export/verify、適用、復旧 |
| [第三者Skill](references/third-party.md) | 静的検査・承認記録・変更検知 |
| [通信](references/network.md) | 通信エラーの分類と最小変更案 |
| [MCP](references/mcp.md) | 権限照合・組織状態・個別の復元 |
| [制限](references/limitations.md) | 信頼境界、台帳、組織運用の限界 |
| [出典](references/sources.md) | 原案の由来と再配布・改変の確認 |
| [検証記録](evals/validation.md) | 自動テストと未実施の実機評価 |

## 検証

このフォルダ内で実行します。実際のClaude設定や認証情報を変更せず、一時領域の合成データを使います。Gitが必要です。

```sh
python3 -B -m unittest discover -s evals -p 'test_*.py' -v
```

組織状態が不明なMCPの許可・復元、Git追跡済み設定の変更、検出上限を超えたSkillの承認は停止します。個人用の承認台帳は独立した管理者承認の証明ではありません。Skillの配置だけでhookや保護設定は有効になりません。
