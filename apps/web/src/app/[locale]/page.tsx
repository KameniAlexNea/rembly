import Link from "next/link";
import { notFound } from "next/navigation";

import { getMessages, isLocale } from "@/i18n/messages";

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

  return (
    <main className="relative flex min-h-screen flex-col overflow-hidden bg-[var(--background)] text-[var(--text)]">
      <div className="absolute -right-32 -top-44 h-96 w-96 rounded-full bg-[var(--accent)]/55 blur-3xl" />
      <div className="relative mx-auto flex w-full max-w-6xl flex-1 flex-col px-6 py-8 sm:px-10">
        <header className="flex items-center justify-between">
          <span className="text-xl font-bold tracking-tight">rembly</span>
          <nav className="flex items-center gap-3" aria-label={messages.language}>
            <Link
              className="rounded-full bg-[var(--primary)] px-4 py-2 text-sm font-semibold text-white"
              href={`/${locale}/sign-in`}
            >
              {messages.signIn}
            </Link>
            <Link
              className="rounded-full border border-[var(--dark)]/15 px-4 py-2 text-sm font-semibold"
              href={locale === "en" ? "/fr" : "/en"}
            >
              {locale === "en" ? "Français" : "English"}
            </Link>
          </nav>
        </header>

        <section className="grid flex-1 content-center gap-16 py-20 lg:grid-cols-[1.2fr_0.8fr]">
          <div>
            <p className="mb-5 text-sm font-bold uppercase tracking-[0.2em] text-[var(--primary)]">
              {messages.eyebrow}
            </p>
            <h1 className="max-w-3xl text-5xl font-bold leading-[1.02] tracking-[-0.05em] sm:text-7xl">
              {messages.heading}
            </h1>
            <p className="mt-7 max-w-xl text-lg leading-8 text-[var(--text)]/70">
              {messages.description}
            </p>
          </div>

          <aside className="self-center rounded-[2rem] bg-[var(--dark)] p-8 text-white shadow-2xl shadow-[var(--primary)]/15">
            <p className="text-sm font-semibold text-[var(--accent)]">{messages.foundation}</p>
            <ol className="mt-7 space-y-6">
              {messages.flow.map((step, index) => (
                <li key={step} className="flex gap-4">
                  <span className="grid h-8 w-8 shrink-0 place-items-center rounded-full bg-white/10 text-sm font-bold">
                    {index + 1}
                  </span>
                  <span className="pt-1 font-medium">{step}</span>
                </li>
              ))}
            </ol>
          </aside>
        </section>

        <footer className="flex flex-wrap items-center justify-between gap-4 border-t border-[var(--dark)]/10 py-6 text-sm text-[var(--text)]/60">
          <span>{messages.privacy}</span>
          <a className="font-semibold text-[var(--primary)]" href={`${apiUrl}/docs`}>
            {messages.api}
          </a>
        </footer>
      </div>
    </main>
  );
}
