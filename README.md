# JR東海211系5000番台 K20編成

神領車両区 K20編成 (4両) の外装を実寸で再現する3Dモデルと、ブラウザ用の鑑賞・検証サイト。現在 Phase 1 (外装) の制作途中で、4両の初版モデルとビューアが動く段階です (サイトは未公開)。

```sh
npm install
npm run dev      # 開発サーバー
npm run build    # dist/ に静的ビルド
npm run preview  # ビルド結果の確認
```

モデル生成には Python 3.13 と `pip install bpy==5.3.1` を使う。仕様は `CONTRACT.md`、資料は `REFERENCES.md`、現状は `STATUS.json` を参照。
