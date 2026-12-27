# 再開手順
1. `git clone https://github.com/Newben120/211-5000-Tokai` の後、作業ブランチ `claude/determined-feynman-72qov8` を checkout。最新コミットは `git log -1` で確認する。
2. `npm install`。モデル生成用に Python 3.13 の venv を作り `pip install bpy==5.3.1 pillow fonttools`。
3. `STATUS.json` の `next` から再開する。

GitHub Pages はリポジトリ側で有効 (`has_pages: true`) だが、公開元の設定は未確認。2026-12-27 時点で https://newben120.github.io/211-5000-Tokai/ は 404。
