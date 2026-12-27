import { notFound } from "next/navigation";

import { Budgets } from "@/components/budgets";
import { getMessages, isLocale } from "@/i18n/messages";

export default async function BudgetsPage({
  params,
}: {
  params: Promise<{ locale: string }>;
}) {
  const { locale } = await params;
  if (!isLocale(locale)) {
    notFound();
  }
  const messages = getMessages(locale);

  return <Budgets locale={locale} messages={messages} />;
}
