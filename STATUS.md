# Kingdom Hearts 358/2 Days (native port) — حالة التعريب
> معيار التنظيم: L10N-STD 1.0 · المحرك: other · إصدار اللعبة: 0.1.5 · يملك الملف: tech

## المرحلة الحالية
- A) الاستطلاع

<!-- AUTO:PROGRESS -->
(يحدث بـ `python tools/l10n_ws.py status --write`)
<!-- /AUTO:PROGRESS -->

## الحقائق المثبتة (كل سطر بدليل: أمر + ناتج، أو لقطة في 08_qa/shots)
- المحرك:
- مكان النص:
- الترميز:
- قرار العرض: (project.json → render، والقرار في 00_admin/DECISIONS.md)
- الخط:

## خط البناء
- كامل: `python tools/l10n_ws.py build` (الخطوات في project.json → pipeline، والمتغيرات في vars)
- السجلات: 06_build/logs/

## المفتوح
- [ ]

## السقوف التقنية الموثقة
-

## آخر تحديث
- 2026-12-31 — tech — إنشاء المشروع

## 2026-12-31
- Font: tools/arfont.py (hand-drawn 1px Arabic, 12 rows) -> 07_patch/fonts/*.nftr (10, 10s, 10all). eu_08/08s not done.
- Text: tools/build_text.py; 03_translation/tables/ngm.csv injected into 06_build/testgame only.
- Checked by tools only (08_qa/shots/proof_*.png are mockups). NEXT: in-game check of New Game screen.
- Open: story dialogue files not located yet; story = Opus; MSA only, no dialects.
- In-game check OK (08_qa/shots/ingame_newgame_v1.jpg): render mode = visual, confirmed. Then fixed medial ain + right-aligned multi-line text (not yet re-checked in game).
- Menus: 718 strings (03_translation/ui_ar.tsv) built into testgame; widths checked by tool, only New Game seen in game.
- Left: db_en.p2 (items/panels), tutorials (ttr/msl), rpt_en+enm_en (reports), mnl_en + story dialogue (Opus), image text (titles, buttons), movie subtitles, 8px fonts.
- In-game: all New Game screens OK (user screenshots). Redrew medial sad/ain, aligned warning line; not yet re-seen in game.
- Font v2: tools/arfont.py redrawn (10px), 8px Arabic added (08, 08s; cell size unchanged), 2px TITLE letters for the title buttons. All five fonts built into 07_patch/fonts + testgame. Sheets: 08_qa/shots/font_{10,08}_specimen.png. Not yet seen in game.
- db_en.p2: all item/panel/weapon strings translated (03_translation/db_ar.tsv), built into test copy, not seen in game.
- Arabic logo (tools/build_logo.py, mods/arabic): seen on the title screen in game, OK. Intro fade and movies not checked.
- Tutorials (ttr_en.dat): 206 strings translated (03_translation/ttr_ar.tsv), built into test copy, not seen in game.
- Missions (msl_en.msi): 267 unique strings (789 slots, 273 records) translated (06_build/msl_batch.py writes 03_translation/msl_ar.tsv; python tools/build_msl.py <game dir>). Unchanged rebuild byte-identical; built into testgame, not seen in game.
- Missions (msl_en) built and proofread; gender/wording fixes made directly in msl_ar.tsv (do not rerun 06_build/msl_batch.py).
- Movies: 399 subtitle lines built as mod (tools/build_movies.py), proofread; not seen in game. Video 839 (2 lines) and a painted name in 804 stay English.
- Dialogue: 4880 texts (6966 lines) in 03_translation/ev_ar.tsv (scenes) and mi_ar.tsv (missions), built by tools/build_events.py as mod files; font_eu_10. Runs in any order with build_movies.py (same bytes both ways). Unchanged rebuild byte-identical. Not seen in game; second review pending (08_qa/audit/events_review.csv).
- Dialogue limits: a text is at most 255 UTF-8 bytes, 188 px beside a portrait, 236 px without; the game types a line from its left end. ev/hint_en.z is a picture, still English.
- Diaries, enemy profiles, day titles, manual narration built (tools/build_diaries.py); sample proofread; not seen in game.
- Dialogue clipping fixed by line feed 12 in font_eu_10 (seen in game). Portrait lines narrowed to 176 px (not seen). Qirtas trial reverted.
- Instant talk text: tools/plugin/instant_text.c -> mods/arabic-text (needs [mods] native_code = on, enabled in the test copy). Plugin loads; effect not yet seen.
- Painted screens: tools/build_screens.py (menu, pause, game over, missions, results, shop, HUD, flying words); compared with originals in 08_qa/shots/screens.png, not seen in game. Left English: tutorial pictures, multiplayer lobby, INFORMATION bar, credits.
- INSTALLED on the main game (tools/install.py; undo with --undo, tested exact). Builders now read 01_original/pristine, never the installed game.
- Full line-by-line review of the story done (movies, 4880 dialogue texts, diaries): 53 fixes (08_qa/audit/full/fix_*.tsv, applied with tools/apply_fixes.py), rebuilt and installed on the main game. Not re-seen in game.
- Second strict pass: enemies, menus, settings, items, tutorials, mission briefs, whole second half of the story re-read; numbers and terms checked by script; fixes in 08_qa/audit/full/fix_d..j.tsv. Built and installed. Not seen in game: new longer menu lines (camera Manual/Auto help, anti-space ability, tutorial titles).
- App (app/, Rust: wry window + src/engine.rs): installs and removes the Arabization, opened by the .cmd beside Cargo.toml. After any text rebuild run tools/build_app.py to refresh app/payload. Main game handed over with tools/adopt_app.py. Tested install+remove on a clean copy: byte-exact. The picture and logo are official Square Enix/Disney art (kh.wiki.gallery) and the payload holds game files: both for personal use, not for publishing.
- Copy-and-paste install: app/التثبيت اليدوي (made by tools/build_app.py), tested on a clean copy; button on the first page of the app.
