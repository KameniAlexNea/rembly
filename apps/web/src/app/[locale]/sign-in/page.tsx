import { notFound } from "next/navigation";

import { SignInForm } from "@/components/sign-in-form";
import { getMessages, isLocale } from "@/i18n/messages";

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
    <main className="grid min-h-screen place-items-center bg-[var(--background)] px-6 py-12">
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
        </section>
      </div>
    </main>
  );
}
