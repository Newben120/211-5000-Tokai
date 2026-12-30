# 再開手順
1. `git clone https://github.com/Newben120/211-5000-Tokai` の後、作業ブランチ `claude/determined-feynman-72qov8` を checkout。最新コミットは `git log -1` で確認する。
2. `npm install`。モデル生成用に Python 3.13 の venv を作り `pip install bpy==5.3.1 pillow fonttools`。
3. `STATUS.json` の `next` から再開する。

GitHub Pages はリポジトリ側で有効 (`has_pages: true`) だが、公開元の設定は未確認。2026-12-27 時点で https://newben120.github.io/211-5000-Tokai/ は 404。

## 現在の状態 (2026-12-30)
- 次の作業は `STATUS.json` の `next`、残る不一致は `KNOWN_ISSUES.md`。
- ビューアの起動: `npm install` の後 `npm run dev`。モデル (`assets/web/*.glb`) は保存済みなので Blender は不要。
- モデルの再生成: `python blender/textures.py`、`python blender/build.py --blend` (1両だけなら車両IDを付ける)、`node scripts/pack.mjs` の順。
- 確認: `python blender/check.py <車両ID>` (形状と干渉)、`npm run build` の後に `node scripts/test_viewer.cjs desk` / `sign` / `phone` (操作)。
- 検証画像: `python blender/render.py <視点名>`。視点名は同ファイルの `PRESETS`。
- 空のリポジトリへ最初に push したため、GitHub の既定ブランチは `main` ではなく作業ブランチになっている。
- サイトは未公開。公開は 2026-12-30 に利用者が承認済み。GitHub Actions の `site.yml` を `deploy: true` で手動実行する。
- 2026-12-30 の実行 (52854632399) はビルドに成功、公開で失敗。環境 `github-pages` の保護ルールが作業ブランチからの公開を許可していないため。所有者が Settings → Environments → github-pages → Deployment branches and tags に `claude/determined-feynman-72qov8` を加え、Settings → Pages の Source が GitHub Actions であることを確かめてから、もう一度実行する。
- 復元の確認: 2026-12-30 に `88abbb4` を新しい場所へ clone し、`npm ci`、`npm run build`、操作試験3種類の合格を確認した。
- 比較画像の作り直し: `npm run build` の後に `node scripts/capture.cjs docs/qa/final`。オフライン描画は `python blender/render.py <視点名> --mode day --out docs/renders` (1枚1分前後)。

## Phase 2 (内装) の始め方
- 利用者の指示があってから始める。
- いま窓の奥に見えるのは、`blender/parts/body.py` の `build_interior()` が作る仮の内装 (`interior_provisional`)。ここを実車どおりの内装に置き換える。
- 運転室の内張りと、前面窓の外端の淡色の箱は、外から見える部分として Phase 1 で写真に合わせてある。内装を作るときもこの見え方を保つ。
- 車体の外形と窓の開口は `data/dimensions.json` と `CONTRACT.md` に従う。
