# گزارش نهایی FP-003 — استودیوی کامل کامپوننت و بنیاد فرانت‌اند

**به‌روزرسانی وضعیت فعال:** Owner صریحاً دامنهٔ مهندسی controlled-development را
با طبقه‌بندی `EAAG-FP-003_FRONTEND_FOUNDATION_ENGINEERING_ACCEPTED` پذیرفته است.
[رکورد رسمی پذیرش و محدودیت‌ها](13-development/fp-003-owner-engineering-acceptance.md).
عبارت‌های pending/ready پایین، توالی تاریخی گزارش و بازبینی پیش از پذیرش‌اند؛
نتایج اجرایی ۱۰۷ تست بدون تغییر حفظ شده‌اند. وضعیت آماده‌سازی انتشار:
`EAAG-FP-003_OWNER_ACCEPTED_READY_FOR_PUBLICATION`. Gate A همچنان BLOCKED و
Production همچنان DISABLED است.

**وضعیت نهایی: `EAAG-FP-003_IMPLEMENTED_PENDING_OWNER_ACCEPTANCE`**

این گزارش نتیجهٔ اجرای واقعی روی baseline `main` با commit `a6fcc072083700ae95ae3eca78dcf5d2dbd7175e` است.
Gate A همچنان **BLOCKED** و Production همچنان **DISABLED** است. هیچ commit، push، staging،
عملیات محافظت‌شده، تغییر backend، پایگاه داده، Docker، migration، اعتبارنامهٔ واقعی یا FP-004
انجام نشده است. این وضعیت به‌معنای پذیرش Owner نیست.

## دامنهٔ پیاده‌سازی‌شده

- **۲۷ کامپوننت واقعی**: ۲۴ کامپوننت درخواستی به‌همراه Stateful Button، Blur Fade و
  Dot Pattern حفظ‌شده؛ مجموع ۲۷ مورد با سورس‌های واقعی Velora، snapshotهای upstream،
  مجوز MIT و SHA-256. Dot Pattern همان export رسمی `DotPattern` از registry
  `grid-pattern` است و registry جعلی `dot-pattern` ساخته نشده است.
- **استودیوی فقط توسعه**: مسیر `/__dev/components` با ۱۰ دسته (توکن‌ها، تایپوگرافی،
  ناوبری، نمایش داده، کارت و چیدمان، پس‌زمینه‌ها، جلوه‌های بصری، دکمه‌ها، حرکت،
  فرایند و خط زمان). مسیر قدیمی `/design-system` فقط در توسعه به آن هدایت می‌شود و
  در build محصول وجود ندارد.
- **نمایش‌های واقعی و تعاملی**: همهٔ ۲۷ مورد mount می‌شوند؛ Data Grid حالت‌های
  عادی/بارگذاری/خالی/خطا، انتخاب، مرتب‌سازی و صفحه‌بندی دارد؛ Number Ticker مقدار
  ورودی را تغییر می‌دهد؛ Animated List افزودن/حذف واقعی آیتم دارد؛ Timeline رکوردهای
  زمانی مرتب با timestamp و وضعیت دارد؛ Multi-Step Loader ورودی‌های pending/completed/failed
  را دنبال می‌کند؛ Stateful Button فقط پس از resolve واقعی Promise موفقیت نشان می‌دهد.
- **کنترل‌های جهانی**: زبان فارسی/انگلیسی، جهت مستقل RTL/LTR، پوستهٔ مشترک
  light/dark، پیش‌نمایش کاهش حرکت و عرض محدود. حرکت پیش‌نمایش به‌طور پیش‌فرض متوقف
  است و کنترل play/pause دارد. کاهش حرکت سیستم‌عامل با `prefers-reduced-motion`
  قفل می‌شود و قابل بازنویسی نیست؛ `MotionPolicy` تو‌در‌تو نیز کاهش والد را تضعیف نمی‌کند.
- **جداسازی محصول**: build عادی هیچ JS/chunk، route، متن ساختگی یا تصویر نمایشی
  استودیو را ندارد؛ `studio-dist` فقط یک artifact جداگانهٔ توسعه است. CSS محصول
  نیز stylesheet جلوه‌های استودیو را import نمی‌کند.
- **پس‌زمینه‌های تزئینی**: `aria-hidden` و غیرمسدودکننده (`pointer-events: none`)؛
  هیچ ادعای تله‌متری یا وضعیت عملیاتی ندارند.
- **مرز پروکسی توسعه**: فقط `GET` دقیق دو مسیر `/api/v1/health/live` و
  `/api/v1/health/ready` با Host عددی loopback و upstream ثابت `127.0.0.1:8765`.
  مسیرها/متدها/Host غیرمجاز، query و شکل‌های encoded/normalized رد می‌شوند؛ هدرهای
  authority حذف می‌شوند؛ خطای backend پاسخ 502 پاکیزه و بدون `X-Request-ID` ساختگی
  برمی‌گرداند. preview عادی پروکسی ندارد و مسیرهای Studio را رد می‌کند؛ CSP استودیو
  فقط منابع محلی را اجازه می‌دهد.
- **زنجیرهٔ ابزار ایزوله**: Node رسمی `26.15.0` LTS (Lithium) x64 با npm `11.21.3`
  در `.tools/node-v26.15.0-verified`؛ PATH سیستم تغییر نکرده و Node سیستم نصب/جایگزین
  نشده است. archive رسمی SHA-256 `879421a4…97f53`، executable مستقل رسمی SHA-256
  `833569f1…34588` با Authenticode معتبر و امضای OpenJS Foundation، و npm CLI
  SHA-256 `3ce7cba6…94e3e`. executable داخل ZIP (`0f5adbd4…dc73`) بازرسی شد اما
  هرگز اجرا نشد. اختلاف تاریخ متادیتا (صفحهٔ انتشار 2026-12-09 و index رسمی
  2026-12-07) ثبت شده است. نصب با `npm ci --ignore-scripts` انجام شد.
- **حفظ موارد موجود**: توکن‌های معنایی EAAG (`packages/shared-ui/src/tokens.css`)،
  شِل و System Health واقعی FP-002، snapshotهای shadcn/Radix، Pencil مرجع و فایل‌های
  تاریخی از جمله `docs/slice-07-2-final-publication-review.json` حفظ شدند.

## نتیجهٔ اعتبارسنجی نهایی (اجرای منسجم 2026-12-15)

فرمان اصلی: `pwsh -NoProfile -File scripts/validate_fp003_studio.ps1`

| مرحله | نتیجه |
|---|---|
| `versions` (Node/npm و مسیرهای فرزند) | موفق — Node `v26.15.0`, npm `11.21.3`, هر دو از `.tools/node-v26.15.0-verified` |
| `npm ci --ignore-scripts` | موفق — ۱۷۰ بسته نصب/بازبینی، ۰ آسیب‌پذیری |
| `npm ls --all` | موفق |
| `npm audit --json` | موفق — ۰ آسیب‌پذیری شناخته‌شده در ۲۱۴ بسته |
| `tsc --noEmit` | موفق |
| `build` محصول | موفق |
| `build:studio` جداگانه | موفق |
| تست‌ها (`vitest run`) | موفق — **۱۰۷ تست در ۸ فایل**، ۲.۹۳ ثانیه |
| معماری (`check_import_boundaries.py`) | موفق — ۱۰۲ ماژول، ۰ نقض |
| Foundation با JSON Schema/OpenAPI | موفق — ۵۰۲ فایل Markdown، ۳۴۱۳ لینک، ۲۶ Schema، ۴۱ عملیات OpenAPI، ۳۵۳ نمونهٔ OpenAPI (بازبینی نهایی پس از افزودن این گزارش) |
| مرور سورس رسمی ۲۷ registry | موفق — محتوای snapshotها با سورس رسمی فعلی یکسان، مجوز MIT |

جزئیات و هش لاگ‌ها در `docs/fp003-studio-command-results.json`،
`docs/fp003-studio-npm-validation.json` و `docs/fp003-studio-foundation-results.json`.

### مقایسهٔ واقعی bundle

| artifact | قبل | نهایی |
|---|---|---|
| main محصول | 496.50 kB / gzip 163.96 kB | **494.28 kB / gzip 163.14 kB** |
| catalogue اختیاری قبلی | 237.58 kB / gzip 71.82 kB | حذف از محصول؛ استودیو جداگانه |
| CSS محصول | 92.94 kB / gzip 15.92 kB | **91.43 kB / gzip 15.47 kB** |
| chunk استودیوی توسعه | — | ComponentStudio 256.63 kB / gzip 77.90 kB |
| CSS استودیوی توسعه | — | ComponentStudio 4.83 kB / gzip 1.33 kB |
| main JS در artifact استودیو | — | 496.88 kB / gzip 164.05 kB |

بررسی جداسازی build محصول: نبود chunk استودیو، نبود مسیر `/__dev/components`،
نبود ردیف‌های ساختگی و نبود تصاویر نمایشی در `dist` همگی تأیید شدند
(`docs/fp003-studio-build-evidence.json`).

### شواهد مرورگر و پروکسی

- همهٔ ۲۷ پیش‌نمایش در build جداگانهٔ استودیو با CSP محلی و فونت‌های بسته‌بندی‌شده
  mount و بررسی شدند؛ درخواست خارجی آزمایشی مسدود شد؛ خطای کنسول مرورگر ۰ بود.
- ۱۱ درخواست واقعی loopback روی dev server: مسیرهای مجاز 200، مسیر/متد/Host
  غیرمجاز 404/405/403 بدون `X-Request-ID`؛ در حالت خاموشی backend پاسخ 502 با
  `backend_unavailable` و بدون شناسهٔ ساختگی. preview عادی `/__dev/components`،
  `/design-system` و `/api/...` را رد کرد.
- تعامل واقعی System Health با backend FP-002: Liveness=Alive و Readiness=Ready؛
  در خاموشی موقت backend وضعیت «Backend unreachable» بدون داده ساختگی نمایش داده شد
  و سپس backend اصلی دوباره روی `127.0.0.1:8765` راه‌اندازی و `ready` تأیید شد.
- ۱۵ اسکرین‌شات واقعی در `apps/web-console/screenshots/studio-final/`:
  نمای کلی، ناوبری، نمایش داده، کارت/چیدمان، پس‌زمینه، جلوه‌ها، دکمه‌ها، خطای
  Multi-Step Loader، Timeline، فارسی RTL، تیره، کاهش حرکت، عرض ۳۹۰px، System Health
  و Backend unavailable.
- قفل کاهش حرکت سیستم‌عامل با تست خودکار (شبیه‌سازی `prefers-reduced-motion`) و
  تست `MotionPolicy` تو‌در‌تو پوشش داده شد. مرورگر موجود قابلیت emulation سطح‌OS
  را برای اسکرین‌شات فراهم نکرد؛ اسکرین‌شات کاهش حرکت با کنترل دستی همان حالت است.

## انتشار و محدودیت‌های صریح

- فهرست انتشار نهایی و هش فایل‌ها: `docs/fp003-studio-publication-inventory.json`
  (شاخه، HEAD، tree، وضعیت Git، مسیرهای پیشنهادی، exclusions و هش‌ها). staging یا
  commit انجام نشد.
- خروجی‌های محلی `node_modules/`، `dist/`، `studio-dist/`، `.tools/` شامل زنجیرهٔ
  ابزار/دانلودها/لاگ‌ها، cacheها و خروجی‌های موقت مرورگر از انتشار خارج‌اند.
  اسکرین‌شات‌های قدیمی‌تر FP-003 و `docs/slice-07-2-final-publication-review.json`
  به‌صورت عامدانه از فهرست انتشار خارج‌اند اما فایل‌هایشان پاک نشده‌اند.
- `resources/images/` و migrationها و شواهد تاریخی دست‌نخورده‌اند.
- امضای PGP آرشیو Node بررسی نشد؛ checks انجام‌شده HTTPS manifest، SHA-256 پین‌شده و
  Authenticode ویندوز بودند. اسکریپت `setup-fp003-node.ps1` در این نوبت دوباره
  end-to-end با شبکه اجرا نشد چون زنجیرهٔ تأییدشده از قبل موجود بود و اسکریپت
  حفظ زنجیرهٔ موجود را الزامی می‌داند؛ `fp003-node.ps1` تمام وظایف نهایی را اجرا کرد.
- PostgreSQL، Docker، migration، اعتبارنامهٔ واقعی، عملیات محافظت‌شده، FP-004،
  staging، commit/merge/push و وابستگی جدید خودکار اجرا یا اضافه نشدند. Gate A
  همچنان BLOCKED و Production همچنان DISABLED است.

**وضعیت: `EAAG-FP-003_IMPLEMENTED_PENDING_OWNER_ACCEPTANCE`**

## بازبینی نهایی آمادگی انتشار

نتیجهٔ بازبینی محدود: `EAAG-FP-003_READY_FOR_OWNER_ACCEPTANCE`؛ نه پذیرش Owner.
Gate A همچنان BLOCKED و Production همچنان DISABLED است.

- diff کامل `scripts/validate_foundation.py` فقط افزودن `".tools"` به مجموعهٔ
  استثناهای پیمایش Markdown در خط ۱۱۴ است (پس از `"node_modules"`). به‌این‌ترتیب
  مستندات دانلودشدهٔ ابزار محلی وارد بررسی لینک/تعریف نیازمندی مخزن نمی‌شوند؛
  استثنا فقط پوشهٔ ریشهٔ `.tools` است. کنترل وجود artifactهای manifest،
  محتوای مستندات الزامی، ADRها، Schema، OpenAPI و تمام کنترل‌های محافظت‌شده
  بدون تغییر مانده‌اند؛ هیچ کنترل الزامی حذف یا دور زده نشده است.
- منشأ هشدار `[lightningcss minify] Unknown at rule: @theme`، بلوک
  `@theme inline` در `packages/shared-ui/src/velora/effects.css` است که از
  `studio.css` نیز به‌صورت CSS عادی وارد می‌شود. مرورگر این بلوک تکراری
  compile-time را تفسیر نمی‌کند، اما قواعد لازم بی‌اثر نشده‌اند:
  `src/index.css` همان تعاریف را با `@reference` در کامپایل Tailwind ثبت کرده
  و خروجی واقعی شامل utilityهای رنگ برند و انیمیشن است؛ stylesheet استودیو
  keyframeها، متغیرهای `:root` و قواعد preview را دارد. هشدار در این ترکیب
  بی‌ضرر است؛ اصلاح کد/build لازم نبود و هیچ تست موفقی تکرار نشد.
- اندازه‌های gzip همگی برای یک فایل خام با SHA-256 یکسان‌اند، نه فایل‌های
  متفاوت. Vite 8.4.3 از `native:reporter` / `viteReporterPlugin` در Rolldown
  استفاده می‌کند؛ محاسبهٔ مستقل `gzip.compress(..., mtime=0)` در Python 3.12
  پیش‌فرض سطح ۹ با zlib 1.3.1 است. encoder/سطح و گردکردن گزارش متفاوت‌اند؛
  عدد Vite را نباید اندازهٔ دقیق gzip تولیدشده توسط سرور دانست. برای نمونه:
  main محصول خام 494280 بایت است؛ Vite برابر 163.14 kB گزارش کرده و Python
  سطح ۹ برابر 160961 بایت (160.961 kB)؛ chunk استودیو خام 256635 بایت،
  Vite برابر 77.90 kB و Python برابر 76851 بایت (76.851 kB) است.
  حتی Node محلی (zlib `1.4-02826db`) برای main در سطح ۹ مقدار 161326 بایت
  می‌دهد. شواهد مستقل `gzipBytes` بر مبنای Python هستند؛ جدول بالا بر مبنای Vite.
- الزام adoption برای بسته‌های آینده در
  `docs/13-development/product-roadmap-decisions.md` و
  `docs/09-frontend/design-system.md` و نقشهٔ کاربرد
  `apps/web-console/src/features/design-system/catalogue.ts` ثبت شده است:
  ۲۷ جزء انتخاب‌شدهٔ واقعی، سورس/مجوز، توکن مشترک، reduced motion و قرارداد
  presentation؛ استفادهٔ مناسب محصول، نه مجوز اجرای ماژول‌های آینده.
- inventory پیش از بازبینی ۱۷۷ مسیر و بدون اختلاف هش بود. پس از افزودن همین
  یادداشت، inventory و هش‌ها بازتولید شدند؛ مسیر جدیدی اضافه نشد.
- وضعیت مشاهده‌شدهٔ فرایندها در بازبینی: backend با PID 868 روی
  `127.0.0.1:8765` پاسخ `ready` می‌دهد؛ Vite توسعه با PID 36688 و executable
  ایزوله روی `127.0.0.1:5173` فعال است؛ روی 5174 listener وجود ندارد.
  در این بازبینی هیچ فرایندی شروع یا متوقف نشد. محصول توسعه:
  `.\scripts\fp003-node.ps1 -Task dev` و `/system-health`؛ استودیو:
  `.\scripts\fp003-node.ps1 -Task studio` و `/__dev/components` روی همان
  dev server. این دو فرمان را هم‌زمان اجرا نکنید؛ اگر 5173 فعال است فقط URL
  موردنظر را باز کنید. راه‌اندازی backend در صورت خاموشی، در بخش startup
  سند `docs/13-development/fp-003-component-studio.md` آمده است.
