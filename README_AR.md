# Ali Baba Adventure — لعبة Pygame

## التشغيل
1. ثبّت بايثون 3.9 أو أحدث.
2. افتح الطرفية داخل هذا المجلد ونفّذ:
   `pip install -r requirements.txt`
   `python main.py`
   (على ويندوز: دبل كليك على `run_windows.bat`)

## التحكم
- أسهم أو WASD للحركة، Space للقفز، F للضرب بالسيف، Esc للإيقاف المؤقت، F11 ملء الشاشة.
- أزرار الشاشة تشتغل بالماوس أو اللمس.

## المراحل
1. **المرحلة 1 (منصات):** اجمع العملات والمفتاح الذهبي، اضرب الحراميّة اللابسين أسود بزر F (أو زر HIT) أو اقفز فوقهم، تجنب الأشواك والكرة الشائكة، ثم ادخل الباب.
2. **المرحلة 2 (اختر تحدياً):** خمسة تحديات (Match 3، ذاكرة، متاهة، رياضيات، الفروقات). يكفي تفوز بتحدٍّ واحد على الأقل ثم اضغط على الكنز للانتقال للمرحلة 3.
3. **المرحلة 3 (معبد المتاهة):** اجمع 3 مفاتيح، ادفع الصناديق، اضغط الأزرار لفتح البوابات، وتجنب الأشواك والسلايم والخفاش، ثم ادخل المصباح السحري.

## الصور
كل الصور المقصوصة في `assets/images` مرتبة في مجلدات: characters (الشخصية)، enemies (الأعداء)، items (العناصر)، ui (الواجهات)، doors، backgrounds. تقدر تستبدل أي صورة بنفس الاسم وتشتغل مباشرة.

## ملاحظات
- التقدم يُحفظ في `save.json`، والأصوات تتولد في `assets/sounds` (يمكن إعادة توليدها بـ `python make_sounds.py`).
- الخلفيات الثابتة (القائمة، النهاية، الخسارة، وشاشة التحديات) مبنية على صورك مباشرة.


## المرحلة 2 (جديدة)
سلالم وأكياس ذهب: اصعد بالسلالم، خذ المفتاح الذهبي، تجنّب الحرامية والبرميل (أو اقفز فوق رأس الحرامي لتهزمه)، ثم افتح الكنز.
التحكم: يمين/يسار = حركة، فوق (أو W) = تسلّق/قفز، تحت (أو S) = نزول، مسافة = قفز.
الفن مستخرج من الصورة المرجعية (`tools/ladders/`).


## بنية الكود (OOP)
كل الكود الآن كلاسات (بدون دوال أو متغيرات عامة)، ونفس الملفات والواجهة والسلوك بدون أي تغيير:
- `core.py`: `Config`, `Colors`, `Assets`, `TextRenderer`, `UI`, `TouchButton`, `InputReader`, `PauseMenu`, `Sound`, `SaveData`، والأساسات `Scene` (مجردة) و`Hero` و`LevelScene` (يرثها كل مرحلة).
- `main.py`: `Game` (النافذة، الحلقة الرئيسية، التنقل بين الشاشات).
- `screens.py`: `MenuScene`, `SettingsDialog`, `CompleteScene`, `GameOverScene`, `LevelFactory`.
- `level_platformer.py`: `PlatformerScene` + `Player`, `Sword`, والأعداء `Enemy` ← `Patroller` ← `Scorpion/Mace/Thief` و`Bat` (وراثة وتعدد أشكال).
- `level_ladders.py`: `LadderScene` + `LadderHero`, `Thief`, `Barrel`, `GoldBag`, `Ladder`, `Floor`, والمؤثرات `Effect` ← `FloatingText/Spark`.
- `level_temple.py` و`temple_logic.py`: `TempleScene`, `TempleHero`, `TempleArt`, `Temple`, `TempleEnemy`, `TempleSolver`.
- `make_sounds.py` و`tools/`: كلاسات أيضاً (`SoundGenerator`, `AssetBaker`, ...).
