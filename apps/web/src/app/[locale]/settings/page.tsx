import { notFound } from "next/navigation";

import { Settings } from "@/components/settings";
import { getMessages, isLocale } from "@/i18n/messages";

export default async function SettingsPage({
  params,
}: {
  params: Promise<{ locale: string }>;
}) {
  const { locale } = await params;
  if (!isLocale(locale)) {
    notFound();
  }
  const messages = getMessages(locale);

  return <Settings locale={locale} messages={messages} />;
}
