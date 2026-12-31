# JR東海211系5000番台 K20編成

神領車両区 K20編成 (4両) の外装と内装を実寸で再現する3Dモデルと、ブラウザ用の鑑賞・検証サイト。Phase 1 (外装) は 2026-12-30 に公開。Phase 2 (内装) は客室4両、両先頭車の乗務員室、車内を歩く視点、扉の音まで作り、公開前の最終確認中。

公開サイト: https://newben120.github.io/211-5000-Tokai/ (内装の公開は、承認の後)

| 車両 | 次数 | 側面表示器 |
|---|---|---|
| クモハ211-5046 | 2次車 | 細長い幕式 |
| モハ210-5046 | 2次車 | 細長い幕式 |
| サハ211-5003 | 1次車 | 3色LED式 |
| クハ210-5315 | 3次車 | 大型幕式 |

- `assets/web/` Web用モデル、`master/` 編集用マスター (Blender)、`blender/` 形状を作るスクリプト
- `assets/sound/` 扉の開閉音とチャイム
- `docs/qa/final/` ビューアの比較画像、`docs/renders/` オフライン描画、`docs/qa/initial_1227/` 制作初期の画像、`QA_REPORT.md` 不一致と修正の記録
- 確認できていない点は `KNOWN_ISSUES.md`

```sh
npm install
npm run dev      # 開発サーバー
npm run build    # dist/ に静的ビルド
npm run preview  # ビルド結果の確認
```

モデル生成には Python 3.13 と `pip install bpy==5.3.1` を使う。仕様は `CONTRACT.md`、資料は `REFERENCES.md`、現状は `STATUS.json` を参照。
