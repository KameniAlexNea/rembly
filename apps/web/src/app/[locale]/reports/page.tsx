import { notFound } from "next/navigation";

import { Reports } from "@/components/reports";
import { getMessages, isLocale } from "@/i18n/messages";

export default async function ReportsPage({
  params,
}: {
  params: Promise<{ locale: string }>;
}) {
  const { locale } = await params;
  if (!isLocale(locale)) {
    notFound();
  }
  const messages = getMessages(locale);

  return <Reports locale={locale} messages={messages} />;
}
