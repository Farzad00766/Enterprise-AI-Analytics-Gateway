# گزارش تجمیعی FP-004 / FP004-D01 — ORACLE NEXUS

## ثبت پذیرش رسمی Owner

طبقه‌بندی جاری: **EAAG-FP-004_DUAL_PROFILE_IDENTITY_SESSION_ENGINEERING_ACCEPTED**.
انتشار: **PENDING_OWNER_PUBLICATION**.
[فایل واقعی پذیرش رسمی](13-development/fp-004-owner-engineering-acceptance.md).
Owner صریحاً نتیجهٔ مهندسی و reconciliation حفاظت را پذیرفته است؛ تأیید بصری
مجزاست. وضعیت‌های pending/blocked پایین فقط تاریخچهٔ قبلی‌اند.

## بسته‌شدن نهایی مهندسی

وضعیت جاری: **EAAG-FP-004_IMPLEMENTED_PENDING_OWNER_ACCEPTANCE**.
ماتریس نهایی: **۴۵ PASS، صفر FAIL/BLOCKED/NOT APPLICABLE** در دامنهٔ controlled.
[گزارش closure و شواهد هر معیار](13-development/fp-004-engineering-closure.md)،
[candidate در انتظار تأیید Owner](13-development/fp-004-owner-engineering-acceptance-candidate.md)،
[راهنمای اجرای دو پروفایل](13-development/fp-004-owner-startup.md).
پذیرش بصری/مهندسی Owner ادعا نشده؛ بخش‌های پایین تاریخچهٔ superseded هستند.

## آخرین وضعیت پس از رفع Docker

دو پروفایل واقعاً compose شده‌اند. migrationهای forward-only `fp004_001` و
`fp004_002` فقط روی هدف جدید اجرا شدند. آزمون نهایی ۸۱/۸۱ و رگرسیون runtime
۱۳+۶ موفق‌اند؛ HTTP واقعی و restart برنامه و PostgreSQL با همان volume/cluster
نیز موفق شد. [معماری، محدودیت‌ها و اجرا](13-development/fp-004-postgresql-executed.md).
این بخش، وضعیت BLOCKED checkpointهای قبلی پایین را supersede می‌کند.
پذیرش Owner هنوز اعلام نشده؛ تطبیق نهایی شواهد/انتشار باید از artifacts فعلی خوانده شود.

## آخرین اجرای Integrated Completion

وضعیت همچنان **EAAG-FP-004_BLOCKED** است، اما نسبت به گزارش قبلی تغییر اجرایی دارد:
Current Account اکنون از پورت مشترک سرویس و یک تراکنش برای session/Policy/Audit
استفاده می‌کند و دیگر به قفل Memory وابسته نیست. Memory به fixed-window SQL
و حفاظت از bootstrap subject اصلاح شد؛ تست disable با حساب synthetic عادی انجام
می‌شود. verifier اختصاصی base-target و تست‌های منفی آن نیز اضافه شدند.

اجرای تازه **۵۰ تست موفق** است؛ ۳۸ قبلی داخل همین مجموعه‌اند و دوباره جمع زده
نمی‌شوند. frontend بدون تغییر و شواهد ۱۳۸ تست آن بازاستفاده شده‌اند.
رگرسیون FP-002 نیز ۱۳ تست unit و ۶ تست HTTP واقعی loopback موفق داشت؛ مجموع
بدون تکرار آزمون‌های این اجرا **۶۹** است. Ruff موفق، معماری **۱۰۷ ماژول با صفر نقض**
و Foundation با JSON Schema/OpenAPI موفق بودند.
Docker Engine واقعاً در دسترس نبود؛ preflight متادیتا exit 1 داشت. هیچ محیط جدید،
اتصال DB، migration یا تست persistent اجرا نشد. B01/B02 و composition/harness
PostgreSQL هنوز تکمیل نشده‌اند؛ مشکل صرفاً نبود Docker نیست.

[جزئیات اجرای فعلی](13-development/fp-004-integrated-engineering-progress.md) و
[ماتریس A01–A45 و candidate بدون توصیهٔ پذیرش](13-development/fp-004-owner-engineering-acceptance-candidate.md).

بخش‌های بعدی گزارش اجرای قبلی را حفظ می‌کنند و با این checkpoint تکمیل می‌شوند.

## نتیجه

**EAAG-FP-004_BLOCKED** — پروفایل Memory کار می‌کند، اما PostgreSQL هنوز
پیاده‌سازی کامل ندارد؛ وضعیت صرفاً «در انتظار اجرای دیتابیس» نیست.
FP004-D01 / Option C به‌عنوان **OWNER_APPROVED** ثبت شده است.
هیچ پذیرش مهندسی Owner ادعا نمی‌شود. Gate A BLOCKED؛ Production DISABLED.

## baseline و حفاظت

شاخه `main`، HEAD برابر `099b56a421fb09cc192366299a02b187d0eac159` و tree برابر
`4219a140278078bc6d36c95256f84f5056296598` به‌صورت read-only تأیید شدند.
کارهای قبلی FP-004 حفظ شده‌اند. هیچ stage/commit/push/fetch/pull، اتصال PostgreSQL،
Docker، migration، fixture حفاظت‌شده یا ابزار تصویری اجرا نشد.
شواهد تاریخی و تغییرات فنی namespaceها بازنویسی نشده‌اند.

## معماری و reuse واقعی

برند، مارک هندسی، طراحی Login، Velora، localization، MotionPolicy و lazy routeها
بدون تغییر frontend حفظ شدند. `LocalIdentityService` تنها منطق احراز هویت،
bootstrap، throttle، صدور/اعتبارسنجی/ابطال نشست است. Argon2 و OpaqueTokens موجود
استفاده می‌شوند؛ هیچ سرویس موازی ایجاد نشده است.

Memory: `ControlledStore` و `MemoryAuditStore`، قفل و copy-on-write، پذیرش Audit
پیش از انتشار state؛ بدون دوام پس از restart.

PostgreSQL: آداپتورهای واقعی Identity/credential/session/throttle/bootstrap،
Governance grant، trusted context و Audit بررسی شدند؛ ماتریس مسئولیت، قرارداد،
آزمون و gap در [ارزیابی D01](13-development/fp-004-dual-profile-assessment.md) است.
انتخاب صریح پروفایل و رد امن PostgreSQL اجرا شده، **composition پایدار کارا ساخته
نشده** و آزمون mock به‌عنوان integration معرفی نمی‌شود.

## موانع فنی مشخص

- Audit PostgreSQL فقط organization scope می‌پذیرد؛ Identity/bootstrap رویداد
  platform تولید می‌کنند. SQL موجود platform audit را صریحاً رد می‌کند.
- capability پذیرفته‌شدهٔ Audit روی همان تراکنش Identity وجود ندارد؛ commitهای
  جداگانه atomicity را نقض می‌کنند.
- verifier به نام/marker تاریخی Slice02 قفل است و برای target جدید قابل استفاده
  نیست؛ نباید دور زده شود.
- current-account به قفل Memory وابسته است؛ معادل تراکنش DB هنوز ساخته نشده.
- throttle در Memory sliding و در SQL fixed-window است؛ guard SQL برای غیرفعال‌سازی
  bootstrap subject با رفتار Memory تفاوت دارد.

تغییر مرز امنیتی، grant یا migration بدون review جداگانه انجام نشد.

## امنیت، API و restart

POST `/api/v1/auth/login`، GET `/api/v1/auth/me`، POST `/api/v1/auth/logout`
بدون تغییر قرارداد باقی ماندند. principal-self Policy و Audit canonical اجباری،
هویت server-authoritative، رد headerهای هویتی و tenant، کوکی HttpOnly با scope محدود،
SameSite Strict، Origin دقیق و `X-EAAG-CSRF: 1` حفظ شدند.
استثنای نبود Secure فقط controlled numeric-loopback HTTP است.

نشست: absolute یک ساعت، idle پانزده دقیقه، digest سروری، اتصال به نسخهٔ credential،
وضعیت حساب و revocation. Memory با restart تمام state را از دست می‌دهد.
توکن از random ۳۲ بایتی است، signing key فرایندی ندارد؛ صحت restart در PostgreSQL
هنوز اثبات نشده است. Audit یا حساب durable ادعا نمی‌شود.

## وابستگی و اعتبارسنجی

برای D01 هیچ dependency نصب یا محیط حفاظت‌شده‌ای بررسی/تغییر نشد.
pinهای تاریخی SQLAlchemy/Psycopg/greenlet صرفاً reuse candidate هستند؛ review
حداقلی سازگاری، artifact، مجوز، hash و آسیب‌پذیری و مجوز نصب هنوز لازم است.

- گزارش قبلی backend واقعاً دارای log موفق ۲۸ تست بود؛ binding آن اصلاح شد.
- اجرای تازه: **۳۸ تست موفق** شامل ۲۸ قبلی و ۱۰ آزمون انتخاب/رد پروفایل.
- آزمون‌های تازه: Memory بدون DB و driver، config اجباری SQL، invalid profile،
  no-fallback، production denial، عدم انعکاس secret، نبود readiness جعلی و رد target
  تاریخی/role نامعتبر. این‌ها اثبات composition امنِ ردشونده‌اند، نه SQL parity.
- Ruff نخست ۸ خطای طول خط داشت؛ اصلاح و retry موفق شد. شکست اولیه حفظ شده است.
- معماری: **۱۰۶ ماژول، صفر نقض**.
- شواهد قبلی frontend: **۱۳۸ تست / ۱۱ فایل**، typecheck و build محصول/Studio؛
  بدون تغییر frontend تکرار نشدند. بررسی OpenAPI قبلی بدون تغییر قرارداد حفظ شد.
- نتایج تازه Foundation و scope دقیق در `fp004-foundation-results.json`؛
  results/log hashها در `fp004-d01-validation-results.json`.
- هیچ آزمون PostgreSQL یا durability اجرا نشده است؛ قراردادهای پایدار و harness
  اجرایی کامل نیز هنوز آماده نیستند.

## bundle و شواهد تصویری

build موجود با gzip مستقل هر artifact، level 9 و mtime صفر اندازه‌گیری می‌شود؛
جزئیات و مجموع در `fp004-bundle-evidence.json`. Vite قبلاً entry را 335.88kB،
Login را 33.94، shell را 8.87، Health را 9.61 و shared-src را 241.23 گزارش کرده بود.
کاهش entry نسبت به 628kB قبلی اثبات کاهش کل دانلود یا latency نیست.
سهم انحصاری Motion از chunk مشترک دقیقاً تفکیک نشده است.

اندازه‌گیری یکسان روی فایل‌های موجود (kB اعشاری، gzip level 9):

| بخش | خام kB | gzip kB |
|---|---:|---:|
| Entry | 335.888 | 106.955 |
| Login | 33.944 | 11.182 |
| Shell / AccountMenu | 8.870 | 3.299 |
| System Health | 9.616 | 3.311 |
| Shared src | 241.230 | 81.646 |
| measure / drag-measure / layout-fetched | 54.231 | 17.961 |
| PresentationControls | 1.419 | 0.768 |
| مجموع ۹ artifact JavaScript | **685.198** | **225.122** |

تفاوت gzip با گزارش Vite ناشی از روش فشرده‌سازی است؛ این جدول همهٔ فایل‌ها را
با یک روش اندازه‌گیری می‌کند، نه مقایسهٔ روش‌های متفاوت.
تصاویر قبلی `apps/web-console/screenshots/fp004/` حفظ شدند؛ تصویر جدیدی گرفته نشد.
پذیرش بصری با Owner است.

## راه‌اندازی، handoff و process

Memory:

```powershell
.\scripts\fp004-runtime.ps1 -PersistenceProfile memory -Bootstrap
.\scripts\fp003-node.ps1 -Task dev
```

رمز فقط در prompt تعاملی؛ حساب synthetic؛ هیچ رمز پیش‌فرضی وجود ندارد.
PostgreSQL فعلاً فقط diagnostic امن دارد و پیش از resource acquisition رد می‌شود:

```powershell
.\scripts\fp004-runtime.ps1 -PersistenceProfile postgresql -PostgreSQLPort 55484
```

پورت 55484 پیشنهادی است، نه رزروشده/تأییدشده.
[مراحل Owner و معیارهای pass/fail](13-development/fp-004-postgresql-owner-handoff.md).
اسکریپت preflight آماده است؛ workflow اجرایی protected هنوز مسدود/ناکامل است.

آخرین مشاهدهٔ read-only: listener بک‌اند روی 8765 با PID `23668` و frontend
روی 5173 با PID `32296` فعال‌اند؛ نام فرمان با runtime این task تطابق داشت.
این مشاهده اثبات profile/config یا readiness تازه نیست. هیچ processی در D01
شروع یا متوقف نشد؛ processهای موجود تغییر source جدید را الزاماً بارگذاری نکرده‌اند.

## انتشار و گام لازم

`fp004-publication-candidate.json` شامل تمام status، مسیرهای پیشنهادی، SHA-256،
bindings تاریخی و exclusions است؛ hash مستقل در
`fp004-publication-candidate.sha256`. این proposal موقت است، مجوز انتشار نیست.
برای فایل‌های untracked تاریخی فقط binding زمان capture موجود است؛ نبود snapshot
قدیمی را به‌عنوان اثبات مطلق preservation معرفی نمی‌کنیم.

گام لازم: review مکانیک platform Audit و single-transaction capability، verifier
هدف مجزا و parity lifecycle؛ سپس تکمیل adapters، migration پیشنهادی، قراردادهای
persistent و harness؛ در نهایت اجرای حفاظت‌شده فقط توسط Owner.
FP-005 شروع نشده و هیچ global VAL issue بسته نشده است.
