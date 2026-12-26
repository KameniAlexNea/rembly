import { notFound, redirect } from "next/navigation";

import { isLocale } from "@/i18n/messages";

export default async function AccountPage({
  params,
}: {
  params: Promise<{ locale: string }>;
}) {
  const { locale } = await params;
  if (!isLocale(locale)) {
    notFound();
  }
  redirect(`/${locale}/dashboard`);
}
