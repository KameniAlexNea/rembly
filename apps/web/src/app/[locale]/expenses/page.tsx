import { notFound } from "next/navigation";

import { Expenses } from "@/components/expenses";
import { getMessages, isLocale } from "@/i18n/messages";

export default async function ExpensesPage({
  params,
}: {
  params: Promise<{ locale: string }>;
}) {
  const { locale } = await params;
  if (!isLocale(locale)) {
    notFound();
  }
  const messages = getMessages(locale);

  return <Expenses locale={locale} messages={messages} />;
}
