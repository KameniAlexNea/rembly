import { notFound } from "next/navigation";

import { Dashboard } from "@/components/dashboard";
import { getMessages, isLocale } from "@/i18n/messages";

export default async function DashboardPage({
  params,
}: {
  params: Promise<{ locale: string }>;
}) {
  const { locale } = await params;
  if (!isLocale(locale)) {
    notFound();
  }
  const messages = getMessages(locale);

  return <Dashboard locale={locale} messages={messages} />;
}
