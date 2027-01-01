<div align="center">

<img src="docs/images/installer-welcome.png" alt="برنامج تثبيت التعريب" width="860">

# تعريب Kingdom Hearts 358/2 Days

**تعريب كامل لنسخة الكمبيوتر الأصلية ([khdays-port](https://github.com/Yokimitsuro/khdays-port))**<br>
الحوار والأفلام والقوائم والدروس واليوميات، بعربية فصحى بسيطة

![النصوص](https://img.shields.io/badge/النصوص-8%2C720-F6B24A?style=for-the-badge&labelColor=1B100A)
![إصدار اللعبة](https://img.shields.io/badge/إصدار_اللعبة-0.1.5-D23A22?style=for-the-badge&labelColor=1B100A)
![الأنظمة](https://img.shields.io/badge/Windows_·_Linux-ECD3B5?style=for-the-badge&labelColor=1B100A)

### [⬇ تحميل الإصدار الأخير](../../releases/latest)

[العربية](#التثبيت) · [English](#english)

</div>

<div dir="rtl">

## ماذا عرب؟

| القسم | الحالة |
|---|:---:|
| حوار القصة والمهمات (4,880 نصا) | ✅ |
| ترجمة الأفلام (25 فيلما) | ✅ |
| القوائم والإعدادات والمتجر | ✅ |
| الأسلحة والقدرات والأغراض وأوصافها | ✅ |
| ملخصات المهمات والدروس | ✅ |
| اليوميات والتقارير السرية وملفات الأعداء | ✅ |
| الشاشات المرسومة: القائمة والنتائج والمتجر وشعار البداية | ✅ |

الحروف متصلة ومن اليمين إلى اليسار، بخط مرسوم خصيصا على شكل خط اللعبة، ولكل شخصية أسلوبها في الكلام.

**ما بقي بالإنجليزية:** سطران واسم محروقة داخل فيديوهين، ولقطات الشرح داخل الدروس، وكلمات صغيرة مثل `PRESS START` و`LINK`، وشاشات اللعب الجماعي، وأسماء فريق العمل.

## التثبيت

تحتاج أولا إلى اللعبة نفسها مثبتة بالإصدار 0.1.5 من البطاقة الأوروبية. شغلها مرة واحدة ثم أغلقها.

### الطريقة الأولى: البرنامج

<div align="center"><img src="docs/images/installer-progress.png" alt="شاشة التثبيت" width="700"></div>

1. حمل `KHDays-Arabic-Windows.exe` من [صفحة الإصدارات](../../releases/latest).
2. شغله. يجد مجلد اللعبة وحده، وإن لم يجده فاختره.
3. اضغط «ثبت التعريب».

ملف واحد لا يحتاج إلى تثبيت. يحفظ ملفات اللعبة الأصلية قبل أي تغيير، ويعيدها إن فشل التثبيت أو إن أزلت التعريب منه. قد ينبهك ويندوز لأن البرنامج غير موقع.

للتجربة بلا أي تغيير في اللعبة: `KHDays-Arabic-Windows.exe --demo`

### الطريقة الثانية: النسخ واللصق

1. حمل `KHDays-Arabic-Manual.zip` وفك ضغطه.
2. انسخ ما في مجلد `1 - التعريب` إلى مجلد اللعبة، واختر الاستبدال.
3. انسخ ما في مجلد `2 - الإعدادات` إلى مجلد اللعبة، واختر الاستبدال.

الخطوة 3 ترجع أزرار اللعبة وإعداداتها إلى الافتراضي، ولا تمس تقدمك. البديل عنها وطريقة الإزالة في `اقرأني.txt`.

### لينكس

اللعبة ليست لها نسخة لينكس بعد، فتعمل نسخة ويندوز عبر Wine أو Proton. التعريب ملفات عادية، فتثبته بإحدى طريقتين:

- **البرنامج:** حمل `KHDays-Arabic-Linux-x64.tar.gz`، وفك ضغطه كاملا، وشغل `khdays-arabic`. يحتاج إلى المكتبة `webkit2gtk-4.1`.
- **النسخ واللصق:** الخطوات نفسها أعلاه، داخل مجلد `drive_c` الخاص بالبيئة.

برنامج التثبيت بني وجرب على لينكس، أما اللعبة معربة فلم تجرب إلا على ويندوز.

## أسئلة

**لماذا يشغل التعريب خيار Native code؟** اللعبة تكتب الحوار حرفا حرفا من اليسار، فيظهر العربي معكوسا أثناء الكتابة. إضافة صغيرة (مصدرها في [`tools/plugin`](tools/plugin/instant_text.c)) تظهر الجملة كاملة. يمكنك إيقافها من خيارات البرنامج.

**حدثت اللعبة واختفى التعريب؟** شغل البرنامج وثبته من جديد. إن كان إصدار اللعبة غير 0.1.5 فقد لا يعمل بعضه.

**وجدت خطأ في الترجمة؟** افتح Issue ومعه صورة.

## محتوى المستودع

| المجلد | المحتوى |
|---|---|
| [`03_translation`](03_translation/) | الترجمة، ملف TSV لكل قسم |
| [`app`](app/) | برنامج التثبيت، مكتوب بلغة Rust |
| [`tools`](tools/) | أدوات بناء النصوص والخط والصور |

**تنبيه:** ملفات الترجمة فيها أحداث القصة كاملة.

لبناء البرنامج: `cargo build --release` داخل مجلد `app`. ملفات اللعبة غير موجودة في الكود، وتحتاج أدوات البناء إلى نسختك الخاصة منها.

</div>

---

## English

Complete Arabic translation of the [KH 358/2 Days native PC port](https://github.com/Yokimitsuro/khdays-port) **0.1.5** (European card): story, movies' subtitles, menus, items, missions, tutorials, diaries and painted screens. About 8,720 texts.

- **Installer:** `KHDays-Arabic-Windows.exe`, one file written in Rust. It finds the game, keeps the original files, and gives them back on removal. `--demo` shows every step without changing anything.
- **By hand:** `KHDays-Arabic-Manual.zip`, copy and paste into the game folder.
- **Linux:** the port has no Linux build yet and runs through Wine or Proton. `KHDays-Arabic-Linux-x64.tar.gz` is a native build of the installer (needs `webkit2gtk-4.1`). The Arabic game itself has only been tested on Windows.

## License

Code: MIT ([LICENSE](LICENSE)). Cairo font: SIL Open Font License ([OFL](app/ui/fonts/OFL-Cairo.txt)).

An unofficial fan project, not connected to Square Enix or Disney. KINGDOM HEARTS, its text, pictures and logo belong to Disney and Square Enix. You need your own copy of the game.

<div align="center"><br><sub>E X E L I G H T</sub></div>
