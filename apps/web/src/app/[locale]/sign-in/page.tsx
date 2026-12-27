import Link from "next/link";
import { notFound } from "next/navigation";

import { LocaleSwitch } from "@/components/locale-switch";
import { SignInForm } from "@/components/sign-in-form";
import { getMessages, isLocale } from "@/i18n/messages";

const SUPPORT_URL = "https://github.com/KameniAlexNea/rembly/issues";

export default async function SignInPage({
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
            <div className="mt-10 flex flex-wrap items-center gap-3 text-[10px] font-semibold uppercase tracking-wide">
              <span className="rounded-md border border-white/15 bg-white/5 px-2.5 py-1 text-white/80">
                {messages.signInSecureBadge}
              </span>
              <span className="text-white/50">{messages.signInPromoMeta}</span>
            </div>
            <h1 className="mt-4 max-w-md text-4xl font-bold leading-[1.12] tracking-[-0.04em]">
              {messages.signInPromoHeading}
            </h1>
            <p className="mt-5 max-w-sm text-sm leading-6 text-white/70">
              {messages.signInPromoDescription}
            </p>
          </div>

          <div className="relative my-10 h-64">
            <div className="absolute inset-x-8 top-2 h-40 rounded-2xl border border-white/10 bg-white/5 p-4">
              <div className="flex gap-1.5">
                <span className="h-2 w-2 rounded-full bg-[var(--accent)]/70" />
                <span className="h-2 w-2 rounded-full bg-white/20" />
                <span className="h-2 w-2 rounded-full bg-white/20" />
              </div>
              <div className="mt-4 space-y-2">
                <div className="h-2 w-2/3 rounded bg-white/10" />
                <div className="h-2 w-1/2 rounded bg-white/10" />
              </div>
            </div>

            <div className="absolute left-0 top-8 w-56 rounded-xl border border-white/15 bg-[var(--dark)]/95 p-4 shadow-xl backdrop-blur">
              <p className="text-[10px] font-semibold uppercase tracking-wide text-[var(--accent)]">
                {messages.signInVisualEmployee}
              </p>
              <div className="mt-3 flex items-center gap-2.5 rounded-lg bg-white/5 px-3 py-2">
                <span className="grid h-7 w-7 place-items-center rounded-full bg-white/10">
                  <svg aria-hidden="true" className="h-3.5 w-3.5" fill="none" stroke="currentColor" strokeWidth="1.8" viewBox="0 0 24 24">
                    <circle cx="12" cy="8" r="4" />
                    <path d="M4 21a8 8 0 0 1 16 0" strokeLinecap="round" />
                  </svg>
                </span>
                <span className="font-mono text-xs text-white/90">{messages.signInVisualEmail}</span>
              </div>
              <span className="mt-3 inline-flex items-center gap-1 rounded-full bg-amber-400/15 px-2.5 py-1 text-[10px] font-semibold text-amber-300">
                ⏳ {messages.signInVisualPending}
              </span>
            </div>

            <div className="absolute right-6 top-16 flex items-center gap-2 rounded-lg border border-white/15 bg-white/10 px-3 py-2 text-[10px] font-semibold text-white/80 shadow-lg backdrop-blur">
              <svg aria-hidden="true" className="h-4 w-4 text-[var(--accent)]" fill="none" stroke="currentColor" strokeWidth="1.8" viewBox="0 0 24 24">
                <path d="M18 8a6 6 0 1 0-12 0c0 7-3 8-3 8h18s-3-1-3-8M10 21h4" strokeLinecap="round" strokeLinejoin="round" />
              </svg>
              {messages.signInVisualNotification}
            </div>

            <div className="absolute bottom-0 right-0 w-60 rounded-xl bg-white p-4 text-slate-900 shadow-2xl">
              <p className="text-[10px] font-semibold uppercase tracking-wide text-[var(--primary)]">
                {messages.signInVisualAdmin}
              </p>
              <div className="mt-2.5 flex items-center gap-2.5">
                <span className="grid h-8 w-8 place-items-center rounded-full bg-[#d9b8a7] text-xs font-bold text-white">
                  SM
                </span>
                <div>
                  <p className="text-[11px] font-semibold text-slate-800">
                    {messages.signInVisualAdminExample}
                  </p>
                  <p className="text-[10px] font-semibold text-emerald-700">
                    ✓ {messages.signInVisualApproved}
                  </p>
                </div>
              </div>
              <div className="mt-3 flex items-center justify-between gap-2">
                <div className="h-1.5 flex-1 rounded bg-slate-200" />
                <div className="h-4 w-10 rounded border border-slate-200 bg-slate-50" />
              </div>
            </div>

            <div className="absolute bottom-6 left-0 flex items-center gap-2 rounded-lg border border-white/15 bg-white/10 px-3 py-2 text-[10px] font-medium text-white/80 backdrop-blur">
              <svg aria-hidden="true" className="h-4 w-4 text-[var(--accent)]" fill="none" stroke="currentColor" strokeWidth="1.8" viewBox="0 0 24 24">
                <circle cx="9" cy="15" r="3" />
                <path d="m11.5 12.5 8-8M17 8l2 2" strokeLinecap="round" />
              </svg>
              {messages.signInVisualZeroPassword}
            </div>
          </div>

          <p className="relative text-xs text-white/60">{messages.landingTagline}</p>
        </section>

        <section className="flex flex-col">
          <header className="flex items-center justify-end gap-4 border-b border-slate-200 px-6 py-4 sm:px-10">
            <LocaleSwitch locale={locale} path="sign-in" />
            <span className="text-xs text-slate-300">|</span>
            <p className="text-xs text-slate-500">
              {messages.signInHelp}{" "}
              <a
                className="font-semibold text-[var(--primary)] hover:underline"
                href={SUPPORT_URL}
                rel="noreferrer"
                target="_blank"
              >
                {messages.signInSupport}
              </a>
            </p>
          </header>

          <div className="flex flex-1 flex-col justify-center px-6 py-8 sm:px-10">
            <span className="w-fit rounded-md bg-[#e8f6ee] px-2.5 py-1 text-[10px] font-bold uppercase tracking-wider text-[var(--primary)]">
              {messages.signInEyebrow}
            </span>
            <h2 className="mt-4 text-3xl font-bold tracking-[-0.03em] text-slate-900">
              {messages.signIn}
            </h2>
            <p className="mt-2 max-w-lg text-sm leading-6 text-slate-500">
              {messages.signInDescription}
            </p>

            <SignInForm locale={locale} messages={messages} />

            <div className="mt-7 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-dashed border-slate-300 bg-slate-50/70 px-4 py-3">
              <p className="text-xs font-semibold text-slate-700">{messages.signInNewCompany}</p>
              <Link
                className="inline-flex items-center gap-1.5 rounded-lg border border-[var(--primary)] px-3.5 py-2 text-xs font-bold text-[var(--primary)] transition hover:bg-[var(--primary)] hover:text-white"
                href={`/${locale}/register-organization`}
              >
                {messages.signInRegisterCta}
                <svg aria-hidden="true" className="h-3.5 w-3.5" fill="none" stroke="currentColor" strokeWidth="2" viewBox="0 0 24 24">
                  <path d="M5 12h14m-6-6 6 6-6 6" strokeLinecap="round" strokeLinejoin="round" />
                </svg>
              </Link>
            </div>
          </div>

          <footer className="border-t border-slate-200 px-6 py-4 text-center text-[11px] text-slate-400 sm:px-10">
            {messages.signInFooter}
          </footer>
        </section>
      </div>
    </main>
  );
}
