import { notFound } from "next/navigation";

import { AccountSession } from "@/components/account-session";
import { getMessages, isLocale } from "@/i18n/messages";

export default async function AccountPage({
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
    <main className="grid min-h-screen place-items-center bg-[var(--background)] p-6">
      <section className="w-full max-w-xl rounded-[2rem] bg-white p-10 shadow-xl sm:p-14">
        <p className="text-sm font-bold uppercase tracking-[0.2em] text-[var(--primary)]">
          {messages.account}
        </p>
        <h1 className="mb-10 mt-3 text-4xl font-bold">Rembly</h1>
        <AccountSession locale={locale} messages={messages} />
      </section>
    </main>
  );
}
