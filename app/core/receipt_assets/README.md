# Receipt renderer assets

The Python receipt renderer invokes `shape.cjs` through Node. It shapes supported scripts locally with HarfBuzz WebAssembly and embeds the relevant font files. The script does not use the network or load npm packages.

| Asset | Upstream Git blob |
| --- | --- |
| NotoSans-Regular.ttf | `d55220958aa51eeeb85048d746eabe43d2cd9f14` |
| NotoSansDevanagari-Regular.ttf | `d9167f632b699b82eb81e0e0ad1ddb89bcdbd6c3` |
| NotoSansKannada-Regular.ttf | `c24dd3a5f3b98e3016527dfb0b088193c992ab83` |
| hb.js | `d27d527342d6ae2622c23e1886e0ddb59d38c297` |
| hb.wasm | `64aea638ac386ee6a2fbc568aced0660b99e36d1` |
| hbjs.js | `000e631c833e02b42f2a14f2001e7661e2cd1849` |

The unmodified static Noto fonts come from the [Noto Fonts hinted TTF distribution](https://github.com/notofonts/noto-fonts/tree/main/hinted/ttf). Their SIL Open Font License is in `Noto-OFL.txt`. The JavaScript and WASM bundle comes from the [HarfBuzz maintainer's published bundle](https://github.com/behdad/marketa.behdad.org/tree/main/harfbuzzjs). The license notices are in `HarfBuzz-COPYING.txt` and `HarfBuzzJS-LICENSE.txt`. Verify vendored bytes with `git hash-object --no-filters <file>` when updating these assets.
