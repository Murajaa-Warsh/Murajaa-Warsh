مراجعة الحفظ برواية ورش — مشروع تطبيق أندرويد (الإصدار 0.1)

طريقة بناء ملف APK
------------------
الطريقة 1: Android Studio على حاسوب
  1. File > Open ثم اختر مجلد MurajaaWarsh.
  2. انتظر حتى تنتهي المزامنة (Gradle sync) في المرة الأولى، فهي تحتاج إلى الإنترنت.
  3. Build > Build App Bundle(s) / APK(s) > Build APK(s).
  4. الملف الناتج: app/build/outputs/apk/debug/app-debug.apk

الطريقة 2: GitHub دون حاسوب
  1. ارفع محتوى هذا المجلد كما هو إلى مستودع جديد.
  2. يبني GitHub الملف تلقائياً: تبويب Actions > build-apk > Artifacts > murajaa-warsh-apk.

تنبيه: لا تحوّل ملف index.html وحده بأداة "HTML إلى APK"، لأن الاستماع يعمل
من خلال الملف MainActivity.java، ولن يعمل بدونه.

بعد التثبيت
-----------
- عند أول ضغطة على الميكروفون يطلب التطبيق إذن الميكروفون.
- الاستماع يحتاج إلى البيانات أو الواي فاي. أما المصحف والبحث فيعملان دون إنترنت.
- يعتمد الاستماع على خدمة Google للتعرّف على الكلام في الهاتف.

مكان الملفات
------------
- صفحة المصحف وبياناته وخطه: app/src/main/assets
- كود التطبيق: app/src/main/java/com/warsh/murajaa/MainActivity.java

الخط
----
خط ورش في assets/warsh.ttf معدَّل بنقط مشرقية: القاف بنقطتين، والفاء بنقطة فوقها، والنون في آخر الكلمة بنقطة.
التعديل يجريه tools/mashriqi_dots.py ثم tools/nun_dots.py على الخط الأصلي UthmanicWarsh-v-3.0.ttf.
بيانات الصفحات (assets/warsh-data.json) يصنعها tools/prep.py من data/mushaf/warsh.json في quran-ws/quran-text.

المصدر
------
النص وخط ورش: مجمع الملك فهد لطباعة المصحف الشريف (الإصدار 3.0)،
عبر بيانات quran-ws/quran-text (رخصة CC BY 4.0).
