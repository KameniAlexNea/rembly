import Link from "next/link";

export function LocaleSwitch({
  locale,
  path,
}: {
  locale: "en" | "fr";
  path: "sign-in" | "sign-up" | "dashboard";
}) {
  const nextLocale = locale === "en" ? "fr" : "en";
  return (
    <Link
      className="rounded-full border border-[var(--dark)]/15 bg-white px-4 py-2 text-sm font-semibold"
      href={`/${nextLocale}/${path}`}
      hrefLang={nextLocale}
    >
      {locale === "en" ? "Français" : "English"}
    </Link>
  );
}
