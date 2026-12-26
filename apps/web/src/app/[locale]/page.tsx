import Link from "next/link";
import { notFound } from "next/navigation";

import { LocaleSwitch } from "@/components/locale-switch";
import { SignInForm } from "@/components/sign-in-form";
import { getMessages, isLocale } from "@/i18n/messages";

export default async function HomePage({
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
    <main className="relative grid min-h-screen place-items-center bg-[var(--background)] px-6 pb-12 pt-20">
      <span className="absolute left-6 top-6 text-xl font-bold tracking-tight">rembly</span>
      <div className="absolute right-6 top-6">
        <LocaleSwitch locale={locale} path="" />
      </div>
      <div className="grid w-full max-w-5xl overflow-hidden rounded-[2rem] bg-white shadow-xl lg:grid-cols-2">
        <section className="bg-[var(--dark)] p-10 text-white sm:p-14">
          <p className="text-sm font-bold uppercase tracking-[0.2em] text-[var(--accent)]">
            {messages.signInEyebrow}
          </p>
          <h1 className="mt-6 text-5xl font-bold tracking-[-0.04em]">{messages.signInHeading}</h1>
          <p className="mt-5 max-w-sm leading-7 text-white/70">{messages.signInDescription}</p>
        </section>
        <section className="p-10 sm:p-14">
          <h2 className="text-3xl font-bold">{messages.signIn}</h2>
          <SignInForm locale={locale} messages={messages} />
          <div className="mt-6 space-y-2 text-sm">
            <p>
              <Link
                className="font-semibold text-[var(--primary)] underline"
                href={`/${locale}/join`}
              >
                {messages.joinCompany}
              </Link>
            </p>
            <p>
              <Link
                className="font-semibold text-[var(--primary)] underline"
                href={`/${locale}/register-organization`}
              >
                {messages.registerOrganization}
              </Link>
            </p>
          </div>
        </section>
      </div>
    </main>
  );
}
