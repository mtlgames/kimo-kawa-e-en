# Glossary - Kimo Kawa E!

Binding for every translator and reviewer. Agents propose additions in reports; only the controller edits this file.

## Rulings (asked of the user once; options and reasons in docs/decisions.md)
- Honorifics: kept, hyphenated (`-san`, `-kun`, `-chan`, `-sama`, `-sensei`, `-senpai`). Name order: Western (given name first: Kaimu Kawaura, Aira Suzuki, Seira Kawaura, Korone Meido).
- Romanisation source: official English names where they exist, else Hepburn without macrons (`Kaimu`, `Aira`, `Korone`, `Maron`, `Sango`, `Doris`, `Sariel`, `Seira`, `Gomory`, `Satanachia`, `Tebasaki`, `Kazama`).
- Credits: English (D3).
- Register / flavour: Light, lively anime rom-com flavour; preserve JP cultural terms players know (Bon Odori, Tanabata, Obon, Jizo, yukata, taiyaki) and keep every character's distinctive voice audible (see `docs/style-reference.md`).
- Abbreviations: Full names and terms everywhere; prefer engine changes over shortening (D4).

## Style rules
- Punctuation map: 「」 -> `"..."`, 『』 -> `'...'` (or `"..."` for speech/titles as natural), ・・・ / …… -> `...`, ！？ -> `!?`, ！！ -> `!!`, ―― -> `--`, fullwidth digits/letters -> ASCII. Keep `♪`, `★`, `☆`, `→`, `←`, `↑`, `↓` where the JP uses them (all mapped in `tbl/en.tbl`).
- Plain ASCII quotes (`"` `'`), `...`, `--`. No smart quotes, no bare backslashes (except `\n`).
- Choice boxes (`box=choice`): line 0 is the header prompt (`[Now, what to do...]`), lines 1..N are options (`choice_count + 1` lines exact, <= 220 px per line).
- Character voices: see `docs/style-reference.md` for every character's exact JP markers and English devices.

## Characters
| JP | EN | max | notes | Avoid |
|---|---|---|---|---|
| 川浦海夢 | Kaimu Kawaura | | protagonist, middle-school boy (Western order) | Kawaura Kaimu |
| 川浦 | Kawaura | | Kaimu & Seira's surname | |
| 海夢 | Kaimu | | protagonist | Kaim |
| 鈴木姶良 | Aira Suzuki | | childhood friend, human (Western order) | Suzuki Aira |
| 鈴木 | Suzuki | | Aira's surname | |
| 姶良 / あいら | Aira | | childhood friend | Ira, Eira |
| 芽衣戸コロネ | Korone Meido | | Korone's transfer-student alias (pun on maid) | Meido Korone |
| 芽衣戸 | Meido | | Korone's alias surname | Maid |
| コロネ | Korone | | Cerberus, Hell Gate guardian | Corone, Coronet |
| まろん / マロン | Maron | | Ghoul, Satanachia & Gomory's daughter | Marron, Mallon |
| 珊瑚 / さんご | Sango | | Poverty God; refers to herself in 3rd person ("Sango") | Coral |
| ドリス | Doris | | Puppet; stiff doll-speak until Good End | Dollis |
| サリエル | Sariel | | One-winged Angel | Saliel, Sariell |
| 川浦聖羅 | Seira Kawaura | | Kaimu's mother (Western order) | Kawaura Seira |
| 聖羅 / せいら | Seira | | Kaimu's mother | Sera, Sayla |
| はにぃ | Honey | | Seira's idol stage name (also Haniel pun) | Hany, Hani |
| ハニエル | Haniel | | Seira's true angel name | Hanniel, Hanieru |
| ゴモリー | Gomory | | Queen of the Demon Realm | Gomori, Gremory |
| サタナキア | Satanachia | | Demon King, Kaimu & Maron's father | Satanakia |
| テバサキ | Tebasaki | | Kaimu's pet parakeet (named after chicken wings) | Chicken Wing |
| ゴーレム | Golem | | Gomory's giant Demon Realm enforcer | |
| お地蔵様 | Jizo / Jizo Statue | | Roadside guardian statue Sango speaks with | |
| フランス人形 | French Doll | | Talking porcelain doll in Doris's route | |

## Places
| JP | EN | max | notes | Avoid |
|---|---|---|---|---|
| 風間町 | Kazama Town | | Kaimu's hometown | |
| 風間駅 | Kazama Station | | Local train station | |
| 北風間 | Kita-Kazama | | Train station in Sariel's route | North Kazama |
| シネタウン６ / シネタウン6 | CineTown 6 | | Local movie theater | |
| 三分茶屋 | Sanbuchaya | | Neighborhood with taiyaki shop | |
| 魔界 | Demon Realm | | Underworld / demon world | Underworld, Makai |
| 人間界 | Human World / human world | | Earth / human realm | |
| 天界 | Heaven / Heavenly Realm | | Angel realm | |
| ヘルゲート | Hell Gate | | Portal between Demon Realm and Human World | Hellgate |

## Items / skills / terms
| JP | EN | max | notes | Avoid |
|---|---|---|---|---|
| けるべろす / ケルベロス | Cerberus | | Korone's species | Kerberos |
| ぐーる / グール | Ghoul / ghoul | | Maron's species | |
| びんぼうがみ / 貧乏神 | Poverty God / poverty god | | Sango's species | Binbougami |
| ぱぺっと / パペット | Puppet / puppet | | Doris's species | |
| てんし / 天使 | Angel / angel | | Sariel's species | |
| 魔界っ子 | Demon Realm girl / underworld kid / Demon Realm kid | | Cute colloquial term for the girls from the Demon Realm | Makaikko |
| 魔王様 | Demon King / Lord Demon King | | title with 様 (Demon King) | Maou, Devil King |
| 魔王 | Demon King | | Satanachia's title | Maou, Devil King |
| 魔王子 | Demon Prince | | Kaimu's title | |
| クリーチャー | creature | | Demon Realm creature | |
| 時は金なり | Time is money | | Sango's proverb in quarrel scenes | |
| ミツバ | mitsuba | | Japanese wild parsley (Mountain Camp foraging) | |
| ワサビ | wasabi | | Wild wasabi (Mountain Camp foraging) | |
| サンショウ | sansho | | Japanese pepper leaf (Mountain Camp foraging) | |
| イヌビワ | wild figs / wild fig | | Mountain Camp foraging | |
| しつけ | discipline / training | | Core game theme: teaching human manners | |
| トリカブト | wolfsbane / aconite | | Korone's magic-amplifying flower | |
| ラブラブ★トルネード | Love-Love ★ Tornado | | Kaimu & Aira's finishing move | |
| 手品師の泡 | The Magic Bubble | | Comedy movie (Aira's pick) | |
| 恋海 | Sea of Love | | Romance movie (Korone's pick) | |
| バイオデンジャー | Bio Danger | | Horror movie (Maron's pick) | |
| キングヨールー | King Yooru | | Historical movie (Sariel's pick) | |
| ポチのおくりもの | Pochi's Gift | | Animal movie (Doris's pick) | |
| ハッピーパワー | Happy Power | | Success-story movie (Sango's pick) | |
| 海外研修 / 海外旅行 | Overseas Study / Overseas Trip | | Summer course 1 (select UI: Overseas Trip) | |
| 林間学校 | Mountain Camp | | Summer course 2 | Forest School |
| 学校補習 / 特別基礎講座 | Remedial Classes / Special Basics Course | | Summer course 3 | |
| お尻ペンペン | Spanking / Bottom Spanking | | Spanking minigame name | |
| ダッシュ&キャッチ | Dash & Catch | | Korone's minigame | |
| 九死にテバサキ | Tebasaki in Peril | | Maron's minigame (pun on 九死に一生) | |
| お金の価値は… | The Worth of Money... | | Sango's minigame | |
| キャスト・オフ | Cast-Off | | Doris's minigame | |
| 治療は迅速に | Quick Treatment | | Sariel's minigame | |
| 柔軟体操 | Stretching Exercises | | Aira's minigame | |

## Decisions from earlier batches
- (Wave 0) `speaker:00..44`: Full English speaker names verified <= 100 px (no abbreviations; `Homeroom Teacher` = 95 px, `Female Student A` = 88 px, `Kindergartner A` = 80 px).
- (Waves 1–3 script) `ママドル` -> `mama-dol`; `ねこまんま` -> `neko-manma` (cat rice); `ワイカリバー / ワイカイバー` -> `Y-Calibur`; `父たま` -> `Daddy` (Maron, matching `母たま` -> `Mommy`, `兄たま` -> `Big Bwother`); `合` -> `Conjunction`; `ヒトダマ` -> `will-o'-the-wisps`; `通行手形` -> `travel pass`; `プリクラ` -> `purikura`; `感情度 / 感情値` -> `Affection`; `冥界` -> `Netherworld`; `魔族` -> `demons`.
- (Graphics) `種族` -> `Race`; `オマケモード` -> `Extras Mode`; `中断データ` -> `Quick-Save Data`; `周目` -> `Run`; `ゲームコンフィグ` -> `Game Config`; `コメディ / 動物モノ / 恋愛モノ / 歴史モノ / ホラー / サクセスストーリー` -> `Comedy / Animal / Romance / Historical / Horror / Success Story`; `時の神` -> `God of Time`; `おかし` -> `CANDY`; `反省ゲージ / 反省エリア / パワーゲージ / つよさ` -> `Remorse Gauge / Remorse Zone / Power Gauge / Power`.
