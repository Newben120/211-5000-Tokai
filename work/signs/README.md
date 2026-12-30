# 方向幕の測定記録
方向幕とLEDの字形、間隔、窓の寸法を実車写真 (REFERENCES.md の T1、F1、H2、L1) から測ったときのスクリプト。結果は次のファイルに反映済みで、こちらが唯一の定義元。

- 字形: `src/vehicle/glyphs.js`、LEDの点: `src/vehicle/led.js`
- 配置、コマ、色、明かり: `data/displays.json`
- 窓の寸法: `data/dimensions.json` の `SIDE.display`

写真は含まない。スクリプト中のパスは測定時の作業環境のもので、そのままでは動かない。
