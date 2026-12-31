# 再開手順
1. `git clone https://github.com/Newben120/211-5000-Tokai` の後、作業ブランチ (`STATUS.json` の `workBranch`) を checkout。最新コミットは `git log -1` で確認する。
2. `npm install`。モデル生成用に Python 3.13 の venv を作り `pip install bpy==5.3.1 pillow fonttools`。
3. `STATUS.json` の `next` から再開する。

## 現在の状態 (2026-12-30)
- 次の作業は `STATUS.json` の `next`、残る不一致は `KNOWN_ISSUES.md`。
- ビューアの起動: `npm install` の後 `npm run dev`。モデル (`assets/web/*.glb`) は保存済みなので Blender は不要。
- モデルの再生成: `python blender/textures.py`、`python blender/build.py --blend` (1両だけなら車両IDを付ける)、`node scripts/pack.mjs` の順。
- 確認: `python blender/check.py <車両ID>` (形状と干渉)、`npm run build` の後に `node scripts/test_viewer.cjs desk` / `sign` / `phone` (操作)。
- 検証画像: `python blender/render.py <視点名>`。視点名は同ファイルの `PRESETS`。
- 空のリポジトリへ最初に push したため、GitHub の既定ブランチは `main` ではなく作業ブランチになっている。
- サイトは公開済み: https://newben120.github.io/211-5000-Tokai/ 。内装入りの版は 2026-12-31、利用者の承認による (実行 52954707135、コミット `df33e0a`)。外装だけの版は 2026-12-30 (実行 52855218156、コミット `5a45ad5`)。
- 公開の更新は自動ではない。push ではビルドの確認だけを行う。公開内容を変えるときは、利用者の承認を得てから GitHub Actions の `site.yml` を `deploy: true` で手動実行する。
- 公開できるのは、環境 `github-pages` の Deployment branches and tags に登録したブランチだけ。登録済みは既定のブランチ `claude/determined-feynman-72qov8`。ほかの作業ブランチからの公開は止められる。2026-12-31 は利用者の許可を得て、作業ブランチを既定のブランチへ早送りで取り込み、そこから公開した。次も、取り込む前に許可を得る。
- 公開したサイトの確認: `SITE=https://newben120.github.io/211-5000-Tokai/ node scripts/test_viewer.cjs desk` (`sign`、`phone` も)。
- 復元の確認: 2026-12-30 に `88abbb4` を新しい場所へ clone し、`npm ci`、`npm run build`、操作試験3種類の合格を確認した。
- 比較画像の作り直し: `npm run build` の後に `node scripts/capture.cjs docs/qa/final`。オフライン描画は `python blender/render.py <視点名> --mode day --out docs/renders` (1枚1分前後)。

## Phase 2 (内装) の進め方
- 作業ブランチは `claude/vibrant-brown-u3syp6`。段階と利用者の確認の時点は `STATUS.json` の `next`。
- 寸法と配置は `data/interior.json`、契約は `CONTRACT.md` の「Phase 2 (内装) の契約」、資料は `REFERENCES.md` の「内装の資料」。
- 配置図の作り直し: `python scripts/draw_interior.py <出力先>` で SVG を書き出し、Chromium で画像にする。
- 内装は車両ごとの別ファイル (`assets/web/<車両ID>_interior.glb` と `assets/web/interior/`)。近づくか車内に入ると読み込む。遠くからは、`blender/parts/body.py` の `build_interior()` が作る簡易な内装 (`interior_provisional`) が見える。
- 運転室の内張りと、前面窓の外端の淡色の箱は、外から見える部分として Phase 1 で写真に合わせてある。内装を作るときもこの見え方を保つ。
- 内装の再生成: `python blender/interior_art.py <フォント>`、`python blender/interior_tex.py`、`python blender/cab_art.py <フォント>`、`python blender/railway_map.py <フォント>`、車両ごとに `python blender/bake_interior.py <車両ID> --size 2048 --samples 40 --part-samples 80` (4コアで1両12分前後)、`node scripts/pack.mjs <車両ID>_interior` の順。乗務員室の形は `blender/parts/cab.py`、客室は `blender/parts/interior.py`。形や色だけを見るなら `--size 1024 --samples 16 --part-samples 16` (約2分)。
- 扉の音: `assets/sound/` の `door_open.mp3`、`door_close.mp3`、`door_chime.mp3` (利用者提供の WAV を 48 kHz、160 kbps にしたもの)。なくてもビルドは通り、音のスイッチが出ないだけ。
- 内装の確認: `npm run build` の後に `node scripts/test_viewer.cjs` の `inside`、`cab`、`platform` (ホームへの乗り降り)、`doors` (締切灯とスライダー)、`sound` (扉の音)、`late` (読み込みの待ちと失敗)、`tilt` (横向きの電話)。光の計算と同時に何本も動かすと、時間切れで落ちることがある。
- 面の裏返りの確認: `python blender/check_interior.py <車両ID>`。車内の視点から光線を飛ばし、裏から見えている面を材質ごとに数える (薄い印刷物と幕は両面から見えるので数に出る)。
- 光の計算は1両12〜13分。形や材質を変えたら、その車両だけ計算し直して `pack.mjs` にかける。`bake_interior.py` が途中で止まっても `pack.mjs` は `build/` の古いファイルを圧縮してしまうので、`BUILT` の表示を確かめる。
- 車体の外形と窓の開口は `data/dimensions.json` と `CONTRACT.md` に従う。
