# 車両・マップ統合契約

## 座標と単位
- 1単位 = 1 m。glTF / Three.js の右手系、+Y が上。
- 車両ローカル原点: 車体長手方向の中央、軌道中心、レール面 (y = 0)。
- +Z = 中津川方 (クモハ側)、-Z = 名古屋方 (クハ側)。中津川方を向いて左が +X、右が -X。
- Blender 側は Z が上、-Y が中津川方。glTF 出力の軸変換で上記に一致する。
- 寸法は `data/dimensions.json`。`provisional` の値は変更されうる。

## 編成
- 車両間隔は連結面間 20.0 m。1号車から順に z = +30, +10, -10, -30。
- 1車両 = 1 GLB。マップ側は編成定義 (`data/formation.json`) を読み、任意の両数・他形式と連結できる。

## ノード階層
```
<carId>                     原点・レール面基準
├─ body                     車体 (固定)
│  ├─ door_<L|R><1-3>_<a|b> 乗降扉 (ローカルZ方向に移動)
│  ├─ display_side_<L|R>    側面表示器
│  ├─ display_front_<front|rear>        前面表示 (先頭車のみ、front = 中津川方の先頭)
│  ├─ headlight_<front|rear>_<L|R>      前照灯レンズ
│  └─ taillight_<front|rear>_<L|R>      尾灯レンズ
├─ bogie_<1|2>              旋回軸 = 台車中心、ローカルY回転
│  └─ axle_<1|2>            車輪回転軸、ローカルX回転
├─ coupler_<front|rear>     連結器中心、ローカルY回転
├─ roof                     屋根上機器
├─ underfloor               床下機器 (子ノードに名称・型式・根拠・確度)
├─ pantograph               昇降リンク (クモハのみ、寸法は extras)
└─ interior_provisional     Phase 2 で置換する暫定内部
```

## 制御API (`src/vehicle/`)
| 項目 | 値 |
|---|---|
| `setDestination(id)` / `setServiceType(id)` | 編成全体で同期。データは `data/displays.json`。幕にない組は表示できず、`setDestination` は RangeError を出す。`setServiceType` は、今の行先がその種別になければ最初の行先へ移る |
| `displays.destinationsFor(種別id)` | その種別で出せる行先の一覧 |
| `setHeadlights(state)` / `setTaillights(state)` | 先頭車ごと |
| `setDoors(side, 0..1)` | 開度 |
| `setPantograph(0..1)` | 0 = 折畳み、1 = 上昇 |
| `update(dt, state)` | `state` = 速度 m/s、ノッチ、ブレーキ、主回路状態。Phase 1 は速度による車輪回転のみ使用 |

音響は `state` を購読する別モジュールとし、車両モデルに依存させない。

## アセット
- 編集用マスター: Blender 生成スクリプトと `master/*.blend`。配信用: `assets/web/*.glb`。
- 作成の順序: `blender/build.py <車両ID> --blend` → `build/<車両ID>.glb` (保存しない中間物) → `scripts/pack.mjs` (同じ材質の結合と Draco 圧縮。形は減らさない) → `assets/web/`。
- 材質名は `mat_<素材>_<用途>`。マップ固有の地面・照明を車両GLBに含めない。
- 扉の番号は中津川方から 1, 2, 3。a = 中津川方の戸、b = 名古屋方の戸。a は +Z、b は -Z へ最大 0.62 m 動く。
- 表示面 (`display_*`) は UV 0〜1 の四辺形。見る側から左下が (0,0)。画像はビューア側で描く。
- 性能の上限: 編成全体で 120 万三角形、描画命令 1,000 回、配信モデル計 10 MB。2026-12-30 時点は約 103 万、895 回、7.3 MB。
- LOD: Phase 1 のサイトは1編成だけを表示するため、常に全形状を出す。複数編成や路線へ組み込む時に、遠景用を `lod<n>` の名前で足す。
- 衝突形状と範囲: Phase 1 の GLB には入れない。視点の合わせ込みは描画形状の範囲から求める。組み込み時は `collider_*` の名前で、車体・台車ごとの箱を足す。
