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
- 性能の上限: 車体は編成全体で 120 万三角形、描画命令 1,000 回、配信モデル計 10 MB (最初に読み込む分)。2026-12-30 時点は約 103 万、895 回、7.3 MB。線路と空は別に数える (画質「高」で最大 25 万)。内装の分は「Phase 2 (内装) の契約」。
- LOD: Phase 1 のサイトは1編成だけを表示するため、常に全形状を出す。複数編成や路線へ組み込む時に、遠景用を `lod<n>` の名前で足す。
- 衝突形状と範囲: Phase 1 の GLB には入れない。視点の合わせ込みは描画形状の範囲から求める。組み込み時は `collider_*` の名前で、車体・台車ごとの箱を足す。

## Phase 2 (内装) の契約
寸法と配置の定義元は `data/interior.json`。配置図は `python scripts/draw_interior.py <出力先>` で同じデータから描く (`docs/interior/`)。★ は試作 (クハ210-5315 の車端1区画) で確かめてから確定する。

### 構成 ★
- 内装は車両ごとに別の GLB (`<carId>_interior.glb`) とし、車内へ入る時に読み込む。車両から 10 m より遠い時は、車体の GLB に入れた簡易な内装 (`interior_provisional`) を表示する (`Car.showSaloon`)。
- 外から見える乗務員室の内張りと、前面窓の外端の淡色の箱は、Phase 1 と同じ見え方を保つ。
- つり革は1つの形を複数の位置に置く (インスタンス描画)。
- 性能: 車内にいる時は、線路も含めて 120万三角形、1,000 回を超えない (2026-12-31 時点は最大 約 87 万、433 回)。車外から先頭車を間近に見る時は、車体の分に内装が 20 万まで加わる (同 約 13〜18 万)。影を描き直す瞬間だけは、影の分が加わる。離れたつり革と小物は簡単な形にするか省く。配信は内装の GLB と光の画像で1両 3 MB まで、4両共通の画像は計 2 MB まで。画質は 低・中・高・最高・自動。基準の端末は iPhone 17 Pro。
- 作成の順序: `python blender/interior_art.py <フォント>` (印刷物の画像) と `python blender/interior_tex.py` (細かい凹凸と座席の布の画像) → `python blender/bake_interior.py <車両ID> --size 2048` → `node scripts/pack.mjs <車両ID>_interior`。画像は `assets/web/interior/`。

### ノード名 ★ (試作で作ったもの)
```
<carId>_interior                extras.light = 光の画像の倍率 [蛍光灯, 昼光]
├─ saloon_lit                   大きな面 (壁、床、天井)。光は画像
├─ saloon_seat                  座席の布。1組目の UV は布の絵、2組目は光の画像
├─ saloon_fine                  細かい部品。光は頂点の UV に入れた値
├─ saloon_glass / saloon_lamp / saloon_print      ガラス / 蛍光灯 / 印刷物
├─ straps                       つり革。extras.places = [x, y, z, 棒の向き, 色] の並び、extras.light = 光
│  ├─ strap_grey
│  └─ strap_orange
├─ door_<L|R><1..3>_<a|b>_in    戸の内側 (_fine、_print を子に持つ)。車体側の同名の戸に付いて動く
├─ cutout_lamp_<L|R>_<1|3>      締切灯
└─ cab_blind_<driver|door>      乗務員室との仕切りの遮光幕。原点は上端。cab_blind_<名前>_rail = 下端の棒
```
車側灯のレンズは車体側の `side_lamp_<L|R>`。クモハだけにあるもう1つの灯は `side_lamp_other_<L|R>` (用途未確認、点灯しない)。

```
gangway_door_<front|rear>_in    車両間の貫通扉 (引戸)。extras.slide = 開く距離 (X)。車体側の同名の戸は、車内を表示している間は隠す
shades                          窓の日よけ。extras.places = [側, z, 幅, 下端, 上端] の並び、extras.light = 光。shade_cloth と shade_bar を窓ごとに置く
cab                             先頭車のみ
├─ cab_lit / cab_fine / cab_glass / cab_print     大きな面 / 細かい部品 / ガラス / 印刷物
├─ cab_lamp                     天井の灯
├─ partition_door               客室との仕切り扉 (cab_blind_door を子に持つ)。客室側の面は `im_wall`、`_front_fine`、`_print`、`im_blind` で、客室の灯りを受ける。乗務員室側は `im_cab_wall`、`_fine`、`im_cab_blind`
├─ driver_door                  運転台と通路の間の引き戸 (模型では開いた位置)
├─ crew_door_<L|R>_in           乗務員室扉の内側。車体側の crew_door_<L|R> と一緒に回る
├─ front_gangway_door_in        前面貫通扉の内側。車体側の front_gangway_door と一緒に回る (幌の接続は Phase 3)
├─ master_controller / brake_valve / reverser     ハンドル
├─ gauge_speed / gauge_pressure_main / gauge_pressure_brake / gauge_voltage   計器の針
├─ lamp_doors_closed            戸閉灯
└─ cab_monitor_<1..4> / cab_monitor_open          扉が開いている号車の数字 / 「戸 開」
```
- 回る部品は extras に `turn` = [軸 x, y, z, 始めの角度, 終わりの角度] (度、部品自身の座標)、`steps` = 段の数 (0 = 無段階)、`start` = 初期値 (0〜1) を持つ。扉は 0 = 閉、1 = 開。引き戸 `driver_door` だけは `turn` の代わりに `slide` = [x, y, z] (開いた位置から閉じる位置までの移動、m) を持ち、最初は開いている。
- 乗務員室の印刷物と表示器の画像は `assets/web/interior/cab.webp` (`blender/cab_art.py`)。車端の路線図は `map.webp` (`blender/railway_map.py`)。

### 車内の光 ★
- 蛍光灯の光と昼光を、別々に Blender (Cycles) で計算して画像にする (`<車両ID>_lamp.webp`、`_day.webp`)。値は平方根で入れてある。倍率 `light` を掛けると、中央値の面の明るさが 1 になる。
- ビューアは時間帯ごとの強さ (`src/viewer/lighting.js` の `inside`) を掛けて足す。蛍光灯を消すと蛍光灯の画像だけが 0 になる。
- 直射日光は計算済みの画像に含めず、ビューアの影で描く。映り込みは、扉の前の3か所で客室を撮って使う。

### 扉と車側灯
- 開閉は `data/interior.json` の `doorway.motion` の曲線で動かす。1つの扉の左右の戸はそろって動く。
- 扉ごとの開始のずれは、操作のたびに乱数で決める。ずれは扉と扉の間だけで、左右の戸の間には付けない (利用者の指示)。
- 車側灯は車両と側ごと。その側の扉が1つでも開いている間は点灯し、最後の扉が閉まり終わった時に消える。両先頭車の戸閉灯は、編成の全部の扉が閉まった時に点灯する。
- 一部締切では中央の扉だけを開け、締切灯を点ける。
- 指示を受けてから戸が動き出すまでの待ち時間は `doorway.motion.sound` の `lead` (開く時 0.105 秒、閉まる時 0.90 秒)。閉まる時はチャイムが先に鳴る。音を切っても待ち時間は同じ。途中で向きを変える戸は待たない。動く前に呼び戻された戸は動かない。
- 通知 (音響や運転シミュレーター用、`Formation.doors.listen`): `door:signal` (指示。`wait` = 動き出すまでの秒数、`at` = 動きの曲線の何秒目から始まるか)、`door:cancel` (その場で止まる)、`door:start`、`door:end`、`doors:allClosed`。内容は車両ID、側、扉番号、開閉の向き。
- 音は `src/viewer/sound.js` が、扉ごとにその位置から鳴らす。`Viewer.setSound(on)` で入切。録音は `assets/sound/door_open.mp3`、`door_close.mp3`、`door_chime.mp3`。ファイルがない時は鳴らさず、スイッチも出さない。

### つり革と揺れ
- つり革は1本ずつ、棒を軸にした振り子として計算する (`src/vehicle/straps.js`)。揺れは切り替えられる。
- 車体の加速度は `Viewer.setMotion({lateral, longitudinal, vertical})` (m/s²) か、`Formation.update(dt, { speed, motion })` で渡す。渡さない時は、速度の変化と車体の揺れをビューアが作る (`src/viewer/ride.js`)。

### 遮光幕
- `Viewer.drawBlind(car, 'driver' | 'door', down)` で動かして上げ下げする。`Car.setCabBlind(name, 0..1)` は位置を直接決める (1 = 下りた状態、初期値)。

### 日よけ、貫通扉、乗務員室
| 項目 | 値 |
|---|---|
| `Viewer.drawWindowBlind(car, 番号, 0..1)` / `drawWindowBlinds(car, 0..1)` | 窓の日よけ。1 = 下りた状態。途中で止まる |
| `Viewer.slideGangwayDoor(car, 'front' | 'rear', open)` | 車両間の貫通扉。先に隣の車両を読み込む |
| `Viewer.swingCabDoor(car, 名前, open)` | `partition_door`、`driver_door` (引き戸)、`crew_door_L`、`crew_door_R`、`front_gangway_door` |
| `Viewer.turnHandle(car, 名前, 0..1)` | ハンドルと計器の針。ハンドルは一番近い段で止まる |
| `Car.setCabPart(名前, 0..1)` ほか `Car.setWindowBlind` / `setGangwayDoor` | 位置を直接決める (運転シミュレーター用) |
| `Viewer.setCabLamp(on)` / `Saloon.setCabLamp(on)` | 乗務員室の灯 (両先頭車)。最初は消えている。客室の蛍光灯とは別 |
| `Viewer.setQuality(id)` | 画質。`auto` / `low` / `mid` / `high` / `max` (`src/viewer/quality.js`)。`auto` は端末に合わせて始め、描画の速さで上下する。ほかは選んだまま変えない。選んだ値はブラウザに残る |
| `Viewer.setPlatform(side)` | 簡易ホーム。`null` / `'R'` (海側) / `'L'` (山側)。4両分、高さ 1.10 m、縁は軌道中心から 1.56 m (`src/viewer/platform.js`)。走行を始めると後ろへ流れ、停車すると戻る。カメラが縁より下に入った時と、床下を見る視点では描かない。車両とは別の部品で、GLB には含めない |
| `Formation.showDoorState()` | 両運転台の扉の表示と戸閉灯を、今の扉の状態に合わせる。扉が動いた時は自動 |

### 視点とホーム
- 車内の視点は歩行。壁、座席、閉じた扉を通り抜けない。乗務員室へ入り、運転席に座る視点を持つ (`Viewer.enterSaloon(car, 'driver')`)。貫通扉を開けると隣の車両へ歩いて移れる。
- キーボード: W A S D と上下の矢印で歩く、左右の矢印で向きを変える、PageUp と PageDown で上下を見る。
- 内装の読み込みに失敗した時は画面で知らせる。自動の再取得は6秒以上あける。読み込みの間に別の視点を選んだら、車内へは移らない。
- 画面の中の貫通扉、日よけ、遮光幕、乗務員室の扉は押すと動く。ハンドルはつかんで動かす (`src/viewer/reach.js`)。
- ホームは車両モデルとは別の部品 (4両分の長さ、黄色い線、駅名なし)。海側・山側・なしから選び、初期値はなし。ホームのある側の扉が開いていれば、車内から歩いて降り、ホームを歩いて隣の車両にも乗れる。降りられるのはその側の客用扉だけで、乗務員室扉からは降りられない。ホームにいる間に走行を始めるか、ホームを消すと、車内へ戻る。
- ハンドルと計器は手で動かすだけで、走行とは連動しない。
