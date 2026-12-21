# DEPTH テスト環境の作り方（本番と分離）

前提: `depth-v15-test` ブランチがGitHubにpush済みであること。

## 手順（運営者操作・約3分）

1. https://share.streamlit.io/ にGitHubアカウントでログイン
2. 「Create app」→ リポジトリ `tomoyasuukita/depth-fashion-discovery`、
   ブランチ `depth-v15-test`、メインファイル `app.py` を選択
3. App URL は本番と別の名前にする（例: `depth-v15-test`）
4. 「Advanced settings」→ Secrets に以下だけ入れる（本番Supabaseのキーは入れない）:

```toml
[depth]
analytics = "off"
```

5. Deploy。起動後、URLをモコに共有する

## 確認項目（モコが実施）

- 初期表示で商品推薦（CORE/NEAR/DISCOVERY）が表示される
- ブランド選択で既存推薦が退行していない
- 保存・FIND IT（公式ページ遷移）が動作する
- モバイル幅で崩れない
- 本番Supabaseにテストログが混入しない（analytics=off）

## 注意

- テストアプリは需要検証用。本番反映は別途承認後に main へマージする
- Streamlit Community Cloud は12時間無アクセスでスリープする（仕様）
