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
└─ interior_provisional     Phase 2 で簡易な内装に置換する暫定内部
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

## Phase 2 (内装) の契約
寸法と配置の定義元は `data/interior.json`。配置図は `python scripts/draw_interior.py <出力先>` で同じデータから描く (`docs/interior/`)。★ は試作 (クハ210-5315 の車端1区画) で確かめてから確定する。

### 構成 ★
- 内装は車両ごとに別の GLB (`<carId>_interior.glb`) とし、車内へ入る時に読み込む。外から見る時は、車体の GLB に入れた簡易な内装を表示する。
- 外から見える乗務員室の内張りと、前面窓の外端の淡色の箱は、Phase 1 と同じ見え方を保つ。
- 座席、つり革など同じ形のものは、1つの形を複数の位置に置く (インスタンス描画)。
- 性能: 車内にいる時も、描画する三角形と命令の数は Phase 1 の上限 (120万、1,000回) を超えない。画質は 低・中・高・最高・自動。基準の端末は iPhone 17 Pro。

### ノード名 ★
```
<carId>_interior
├─ saloon                       壁、床、天井、荷棚、手すり
├─ gangway_door_<front|rear>    車両間の貫通扉 (引戸)
├─ blind_<L|R>_<n>              日よけ
├─ side_lamp_<L|R>              車側灯のレンズ (車体側)
├─ cutout_lamp_<L|R>_<1|3>      締切灯
├─ saloon_lamp_<n>              客室の蛍光灯
└─ cab                          先頭車のみ
   ├─ partition_door            客室との仕切り扉
   ├─ crew_door_<L|R>           乗務員室扉
   ├─ front_gangway_door        前面貫通扉 (開閉のみ。幌の接続は Phase 3)
   ├─ master_controller / brake_valve / reverser     ハンドル
   ├─ gauge_speed / gauge_pressure / gauge_voltage   計器の針
   └─ lamp_doors_closed         戸閉灯
```

### 扉と車側灯
- 開閉は `data/interior.json` の `doorway.motion` の曲線で動かす。1つの扉の左右の戸はそろって動く。
- 扉ごとの開始のずれは、操作のたびに乱数で決める。ずれは扉と扉の間だけで、左右の戸の間には付けない (利用者の指示)。
- 車側灯は車両と側ごと。その側の扉が1つでも開いている間は点灯し、最後の扉が閉まり終わった時に消える。両先頭車の戸閉灯は、編成の全部の扉が閉まった時に点灯する。
- 一部締切では中央の扉だけを開け、締切灯を点ける。
- 通知 (音響や運転シミュレーター用、音は鳴らさない): `door:start`、`door:end`、`doors:allClosed`。内容は車両ID、側、扉番号、開閉の向き。

### 視点とホーム
- 車内の視点は歩行。壁、座席、閉じた扉を通り抜けない。乗務員室へ入り、運転席に座る視点を持つ。
- ホームは車両モデルとは別の部品 (4両分の長さ、黄色い線、駅名なし)。海側・山側・なしから選び、初期値はなし。降りられるのはホームのある側だけ。
- ハンドルと計器は手で動かすだけで、走行とは連動しない。
