import { getMessages } from "@/i18n/messages";

export default function OfflinePage() {
  const english = getMessages("en");
  const french = getMessages("fr");

  return (
    <main className="grid min-h-screen place-items-center bg-[var(--background)] p-8 text-center">
      <div>
        <p className="text-sm font-bold uppercase tracking-widest text-[var(--primary)]">Rembly</p>
        <h1 className="mt-3 text-4xl font-bold">
          {english.offlineHeading} / {french.offlineHeading}
        </h1>
        <p className="mt-4 text-[var(--text)]/70">
          {english.offlineDescription} {french.offlineDescription}
        </p>
      </div>
    </main>
  );
}
