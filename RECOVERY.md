# 再開手順
1. `git clone https://github.com/Newben120/211-5000-Tokai` の後、作業ブランチ `claude/determined-feynman-72qov8` を checkout。最新コミットは `git log -1` で確認する。
2. `npm install`。モデル生成用に Python 3.13 の venv を作り `pip install bpy==5.3.1 pillow fonttools`。
3. `STATUS.json` の `next` から再開する。

GitHub Pages はリポジトリ側で有効 (`has_pages: true`) だが、公開元の設定は未確認。2026-12-27 時点で https://newben120.github.io/211-5000-Tokai/ は 404。

## 現在の状態 (2026-12-30)
- 中断中。最初に `work/signs/README.md` を読み、方向幕の組み込みから再開する。
- 次の作業は `STATUS.json` の `next`、残る不一致は `KNOWN_ISSUES.md`。
- ビューアの起動: `npm install` の後 `npm run dev`。モデル (`assets/web/*.glb`) は保存済みなので Blender は不要。
- モデルの再生成: `python blender/textures.py`、`python blender/build.py --blend` (1両だけなら車両IDを付ける)、`node scripts/pack.mjs` の順。
- 確認: `python blender/check.py <車両ID>` (形状と干渉)、`npm run build` の後に `node scripts/test_viewer.cjs desk` / `sign` / `phone` (操作)。
- 検証画像: `python blender/render.py <視点名>`。視点名は同ファイルの `PRESETS`。
- 空のリポジトリへ最初に push したため、GitHub の既定ブランチは `main` ではなく作業ブランチになっている。
- サイトは未公開。公開は GitHub Actions の `site.yml` を `deploy: true` で手動実行する。利用者の承認を得てから行う。
- Phase 2 (内装) は未着手。`interior_provisional` を置き換える。
