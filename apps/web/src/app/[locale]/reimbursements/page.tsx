import { notFound } from "next/navigation";

import { Reimbursements } from "@/components/reimbursements";
import { getMessages, isLocale } from "@/i18n/messages";

export default async function ReimbursementsPage({
  params,
}: {
  params: Promise<{ locale: string }>;
}) {
  const { locale } = await params;
  if (!isLocale(locale)) {
    notFound();
  }
  const messages = getMessages(locale);

  return <Reimbursements locale={locale} messages={messages} />;
}
