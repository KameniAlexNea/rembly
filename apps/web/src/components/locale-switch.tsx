import Link from "next/link";

export function LocaleSwitch({
  locale,
  path,
}: {
  locale: "en" | "fr";
  path:
    | ""
    | "sign-in"
    | "register-organization"
    | "dashboard"
    | "expenses"
    | "reports"
    | "budgets"
    | "reimbursements"
    | "settings";
}) {
  const nextLocale = locale === "en" ? "fr" : "en";
  return (
    <Link
      className="rounded-full border border-[var(--dark)]/15 bg-white px-4 py-2 text-sm font-semibold"
      href={`/${nextLocale}${path ? `/${path}` : ""}`}
      hrefLang={nextLocale}
    >
      {locale === "en" ? "Français" : "English"}
    </Link>
  );
}
