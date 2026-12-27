import Link from "next/link";
import { notFound } from "next/navigation";

import { getMessages, isLocale } from "@/i18n/messages";

const GITHUB_URL = "https://github.com/KameniAlexNea/rembly";

export default async function LandingPage({
  params,
}: {
  params: Promise<{ locale: string }>;
}) {
  const { locale } = await params;
  if (!isLocale(locale)) {
    notFound();
  }
  const messages = getMessages(locale);
  const apiUrl = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
  const otherLocale = locale === "en" ? "fr" : "en";

  return (
    <main className="flex min-h-screen flex-col bg-[#f7faf8] text-slate-900">
      <header className="border-b border-slate-200/70 bg-white/80 backdrop-blur">
        <div className="mx-auto flex h-16 w-full max-w-7xl items-center justify-between gap-6 px-6 sm:px-10 lg:px-14">
          <div className="flex items-center gap-8">
            <Link className="flex items-center gap-2 text-lg font-bold tracking-tight" href={`/${locale}`}>
              <span className="grid h-8 w-8 place-items-center rounded-lg bg-[var(--primary)]">
                <svg aria-hidden="true" className="h-4.5 w-4.5" viewBox="0 0 32 32">
                  <path d="M6 22c0-8 5.5-13.5 20-14.5-1 12-6.5 18.5-15 18.5-2 0-4-.4-5-1Z" fill="white" />
                  <path d="M8 26 21 13" stroke="var(--primary)" strokeLinecap="round" strokeWidth="2" />
                </svg>
              </span>
              rembly
            </Link>
            <nav className="hidden items-center gap-7 text-[13px] font-medium text-slate-600 lg:flex" aria-label={messages.language}>
              <a className="transition hover:text-[var(--primary)]" href="#features">{messages.navFeatures}</a>
              <a className="transition hover:text-[var(--primary)]" href="#security">{messages.navSecurity}</a>
              <a className="transition hover:text-[var(--primary)]" href={GITHUB_URL} rel="noreferrer" target="_blank">{messages.navOpenSource}</a>
              <a className="transition hover:text-[var(--primary)]" href={`${GITHUB_URL}#readme`} rel="noreferrer" target="_blank">{messages.navDocs}</a>
              <a className="transition hover:text-[var(--primary)]" href={`/${locale}/register-organization`}>{messages.navPricing}</a>
            </nav>
          </div>
          <div className="flex items-center gap-3 text-[13px]">
            <a
              className="hidden font-medium text-slate-600 transition hover:text-[var(--primary)] md:inline"
              href={`${apiUrl}/docs`}
            >
              {messages.navApi}
            </a>
            <Link
              className="flex items-center gap-1 px-2 font-medium uppercase text-slate-600 hover:text-[var(--primary)]"
              href={`/${otherLocale}`}
              hrefLang={otherLocale}
            >
              {locale === "fr" ? "FR" : "EN"}
              <svg aria-hidden="true" className="h-3 w-3" fill="none" stroke="currentColor" strokeWidth="2" viewBox="0 0 24 24">
                <path d="m6 9 6 6 6-6" strokeLinecap="round" strokeLinejoin="round" />
              </svg>
            </Link>
            <Link
              className="rounded-lg border border-slate-300 px-3.5 py-2 font-semibold text-slate-700 transition hover:border-[var(--primary)] hover:text-[var(--primary)]"
              href={`/${locale}/sign-in`}
            >
              {messages.navSignIn}
            </Link>
            <Link
              className="hidden items-center gap-1.5 rounded-lg bg-[var(--primary)] px-3.5 py-2 font-semibold text-white shadow-sm transition hover:brightness-110 sm:inline-flex"
              href={`/${locale}/register-organization`}
            >
              {messages.navRegister}
              <svg aria-hidden="true" className="h-3.5 w-3.5" fill="none" stroke="currentColor" strokeWidth="2" viewBox="0 0 24 24">
                <path d="M5 12h14m-6-6 6 6-6 6" strokeLinecap="round" strokeLinejoin="round" />
              </svg>
            </Link>
          </div>
        </div>
      </header>

      <section className="relative flex-1 overflow-hidden">
        <div className="pointer-events-none absolute -right-40 top-0 h-[420px] w-[620px] rounded-full bg-[var(--accent)]/15 blur-3xl" />
        <div className="relative mx-auto grid w-full max-w-7xl items-center gap-12 px-6 py-12 sm:px-10 lg:px-14 lg:grid-cols-[1.02fr_0.98fr] lg:py-16">
          <div>
            <p className="inline-flex items-center gap-2 rounded-full border border-[#bfe3cd] bg-[#e8f6ee] px-3 py-1 text-[11px] font-bold uppercase tracking-wide text-[var(--primary)]">
              <span aria-hidden="true">✦</span>
              {messages.landingTagline}
            </p>
            <h1 className="mt-5 max-w-2xl text-4xl font-bold leading-[1.06] tracking-[-0.045em] text-slate-900 sm:text-5xl lg:text-[3.65rem]">
              {messages.heading}
            </h1>
            <p className="mt-5 max-w-xl text-base leading-7 text-slate-600 sm:text-[17px]">
              {messages.description}
            </p>

            <div className="mt-8 flex flex-wrap items-center gap-3">
              <Link
                className="inline-flex items-center gap-2 rounded-lg bg-[var(--primary)] px-5 py-3 text-sm font-bold text-white shadow-md shadow-[var(--primary)]/20 transition hover:brightness-110"
                href={`/${locale}/register-organization`}
              >
                {messages.landingPrimaryCta}
                <svg aria-hidden="true" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="2" viewBox="0 0 24 24">
                  <path d="M5 12h14m-6-6 6 6-6 6" strokeLinecap="round" strokeLinejoin="round" />
                </svg>
              </Link>
              <Link
                className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-4 py-3 text-sm font-semibold text-slate-700 transition hover:border-[var(--primary)] hover:text-[var(--primary)]"
                href={`/${locale}/sign-in`}
              >
                <svg aria-hidden="true" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="1.8" viewBox="0 0 24 24">
                  <circle cx="12" cy="12" r="9" />
                  <path d="m10 8 5 4-5 4V8Z" fill="currentColor" stroke="none" />
                </svg>
                {messages.landingDemoCta}
              </Link>
              <a
                className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-4 py-3 text-sm font-semibold text-slate-700 transition hover:border-[var(--primary)] hover:text-[var(--primary)]"
                href={GITHUB_URL}
                rel="noreferrer"
                target="_blank"
              >
                <svg aria-hidden="true" className="h-4 w-4" fill="currentColor" viewBox="0 0 24 24">
                  <path d="M12 2a10 10 0 0 0-3.16 19.49c.5.09.68-.22.68-.48v-1.7c-2.78.6-3.37-1.34-3.37-1.34-.45-1.16-1.11-1.47-1.11-1.47-.91-.62.07-.61.07-.61 1 .07 1.53 1.03 1.53 1.03.89 1.53 2.34 1.09 2.91.83.09-.65.35-1.09.63-1.34-2.22-.25-4.56-1.11-4.56-4.94 0-1.09.39-1.98 1.03-2.68-.1-.25-.45-1.27.1-2.65 0 0 .84-.27 2.75 1.02a9.5 9.5 0 0 1 5 0c1.91-1.29 2.75-1.02 2.75-1.02.55 1.38.2 2.4.1 2.65.64.7 1.03 1.59 1.03 2.68 0 3.84-2.34 4.68-4.57 4.93.36.31.68.92.68 1.85v2.74c0 .27.18.58.69.48A10 10 0 0 0 12 2Z" />
                </svg>
                {messages.landingGithubCta}
              </a>
            </div>

            <div id="security" className="mt-7 flex flex-wrap items-center gap-x-5 gap-y-2 text-xs font-medium text-slate-600">
              <span className="inline-flex items-center gap-1.5">
                <svg aria-hidden="true" className="h-4 w-4 text-[var(--primary)]" fill="none" stroke="currentColor" strokeWidth="1.8" viewBox="0 0 24 24">
                  <path d="M12 3 5 6v6c0 4.2 2.9 7.5 7 9 4.1-1.5 7-4.8 7-9V6l-7-3Z" strokeLinecap="round" strokeLinejoin="round" />
                  <path d="m9 12 2 2 4-4" strokeLinecap="round" strokeLinejoin="round" />
                </svg>
                {messages.landingTrustSelfHosted}
              </span>
              <span className="inline-flex items-center gap-1.5">
                <svg aria-hidden="true" className="h-4 w-4 text-[var(--primary)]" fill="none" stroke="currentColor" strokeWidth="1.8" viewBox="0 0 24 24">
                  <path d="M12 3 5 6v6c0 4.2 2.9 7.5 7 9 4.1-1.5 7-4.8 7-9V6l-7-3Z" strokeLinecap="round" strokeLinejoin="round" />
                  <path d="m9 12 2 2 4-4" strokeLinecap="round" strokeLinejoin="round" />
                </svg>
                {messages.landingTrustPrivacy}
              </span>
              <span className="inline-flex items-center gap-1.5">
                <svg aria-hidden="true" className="h-4 w-4 text-[var(--primary)]" fill="none" stroke="currentColor" strokeWidth="1.8" viewBox="0 0 24 24">
                  <path d="M12 3 5 6v6c0 4.2 2.9 7.5 7 9 4.1-1.5 7-4.8 7-9V6l-7-3Z" strokeLinecap="round" strokeLinejoin="round" />
                  <path d="m9 12 2 2 4-4" strokeLinecap="round" strokeLinejoin="round" />
                </svg>
                {messages.landingTrustOpenSource}
              </span>
            </div>

            <div className="mt-5 flex items-center gap-3">
              <div className="flex -space-x-2">
                <span className="grid h-6 w-6 place-items-center rounded-full border-2 border-white bg-[#2f5d8a] text-[8px] font-bold text-white">AB</span>
                <span className="grid h-6 w-6 place-items-center rounded-full border-2 border-white bg-[#c4553b] text-[8px] font-bold text-white">CD</span>
                <span className="grid h-6 w-6 place-items-center rounded-full border-2 border-white bg-[#3d7a5b] text-[8px] font-bold text-white">EF</span>
              </div>
              <p className="text-xs text-slate-500">{messages.landingSocialProof}</p>
            </div>
          </div>

          <div id="features" className="relative mx-auto h-[500px] w-full max-w-[600px] sm:h-[540px]">
            <div
              className="pointer-events-none absolute inset-0 opacity-60"
              style={{
                backgroundImage:
                  "linear-gradient(to right, rgba(11,107,79,0.06) 1px, transparent 1px), linear-gradient(to bottom, rgba(11,107,79,0.06) 1px, transparent 1px)",
                backgroundSize: "42px 42px",
              }}
            />
            <div className="absolute right-8 top-2 z-0 w-[74%] rounded-2xl border border-slate-200/80 bg-white p-4 shadow-[0_24px_60px_-24px_rgba(15,42,34,0.4)]">
              <div className="flex items-center gap-1.5">
                <span className="h-2 w-2 rounded-full bg-[#f28b82]" />
                <span className="h-2 w-2 rounded-full bg-[#fbbc04]" />
                <span className="h-2 w-2 rounded-full bg-[#81c995]" />
                <span className="ml-2 text-[10px] font-semibold text-slate-500">rembly</span>
              </div>
              <div className="mt-4 flex items-center justify-between border-b border-slate-100 pb-2">
                <span className="flex items-center gap-1.5 text-[11px] font-semibold text-slate-700">
                  <span className="h-4 w-4 rounded bg-[var(--primary)]" />
                  {messages.visualExpensePane}
                </span>
                <span className="text-[9px] text-slate-400">•••</span>
              </div>
              <div className="mt-3 flex gap-4">
                <div className="w-20 space-y-1.5 text-[9px] text-slate-400">
                  <p className="rounded bg-slate-100 px-1.5 py-1 font-semibold text-slate-600">{messages.visualExpenses}</p>
                  <p className="px-1.5 py-1">Soumises</p>
                  <p className="px-1.5 py-1">Logées</p>
                </div>
                <div className="flex-1 space-y-2 pt-1">
                  <div className="h-2 w-1/3 rounded bg-slate-200" />
                  <div className="h-8 rounded-lg border border-slate-100 bg-slate-50" />
                  <div className="h-8 rounded-lg border border-slate-100 bg-slate-50" />
                  <div className="h-8 rounded-lg border border-slate-100 bg-slate-50" />
                </div>
              </div>
            </div>

            <div className="absolute left-0 top-[136px] z-20 w-[220px] rounded-xl border border-slate-200/70 bg-white p-3.5 shadow-[0_18px_40px_-18px_rgba(15,42,34,0.45)]">
              <div className="flex items-center justify-between">
                <p className="text-[11px] font-bold text-slate-800">{messages.visualDynamicExpense}</p>
                <span className="text-[9px] text-slate-400">⋯</span>
              </div>
              <div className="mt-2.5 space-y-2.5">
                <div className="flex items-center gap-2">
                  <span className="grid h-7 w-7 shrink-0 place-items-center rounded-full bg-slate-100 text-[9px] font-bold text-slate-500">🚗</span>
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-[10px] font-semibold text-slate-700">{messages.visualReceiptUber}</p>
                    <p className="text-[9px] text-slate-400">{messages.visualReceiptUberSub}</p>
                  </div>
                  <div className="text-right">
                    <p className="text-[10px] font-bold text-slate-800">{messages.visualAmountUber}</p>
                    <p className="text-[8px] font-semibold text-amber-600">{messages.visualPending}</p>
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  <span className="grid h-7 w-7 shrink-0 place-items-center rounded-full bg-slate-100 text-[9px] font-bold text-slate-500">🚄</span>
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-[10px] font-semibold text-slate-700">{messages.visualReceiptTrain}</p>
                    <p className="text-[9px] text-slate-400">{messages.visualReceiptTrainSub}</p>
                  </div>
                  <div className="text-right">
                    <p className="text-[10px] font-bold text-slate-800">{messages.visualAmountTrain}</p>
                    <p className="text-[8px] font-semibold text-emerald-600">{messages.visualValidated}</p>
                  </div>
                </div>
              </div>
            </div>

            <div className="absolute right-0 top-[92px] z-30 w-[62%] rounded-2xl border border-white/10 bg-[var(--dark)] p-4 text-white shadow-[0_30px_60px_-20px_rgba(15,42,34,0.65)]">
              <div className="flex items-center justify-between gap-2">
                <p className="text-xs font-bold">{messages.visualStepsTitle}</p>
                <span className="rounded-full border border-[var(--accent)]/30 bg-[var(--accent)]/10 px-2 py-0.5 text-[9px] font-semibold text-[var(--accent)]">
                  {messages.visualStepBadge}
                </span>
              </div>
              <div className="mt-3 space-y-2">
                {messages.visualSteps.map((step, index) => (
                  <div
                    key={step.title}
                    className="rounded-lg border border-white/10 bg-white/[0.055] px-2.5 py-2"
                  >
                    <div className="flex items-start gap-2">
                      <span className="grid h-5 w-5 shrink-0 place-items-center rounded-full bg-[var(--accent)]/15 text-[9px] font-bold text-[var(--accent)]">
                        {String(index + 1).padStart(2, "0")}
                      </span>
                      <div className="min-w-0">
                        <p className="text-[10px] font-semibold leading-4">{step.title}</p>
                        <p className="mt-0.5 text-[8.5px] leading-3 text-white/55">{step.subtitle}</p>
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            </div>

            <div className="absolute bottom-10 left-[48%] z-20 w-[140px] -translate-x-1/2 rounded-[1.6rem] border-[5px] border-slate-800 bg-slate-900 p-1.5 shadow-[0_26px_50px_-18px_rgba(15,42,34,0.7)] sm:w-[150px]">
              <div className="rounded-[1.15rem] bg-white px-2.5 py-2.5">
                <p className="text-center text-[9px] font-bold tracking-tight">Rembly</p>
                <div className="mx-auto mt-1.5 h-12 w-full rounded bg-slate-100 p-1">
                  <div className="mx-auto h-1.5 w-6 rounded-sm bg-slate-300" />
                  <div className="mt-1.5 space-y-1">
                    <div className="h-1 w-full rounded bg-slate-200" />
                    <div className="h-1 w-4/5 rounded bg-slate-200" />
                    <div className="h-1 w-2/3 rounded bg-slate-200" />
                  </div>
                  <div className="mx-auto mt-1.5 h-2.5 w-8 bg-slate-300" />
                </div>
                <p className="mt-2 text-[8px] text-slate-400">{messages.visualReceiptTitle}</p>
                <p className="text-[10px] font-bold text-slate-800">{messages.visualReceiptAmount}</p>
                <div className="mt-1 flex items-center justify-between">
                  <span className="rounded-full bg-emerald-50 px-1.5 py-0.5 text-[7px] font-semibold text-emerald-700">
                    ✓ {messages.visualReceiptApproved}
                  </span>
                  <span className="text-[7px] text-slate-400">{messages.visualReceiptVat}</span>
                </div>
              </div>
            </div>

            <div className="absolute bottom-[190px] left-[18%] z-40 flex items-center gap-1.5 rounded-lg border border-slate-200/70 bg-white px-2.5 py-1.5 text-[9px] font-semibold text-slate-700 shadow-lg sm:left-[22%]">
              <svg aria-hidden="true" className="h-3.5 w-3.5 text-[var(--primary)]" fill="none" stroke="currentColor" strokeWidth="1.8" viewBox="0 0 24 24">
                <path d="M4 8V5a1 1 0 0 1 1-1h3M20 8V5a1 1 0 0 0-1-1h-3M4 16v3a1 1 0 0 0 1 1h3M20 16v3a1 1 0 0 1-1 1h-3M7 12h10M7 9h4M7 15h7" strokeLinecap="round" />
              </svg>
              {messages.visualScan}
            </div>

            <div className="absolute bottom-2 left-0 z-30 flex items-center gap-2 rounded-xl border border-slate-200/70 bg-white px-3 py-2 shadow-xl">
              <div className="flex -space-x-1.5">
                <span className="grid h-5 w-5 place-items-center rounded-full border border-white bg-[#8a6d3b] text-[7px] font-bold text-white">A</span>
                <span className="grid h-5 w-5 place-items-center rounded-full border border-white bg-[#2f5d8a] text-[7px] font-bold text-white">B</span>
              </div>
              <p className="text-[9px] font-semibold leading-3 text-slate-700">{messages.visualTeamReimbursement}</p>
            </div>
          </div>
        </div>
      </section>

      <footer className="border-t border-slate-200/70 bg-white/60">
        <div className="mx-auto flex w-full max-w-7xl flex-wrap items-center justify-between gap-4 px-6 py-5 sm:px-10 lg:px-14 text-xs text-slate-500">
          <p>
            <span className="font-bold text-slate-800">rembly</span> · {messages.footerTagline}
          </p>
          <nav className="flex flex-wrap items-center gap-x-5 gap-y-1">
            <a className="hover:text-[var(--primary)]" href={GITHUB_URL} rel="noreferrer" target="_blank">{messages.footerGithub}</a>
            <a className="hover:text-[var(--primary)]" href={`${GITHUB_URL}#readme`} rel="noreferrer" target="_blank">{messages.footerDocs}</a>
            <a className="hover:text-[var(--primary)]" href={`${apiUrl}/docs`}>{messages.footerApi}</a>
            <a className="hover:text-[var(--primary)]" href={`${GITHUB_URL}#license`} rel="noreferrer" target="_blank">{messages.footerLegal}</a>
          </nav>
        </div>
      </footer>
    </main>
  );
}
