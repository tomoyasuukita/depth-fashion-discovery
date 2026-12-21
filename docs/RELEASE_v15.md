# DEPTH v1.5 本番反映 判断材料

作成: 2026-12-21 / 状態: 承認待ち（GitHub接続・テスト環境確認が前提）

## 変更差分

- `app.py`（+122/-17）: 商品推薦セクション追加、コンセプト表記更新、
  `DEPTH_ANALYTICS=off` によるログ停止、Supabaseエラーの非表示化、
  `use_container_width` 廃止対応
- 新規: `taste_dna.py`（10軸エンジン・公開ゲート）、`products.csv`（20件）、
  `pages/`（About/Privacy/Disclosure/Contact）、`tests/`（7件）、
  `.github/workflows/ci.yml`、`scripts/catalog_report.py`、`docs/` 一式、`.gitignore`
- 既存ファイル（entities.csv / relationships.csv / supabase_setup.sql /
  recommendation_engine_v02.py）は無変更。Supabaseスキーマ変更なし。
  既存イベント名・insert処理は維持（`returning="minimal"` のまま）。

## テスト結果（2026-12-21 ローカル）

- pytest 7件通過（分類・ゲート・カタログ整合性・分類ミックス）
- Streamlit AppTest: 初期表示、WTAPS選択（DESCENDANT/meanswhile/A.PRESSE維持）、
  商品保存まで例外なし
- カタログ検査: 20件全てpublishable、CORE9/NEAR6/DISCOVERY5、問題なし
- 未実施: テスト環境（Streamlit）での実機モバイル確認、CI実行

## 残課題・リスク

- 商品画像なし（権利取得までテキスト中心）。価格は非表示（listing確認まで）
- FIND IT のクリックは外部遷移のため現行ログに残らない（送客率測定は要工夫）
- 保存はセッション内のみ（永続化は個人情報方針と合わせて別途判断）
- Streamlit Community Cloud の商用・個人情報規約は収益化段階で再確認

## 復旧方法

- 本番反映は `depth-v15-test` → `main` のマージのみ。問題があれば
  マージコミットを revert すれば v0.7.2 に戻る。DB変更がないため
  データ復旧は不要。行動ログは既存テーブルに追記されるのみ。

## 承認をお願いする事項

1. テスト環境確認後、v1.5 を main へ反映してよいか
2. （別途）Awin等アフィリエイト正式申請に進んでよいか
