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
    <main className="relative grid min-h-screen place-items-center bg-[var(--background)] px-6 pb-12 pt-20">
      <div className="absolute right-6 top-6">
        <LocaleSwitch locale={locale} path="register-organization" />
      </div>
      <div className="grid w-full max-w-5xl overflow-hidden rounded-[2rem] bg-white shadow-xl lg:grid-cols-2">
        <section className="bg-[var(--dark)] p-10 text-white sm:p-14">
          <p className="text-sm font-bold uppercase tracking-[0.2em] text-[var(--accent)]">
            {messages.signUpEyebrow}
          </p>
          <h1 className="mt-6 text-5xl font-bold tracking-[-0.04em]">{messages.signUpHeading}</h1>
          <p className="mt-5 max-w-sm leading-7 text-white/70">{messages.signUpDescription}</p>
        </section>
        <section className="p-10 sm:p-14">
          <h2 className="text-3xl font-bold">{messages.signUp}</h2>
          <RegisterOrganizationForm locale={locale} messages={messages} />
          <p className="mt-6 text-sm text-[var(--text)]/70">
            {messages.alreadyHaveAccount}{" "}
            <Link className="font-semibold text-[var(--primary)]" href={`/${locale}`}>
              {messages.signIn}
            </Link>
          </p>
        </section>
      </div>
    </main>
  );
}
