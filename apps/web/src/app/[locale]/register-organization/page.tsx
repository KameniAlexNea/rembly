import Link from "next/link";
import { notFound } from "next/navigation";

import { LocaleSwitch } from "@/components/locale-switch";
import { RegisterOrganizationForm } from "@/components/register-organization-form";
import { getMessages, isLocale } from "@/i18n/messages";

export default async function RegisterOrganizationPage({
  params,
}: {
  params: Promise<{ locale: string }>;
}) {
  const { locale } = await params;
  if (!isLocale(locale)) {
    notFound();
  }
  const messages = getMessages(locale);

  return (
    <main className="flex min-h-screen items-center justify-center bg-[#eef3f0] px-4 py-8 sm:px-6">
      <div className="grid w-full max-w-6xl overflow-hidden rounded-[1.75rem] bg-white shadow-[0_24px_70px_-24px_rgba(15,42,34,0.35)] lg:grid-cols-[1.02fr_0.98fr]">
        <section className="relative m-3 hidden flex-col justify-between overflow-hidden rounded-[1.35rem] bg-[var(--dark)] p-10 text-white lg:flex">
          <div className="absolute -right-24 top-24 h-72 w-72 rounded-full bg-[var(--accent)]/10 blur-3xl" />
          <div className="relative">
            <Link
              className="inline-flex items-center gap-2.5 text-xl font-bold tracking-tight"
              href={`/${locale}`}
            >
              <svg aria-hidden="true" className="h-7 w-7" viewBox="0 0 32 32">
                <path
                  d="M5 22c0-9 6-15 21-16-1 13-7 20-16 20-2 0-4-.4-5-1Z"
                  fill="var(--accent)"
                />
                <path d="M7 26 21 12" stroke="var(--dark)" strokeLinecap="round" strokeWidth="2" />
              </svg>
              rembly
            </Link>
            <h1 className="mt-12 max-w-md text-4xl font-bold leading-[1.12] tracking-[-0.04em]">
              {messages.registerPromoHeading}
            </h1>
            <p className="mt-5 max-w-sm text-sm leading-6 text-white/70">
              {messages.registerPromoDescription}
            </p>
          </div>

          <div className="relative my-10 h-64">
            <div className="absolute inset-x-6 top-0 h-40 rounded-2xl border border-white/10 bg-white/5 p-4">
              <div className="flex gap-1.5">
                <span className="h-2 w-2 rounded-full bg-[var(--accent)]/70" />
                <span className="h-2 w-2 rounded-full bg-white/20" />
                <span className="h-2 w-2 rounded-full bg-white/20" />
              </div>
              <div className="mt-4 space-y-2">
                <div className="h-2 w-2/3 rounded bg-white/10" />
                <div className="h-2 w-1/2 rounded bg-white/10" />
                <div className="h-2 w-3/4 rounded bg-white/10" />
              </div>
            </div>
            <div className="absolute left-0 top-8 w-36 rounded-xl border border-white/15 bg-[var(--dark)]/95 p-3 shadow-xl backdrop-blur">
              <div className="h-14 rounded-lg bg-white/90" />
              <p className="mt-2 text-[10px] text-white/60">{messages.registerPromoReceiptLabel}</p>
              <p className="text-sm font-bold">{messages.registerPromoReceiptAmount}</p>
              <span className="mt-1.5 inline-flex items-center gap-1 rounded-full bg-[var(--accent)]/15 px-2 py-0.5 text-[9px] font-semibold text-[var(--accent)]">
                ✓ {messages.registerPromoApproved}
              </span>
            </div>
            <div className="absolute right-0 top-20 w-40 rounded-xl border border-white/15 bg-[#173a30] p-3 shadow-xl">
              <svg aria-hidden="true" className="h-14 w-full" preserveAspectRatio="none" viewBox="0 0 120 56">
                <path
                  d="M2 46 C22 42 28 24 46 30 C64 36 72 12 96 16 C106 18 113 10 118 6"
                  fill="none"
                  stroke="var(--accent)"
                  strokeLinecap="round"
                  strokeWidth="3"
                />
              </svg>
              <div className="mt-1 flex items-end justify-between">
                <span className="text-base font-bold">+18%</span>
                <span className="pb-0.5 text-[9px] text-white/60">{messages.registerPromoTimeSaved}</span>
              </div>
              <div className="mt-1 flex items-end justify-between">
                <span className="text-xs font-semibold text-[var(--accent)]">
                  {messages.registerPromoPaperless}
                </span>
              </div>
            </div>
            <div className="absolute bottom-0 left-1/2 w-56 -translate-x-1/2 rounded-xl bg-white p-3 text-slate-900 shadow-2xl">
              <p className="text-[10px] text-slate-500">{messages.registerPromoPaid}</p>
              <div className="mt-0.5 flex items-center justify-between gap-2">
                <span className="text-base font-bold">{messages.registerPromoPaidAmount}</span>
                <span className="rounded-full bg-emerald-50 px-2 py-0.5 text-[9px] font-semibold text-emerald-700">
                  ⚡ {messages.registerPromoInstant}
                </span>
              </div>
            </div>
          </div>

          <p className="relative text-xs text-white/60">{messages.registerTrust}</p>
        </section>

        <section className="flex flex-col">
          <header className="flex items-center justify-between gap-4 border-b border-slate-200 px-6 py-4 sm:px-10">
            <Link
              className="inline-flex items-center gap-2 text-lg font-bold tracking-tight lg:hidden"
              href={`/${locale}`}
            >
              rembly
            </Link>
            <div className="ml-auto flex items-center gap-4">
              <LocaleSwitch locale={locale} path="register-organization" />
              <span className="hidden text-xs text-slate-300 sm:inline">|</span>
              <p className="text-xs text-slate-500">
                {messages.alreadyHaveAccount}{" "}
                <Link
                  className="font-semibold text-[var(--primary)] hover:underline"
                  href={`/${locale}/sign-in`}
                >
                  {messages.signIn}
                </Link>
              </p>
            </div>
          </header>

          <div className="flex flex-1 flex-col justify-center px-6 py-8 sm:px-10">
            <span className="w-fit rounded-md bg-[#e8f6ee] px-2.5 py-1 text-[10px] font-bold uppercase tracking-wider text-[var(--primary)]">
              {messages.signUpEyebrow}
            </span>
            <h2 className="mt-4 text-3xl font-bold tracking-[-0.03em] text-slate-900">
              {messages.signUp}
            </h2>
            <p className="mt-2 max-w-lg text-sm leading-6 text-slate-500">
              {messages.signUpDescription}
            </p>
            <RegisterOrganizationForm locale={locale} messages={messages} />
          </div>

          <footer className="border-t border-slate-200 px-6 py-4 text-center text-xs text-slate-400 sm:px-10">
            {messages.registerSupportText}{" "}
            <span className="font-semibold text-[var(--primary)]">{messages.registerSupportLink}</span>
          </footer>
        </section>
      </div>
    </main>
  );
}
