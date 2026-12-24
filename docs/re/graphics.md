# Graphics-drawn Japanese text survey

Survey method (**verified**, 100% coverage):
1. Rendered all **337** `.NSCR`+`.NCGR`+`.NCLR` background screens (`adv/screen/`, `board/screen/`, `extra/screen/`, `mg*/screen/`, `opening/screen/`, `option/screen/`, `save/screen/`, `select/screen/`, `stf/screen/`, `temp/`, `title/screen/`, `warning/screen/`).
2. Assembled and rendered all **116** non-character `.NCER`+`.NCBR`/`.NCGR`+`.NCLR` sprite sheets via OAM cell composition, plus sampled character `*_head_emotion.NCER` sheets (verified icon-only: hearts, sweat drops, jagged anger lines — no Japanese text).
3. Ran `$SKILL/scripts/ocr_jp.py` across all 453 rendered PNGs (99 flagged) **and** visually inspected contact sheets of all 182 UI/menu/minigame/credit screens, all 144 `adv_bg`/`adv_cg` screens, all 116 assembled `.NCER` sheets, and 1:1 full-resolution zooms of every dense UI sprite sheet.
4. Cross-referenced all stems against `arm9.bin` path literals and hashed every `.NCGR`/`.NCBR` to catch exact duplicates and tiled/linear twins.

## Scope rulings (from `docs/decisions.md`)

- **D3:** Credits (`stf/screen/stf_00..27`) -> **Translate to English**.
- **D5:** All graphics text (titles, menus, banners, cards, minigame tutorials, speech-bubble CGs) -> **Translate**. Keep the Japanese title logo (`title/cell/title_logo`, `stf/screen/stf_29`) **kept Japanese** (no official English logo exists).

## Known twins & exact byte duplicates (edit all copies together!)

- **Tiled + linear twin:** `adv/cell/adv_message03` has both `.NCBR` and `.NCGR` (arrow/cursor icon only — no JP text, noted for reference).
- **`mg02/cell/02oka_obj.NCBR` == `temp/02oka_obj.NCBR`**: ARM9 loads `/temp/02oka_obj` (`0x020668BC`)! **Must edit both** (or confirm in Phase 6/7).
- **`mg10..15/cell/10..15pen_tx.NCBR`**: 6 byte-identical copies (`ARM9` references `/mg10/cell/10pen_tx`); update all 6 to stay clean.
- **`mg00..05/screen/*_info00.NCGR` == `mg10..15/screen/*_info00.NCGR`**: 6 identical pairs (`00bal`/`10pen`, `01teb`/`11pen`, `02oka`/`12pen`, `03cst`/`13pen`, `04ten`/`14pen`, `05str`/`15pen`); update both in each pair.

---

## 1. Title, Opening, Warning, Options, Save/Load, Menus & UI (`in scope`)

| # | Asset path (stem) | Type | Visible Japanese text | Notes |
|---|---|---|---|---|
| 1 | `title/cell/title_push` | Sprite (`NCBR/NCER`) | `ニューゲーム`, `コンティニュー`, `おまけ`, `オプション` | Main title menu buttons (cells #1..#4) |
| 2 | `title/cell/title_prt` | Sprite (`NCBR/NCER`) | `スロット1..3`, `中断データ`, `B もどる`, `データ全消去` | Continue/slot select sprites on title screen |
| 3 | `title/cell/title_logo` | Sprite (`NCBR/NCER`) | `キモかわE!` logo | **Kept Japanese** (D5: no official English logo) |
| 4 | `opening/cell/tx_00` | Sprite (`NCBR/NCER`) | 6 character headers: `名前：まろん / 種族：ぐーる`, `コロネ / けるべろす`, `珊瑚（さんご）/ びんぼうがみ`, `ドリス / ぱぺっと`, `サリエル / てんし`, `鈴木 姶良（すずき あいら）/ 人間` | Opening attract-reel character intro headers (cells #0..#5) |
| 5 | `opening/cell/tx01_bbg` | Sprite (`NCBR/NCER`) | Sango intro bio paragraph | Opening attract reel |
| 6 | `opening/cell/tx01_gul` | Sprite (`NCBR/NCER`) | Maron intro bio paragraph | Opening attract reel |
| 7 | `opening/cell/tx01_kbs` | Sprite (`NCBR/NCER`) | Korone intro bio paragraph | Opening attract reel |
| 8 | `opening/cell/tx01_ojm` | Sprite (`NCBR/NCER`) | Aira intro bio paragraph | Opening attract reel |
| 9 | `opening/cell/tx01_pet` | Sprite (`NCBR/NCER`) | Doris intro bio paragraph | Opening attract reel |
| 10 | `opening/cell/tx01_tns` | Sprite (`NCBR/NCER`) | Sariel intro bio paragraph | Opening attract reel |
| 11 | `warning/screen/warning01` | BG (`NCGR/NSCR`) | `データを読み込めませんでした。電源を切ってカードを差し込みなおしてください。` | Save read error screen (note: faint decorative repeating JP wallpaper also in `warning00..03`) |
| 12 | `warning/screen/warning02` | BG (`NCGR/NSCR`) | `データを書き込めませんでした。電源を切ってカードを差し込みなおしてください。` | Save write error screen |
| 13 | `warning/screen/warning03` | BG (`NCGR/NSCR`) | `ゲームデータが壊れています。壊れたデータを削除します。一度電源を切ってください。` | Corrupted save error screen |
| 14 | `option/screen/option_bg` | BG (`NCGR/NSCR`) | `B もどる`, `音量`, `ボイス`, `BGM`, `SE`, `文字スピード`, `ヘルプ`, `オン`, `オフ` | Options screen (`option_prt` has icons/frames only, no text) |
| 15 | `save/screen/allerace` | BG (`NCGR/NSCR`) | `*警告* これまでのセーブデータを初期化します…` | Erase all data confirmation |
| 16 | `save/screen/intr_load` | BG (`NCGR/NSCR`) | `*注意* このデータからゲームを再開すると、中断データが消えてしまいますがよろしいですか？` | Quick-save overwrite warning on load |
| 17 | `save/screen/intr_save` | BG (`NCGR/NSCR`) | `*注意* 中断セーブを行いました。再開時に「ニューゲーム」、「スロット」を選ぶと、中断データは消去されます。` | Quick-save notice |
| 18 | `save/cell/save_prt` | Sprite (`NCBR/NCER`) | `中断する？`, `セーブする？`, `スロット1..3`, `周目`, `午前`, `午後`, `夜`, `深夜`, `プレイじかん`, `はい`, `いいえ`, `中断データ`, `B もどる` | Save screen sprites |
| 19 | `save/cell/load_prt` | Sprite (`NCBR/NCER`) | `ゲームをはじめる`, `データを消去する`, `スロット1..3`, `周目`, `午前`, `午後`, `夜`, `深夜`, `プレイじかん`, `データ消去`, `はい`, `いいえ`, `中断データ`, `B もどる` | Load screen sprites |
| 20 | `adv/cell/adv_menu` | Sprite (`NCBR/NCER`) | `メニュー`, `もどる`, `バックログ`, `スキップ`, `ウインドウ` | ADV top-left menu button & dropdown (cells #0..#4) |
| 21 | `adv/screen/adv_bg_up_00cmn..06ojm` (7 screens) | BG (`NCGR/NSCR`) | `日目` (top-right day counter label) | Top screen during ADV mode (7 theme variants: `00cmn`, `01kbs`, `02gul`, `03bbg`, `04pet`, `05tns`, `06ojm`) |
| 22 | `adv/screen/adv_bg_up_time00..03` (4 screens) | BG (`NCGR/NSCR`) | `午前`, `午後`, `夜`, `深夜` | Top-screen time-of-day banners in ADV mode |
| 23 | `board/screen/brd_sts_bg00` | BG (`NCGR/NSCR`) | `日目` | Board top-screen status panel |
| 24 | `board/cell/brd_sts_chr00` | Sprite (`NCBR/NCER`) | `コロネ`, `まろん`, `さんご`, `ドリス`, `サリエル`, `あいら` (cells #35..#41), `午前`, `午後`, `夜`, `深夜` (cells #78..#81) | Board status character name plates & time-of-day banners |
| 25 | `board/cell/config` | Sprite (`NCBR/NCER`) | `タイトルへもどりますか？`, `ゲームを中断しますか？`, `ゲームコンフィグ`, `ゲーム中断`, `オプション`, `タイトルへ`, `もどる`, `はい`, `いいえ` | Board pause/config popup menu |
| 25b | `board/cell/brd_cha_01` | Sprite (`NCBR/NCER`) | `メニュー` (cell #69) | Board bottom-screen top-right X-button Menu tab |
| 26 | `select/cell/crs_chr` | Sprite (`NCBR/NCER`) | `コース選択`, `学校補習`, `海外旅行`, `林間学校` | Course selection screen (cells #0..#3) |
| 27 | `select/cell/eiga_chr` | Sprite (`NCBR/NCER`) | `ジャンル選択`, `コメディ`, `動物モノ`, `恋愛モノ`, `歴史モノ`, `ホラー`, `サクセスストーリー` | Movie genre selection screen (cells #1..#7) |
| 28 | `select/cell/sentaku_chr` | Sprite (`NCBR/NCER`) | `キャラクター選択`, `コロネ`, `まろん`, `さんご`, `あいら`, `サリエル`, `ドリス` | Character selection screen (cells #1, #18..#25) |
| 29 | `extra/screen/extra_cg_bg` | BG (`NCGR/NSCR`) | `B もどる`, `ミニゲーム` | Extras CG gallery BG |
| 30 | `extra/cell/extra_cg_pt` | Sprite (`NCBR/NCER`) | `CGモード` | Extras CG gallery tab (#0) |
| 31 | `extra/cell/extra_minia_pt` | Sprite (`NCBR/NCER`) | `キャラ別`, `お尻ペンペン`, `CGモード`, `B もどる`, `キャスト・オフ`, `九死にテバサキ`, `治療は迅速に！`, `柔軟体操`, `ダッシュ&キャッチ`, `お金の価値は…` | Extras character-minigame selector (#0, #7..#15) |
| 32 | `extra/cell/extra_minib_pt` | Sprite (`NCBR/NCER`) | `お尻ペンペン`, `キャラ別`, `CGモード`, `B もどる` | Extras spanking-minigame selector (#0, #7..#9) |

---

## 2. Minigame tutorials, top-screen HUDs, and in-game sprites (`in scope`)

| # | Asset path (stem) | Type | Visible Japanese text | Notes |
|---|---|---|---|---|
| 33 | `mg00/screen/00bal_info00` (+ dup `mg10/screen/10pen_info00`) | BG (`NCGR/NSCR`) | `←十字ボタンでせつめいページ送り→`, `せつめい`, `はじめる`, `Aボタンではじめるよ。` | Korone Dash & Catch menu |
| 34 | `mg00/screen/00bal_info01..03` (3 screens) | BG (`NCGR/NSCR`) | `ダッシュ&キャッチ` title + 3-page tutorial text & button diagrams | Korone minigame instructions |
| 35 | `mg00/screen/00ball` | BG (`NCGR/NSCR`) | `ダッシュ&キャッチ`, `水たまりをさけてはしらせろぉ☆`, `追え!!` | Korone minigame top screen |
| 36 | `mg00/cell/00bal_uif` | Sprite (`NCBR/NCER`) | `ちかく`, `とおく`, `ジャンプ`, `ダッシュ`, `いくぞー！` | Korone minigame distance bar, buttons, shout (#0, #5..#10, #25) |
| 37 | `mg01/screen/01teb_info00` (+ dup `mg11/screen/11pen_info00`) | BG (`NCGR/NSCR`) | `せつめい`, `はじめる`, etc. | Maron minigame menu |
| 38 | `mg01/screen/01teb_info01..04` (4 screens) | BG (`NCGR/NSCR`) | `九死にテバサキ` title + 4-page tutorial (`制限時間守りきれ`, `おとりを活用せよ`, `結果こそ全て。`, etc.) | Maron minigame instructions |
| 39 | `mg01/screen/01teb_bg_up` | BG (`NCGR/NSCR`) | `九死にテバサキ`, `にげろー!`, `肉の方が好き`, `まもれ!` | Maron minigame top screen |
| 40 | `mg01/cell/01teb_tx` | Sprite (`NCBR/NCER`) | `ゲームスタート!`, `しつけ成功!`, `しつけ失敗!` | Start/success/fail banners (#0..#2) |
| 41 | `mg01/cell/01teb_uifnuko` | Sprite (`NCBR/NCER`) | `バクバク` | SFX text on eating animation (#0..#1) |
| 42 | `mg02/screen/02oka_info00` (+ dup `mg12/screen/12pen_info00`) | BG (`NCGR/NSCR`) | `せつめい`, `はじめる`, etc. | Sango minigame menu |
| 43 | `mg02/screen/02oka_info01..03` (3 screens) | BG (`NCGR/NSCR`) | `お金の価値は…` title + 3-page tutorial | Sango minigame instructions |
| 44 | `mg02/screen/02oka` | BG (`NCGR/NSCR`) | `お金の価値は…`, `回収するお金`, `拾う`, `落とす` | Sango minigame top screen |
| 45 | `mg02/cell/02oka_obj` (+ dup `temp/02oka_obj`) | Sprite (`NCBR/NCER`) | `スタート`, `ゴール`, `おかし` (awning), `いらっしゃい！` | Sango minigame sprites (**ARM9 loads `/temp/02oka_obj`**, edit both!) |
| 46 | `mg03/screen/03cst_info00` (+ dup `mg13/screen/13pen_info00`) | BG (`NCGR/NSCR`) | `せつめい`, `はじめる`, etc. | Doris Cast-Off minigame menu |
| 47 | `mg03/screen/03cst_info01..03` (3 screens) | BG (`NCGR/NSCR`) | `キャスト・オフ` title + 3-page tutorial (`制限時間。`, `あるべき姿にすべし!`, `シークレットセットもあるよ!`, etc.) | Doris minigame instructions |
| 48 | `mg03/screen/03cst` | BG (`NCGR/NSCR`) | `キャスト・オフ`, `制限時間がオーバーする前にどりすのパーツを付け替えて元の姿に戻してあげよう☆` | Doris minigame top screen |
| 49 | `mg03/screen/03cst_bg` | BG (`NCGR/NSCR`) | `秒` (next to timer) | Doris minigame bottom-screen BG |
| 50 | `mg04/screen/04ten_info00` (+ dup `mg14/screen/14pen_info00`) | BG (`NCGR/NSCR`) | `せつめい`, `はじめる`, etc. | Sariel minigame menu |
| 51 | `mg04/screen/04ten_info01..03` (3 screens) | BG (`NCGR/NSCR`) | `治療は迅速に!` title + 3-page tutorial (`切りきず`, `打ち身`, `体力ゲージ`, etc.) | Sariel minigame instructions |
| 52 | `mg04/screen/04ten` | BG (`NCGR/NSCR`) | `治療は迅速に!`, `切りきず`, `打ち身` | Sariel minigame top screen |
| 53 | `mg04/cell/04ten_uif` | Sprite (`NCBR/NCER`) | `秒` (#10; gauge already says `OK`) | Sariel minigame timer unit |
| 54 | `mg05/screen/05str_info00` (+ dup `mg15/screen/15pen_info00`) | BG (`NCGR/NSCR`) | `せつめい`, `はじめる`, etc. | Aira Stretch minigame menu |
| 55 | `mg05/screen/05str_info01..03` (3 screens) | BG (`NCGR/NSCR`) | `柔軟体操` title + 3-page tutorial | Aira minigame instructions |
| 56 | `mg05/screen/05str_bg_up` | BG (`NCGR/NSCR`) | `柔軟体操`, `ちょっと！画面を連打して、早く手伝いなさいよっ！`, `この部分でゲージをキープ！` | Aira minigame top screen |
| 57 | `mg05/cell/05str_tx` | Sprite (`NCBR/NCER`) | `ゲームスタート!`, `しつけ成功!`, `しつけ失敗!`, `成功!`, `失敗!` | Aira minigame banners (#0..#4) |
| 58 | `mg10..15/screen/10..15pen_info01..03` (18 screens) | BG (`NCGR/NSCR`) | `お尻ペンペン!` + `お尻を叩いてしつけちゃおゥ!` + 2 tutorial pages (same text across 6 character color themes) | Spanking minigame instructions (6 characters × 3 pages; share generator template!) |
| 59 | `mg10..15/screen/10..15pen_bg_up` (6 screens) | BG (`NCGR/NSCR`) | `お尻ペンペン!`, `てきとうな所で`, `3回やってここで止めるべし` | Spanking minigame top screen (6 characters) |
| 60 | `mg10..15/cell/10..15pen_gg` (6 sprite sheets) | Sprite (`NCBR/NCER`) | `あと`, `回` (#10), `つよさ` (#17..#24) | Spanking minigame gauge labels (6 character palettes) |
| 61 | `mg10..15/cell/10..15pen_tx` (6 identical copies) | Sprite (`NCBR/NCER`) | `ゲームスタート!`, `しつけ成功!`, `しつけ失敗!` | Start/success/fail banners (ARM9 loads `/mg10/cell/10pen_tx`, sync all 6) |

---

## 3. Event CGs with speech bubbles / story text (`in scope`)

| # | Asset path (stem) | Type | Visible Japanese text | Notes |
|---|---|---|---|---|
| 62 | `adv/screen/adv_cg_31` | BG (`NCGR/NSCR`) | `トリカブト` | Korone speech-bubble CG |
| 63 | `adv/screen/adv_cg_32` | BG (`NCGR/NSCR`) | `失礼いたしますわ、ご主人様` | Korone speech-bubble CG |
| 64 | `adv/screen/adv_cg_33` | BG (`NCGR/NSCR`) | `おかえりなさいませ` | Korone speech-bubble CG |
| 65 | `adv/screen/adv_cg_34` | BG (`NCGR/NSCR`) | `わかればよろちい` | Maron speech-bubble CG |
| 66 | `adv/screen/adv_cg_35` | BG (`NCGR/NSCR`) | `ごはんでちゅよ` | Maron speech-bubble CG |
| 67 | `adv/screen/adv_cg_36` | BG (`NCGR/NSCR`) | `兄たま` | Maron speech-bubble CG |
| 68 | `adv/screen/adv_cg_37` | BG (`NCGR/NSCR`) | `サラシ 締めなおしたいんだけど` | Sango speech-bubble CG |
| 69 | `adv/screen/adv_cg_38` | BG (`NCGR/NSCR`) | `ねこまんま` | Sango speech-bubble CG |
| 70 | `adv/screen/adv_cg_39` | BG (`NCGR/NSCR`) | `胸元がきっついんだよなー` | Sango speech-bubble CG |
| 71 | `adv/screen/adv_cg_40` | BG (`NCGR/NSCR`) | `…充填完了` | Doris speech-bubble CG |
| 72 | `adv/screen/adv_cg_41` | BG (`NCGR/NSCR`) | `気ニ入ッテ イタダケマシタ？` | Doris speech-bubble CG |
| 73 | `adv/screen/adv_cg_42` | BG (`NCGR/NSCR`) | `ノンビリシテイルノガ 一番デス` | Doris speech-bubble CG |
| 74 | `adv/screen/adv_cg_43` | BG (`NCGR/NSCR`) | `い、痛い…けど、し、幸せ…！` | Sariel speech-bubble CG |
| 75 | `adv/screen/adv_cg_44` | BG (`NCGR/NSCR`) | `こんな茶番劇の、どこが楽しいの…` | Sariel speech-bubble CG |
| 76 | `adv/screen/adv_cg_45` | BG (`NCGR/NSCR`) | `そんな恥ずかしいこと、人前では言えないよ…` | Sariel speech-bubble CG |
| 77 | `adv/screen/adv_cg_46` | BG (`NCGR/NSCR`) | `だ…だましたのねっ！` | Aira speech-bubble CG |
| 78 | `adv/screen/adv_cg_47` | BG (`NCGR/NSCR`) | `きゃはははははっ！たのしーっ！` | Aira speech-bubble CG |
| 79 | `adv/screen/adv_cg_48` | BG (`NCGR/NSCR`) | `あたしの傍から…離れて、いかないで` | Aira speech-bubble CG |
| 80 | `adv/screen/adv_cg_60` | BG (`NCGR/NSCR`) | `芽衣戸コロネ` (on classroom chalkboard) | Korone transfer-student intro CG |
| 81 | `adv/screen/adv_bg_43` | BG (`NCGR/NSCR`) | `海夢へ！ おはー 目玉焼き 作っておいたから チンして食べてね♥ はにぃより` | Honey's handwritten breakfast note on table |

*(Note: `extra/cell/extra_cg_thm02..05` contain tiny ~32×24 px gallery thumbnails of `adv_cg_31..48`; their speech bubbles are unreadable pixel specks at thumbnail scale and do not need separate redrawing unless desired.)*

---

## 4. Credits (`in scope` per D3)

| # | Asset path (stem) | Type | Visible Japanese text | Notes |
|---|---|---|---|---|
| 82 | `stf/screen/stf_00 .. stf_27` (28 screens) | BG (`NCGR/NSCR`) | Full Japanese staff & voice cast credits (white-on-black `stf_00..24`, black-on-white `stf_25..27`; `stf_21` has SuperSweep logo + composer names) | **Translate all 28 screens** cleanly via a shared credits generator script in Phase 6 |
| — | `stf/screen/stf_28` | BG (`NCGR/NSCR`) | `THIS SOFTWARE (C)2008 5pb.inc` | Already English |
| — | `stf/screen/stf_29` | BG (`NCGR/NSCR`) | `キモかわE!` logo | **Kept Japanese** (D5) |
| — | `stf/screen/stf_30` | BG (`NCGR/NSCR`) | `Dingo inc.` logo | Already English |

---

## 5. Environmental art & unused prototype files (not UI; documented for completeness)

- **Environmental background signage** (part of scenic illustrations, not UI; decide during Phase 6 whether to leave as Japanese world-art or localize):
  - `adv/screen/adv_bg_28`, `adv_bg_29`: `風間駅` (station sign)
  - `adv/screen/adv_bg_36`: `不法投棄禁止` (tiny wall sign at trash pile)
  - `adv/screen/adv_bg_41`: `シネタウン6` (cinema marquee)
  - `adv/screen/adv_bg_44`, `adv_bg_45`: `魔界` (partially cropped sign on Demon Realm gate)
  - `adv/screen/adv_cg_88`: `おもちゃ` (toy shop banner)
  - `board/screen/03kbs`: `ころね` (dog bowl on Korone's board background)
- **Unused / unreferenced in ARM9** (verified absent from `arm9.bin` path strings — do not waste work redrawing unless discovered live):
  - `temp/01pen_inf_ui`, `temp/02teb_inf_ui`, `temp/mg00_bg_02`, `temp/mg03_bg_01..mg07_bg_01`, `temp/scriptmain`, `temp/scriptsub`, `temp/title_bg_01..02`, `temp/title_dn_bg`, `temp/title_up_bg` (dev mockups)
  - `title/screen/omake_bg`, `title/cell/omake_chr` (old unused extras screen mockup)
  - `board/screen/brd_bg_01`, `board/screen/brd_bg_02` (old board mockup with `おりこうゲージ`, `けるべろす`)
  - `adv/screen/adv_bg_33` (placeholder sketch `adv_bg_33 山林`)
