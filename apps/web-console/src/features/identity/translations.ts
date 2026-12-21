import i18n from "../../app/i18n";
const en = {
  title: "Welcome to ORACLE NEXUS", subtitle: "Your governed enterprise data access workspace",
  description: "Sign in with your controlled-development identity. Access is verified by the server.",
  identifier: "Principal ID", password: "Password", show: "Show password", hide: "Hide password",
  login: "Sign in", signedIn: "Session established", failed: "Sign-in failed",
  denied: "Sign-in was not confirmed. Check your credentials or retry later; repeated attempts are rate limited.",
  checking: "Verifying server session…", unavailable: "The identity service is unavailable. No session is assumed.",
  invalid: "The server response could not be verified.", expired: "No valid session. Please sign in.",
  uncertain: "Logout could not be confirmed by the server. Sensitive views are closed; restore or retry when available.",
  account: "Current account", logout: "Sign out", loggedOut: "Signed out", restore: "Recheck session",
  controlled: "Controlled development only · Gate A BLOCKED · Production DISABLED",
  privacy: "No public registration, external SSO or password recovery is enabled.",
  session: "Server-managed session", authenticating: "Signing in…",
  reduce: "Reduce motion",
};
const fa: typeof en = {
  title: "به ORACLE NEXUS خوش آمدید", subtitle: "فضای کاری دسترسی تحت حاکمیت به داده‌های سازمانی شما",
  description: "با هویت توسعهٔ کنترل‌شده وارد شوید. دسترسی توسط سرور بررسی می‌شود.",
  identifier: "شناسهٔ Principal", password: "گذرواژه", show: "نمایش گذرواژه", hide: "پنهان کردن گذرواژه",
  login: "ورود", signedIn: "نشست برقرار شد", failed: "ورود ناموفق",
  denied: "ورود تأیید نشد. اطلاعات را بررسی کنید یا بعداً تلاش کنید؛ تلاش مکرر محدود می‌شود.",
  checking: "در حال بررسی نشست سرور…", unavailable: "سرویس هویت در دسترس نیست؛ وجود نشست فرض نمی‌شود.",
  invalid: "پاسخ سرور قابل تأیید نیست.", expired: "نشست معتبری وجود ندارد؛ وارد شوید.",
  uncertain: "خروج از سمت سرور تأیید نشد. نماهای حساس بسته‌اند؛ پس از دسترسی دوباره بررسی کنید.",
  account: "حساب فعلی", logout: "خروج", loggedOut: "خارج شدید", restore: "بررسی دوبارهٔ نشست",
  controlled: "فقط توسعهٔ کنترل‌شده · Gate A BLOCKED · Production DISABLED",
  privacy: "ثبت‌نام عمومی، ورود خارجی و بازیابی گذرواژه فعال نیست.",
  session: "نشست مدیریت‌شده توسط سرور", authenticating: "در حال ورود…",
  reduce: "کاهش حرکت",
};
i18n.addResourceBundle("en", "translation", { identity: en }, true, true);
i18n.addResourceBundle("fa", "translation", { identity: fa }, true, true);
