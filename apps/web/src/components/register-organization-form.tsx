"use client";

import { FormEvent, useState } from "react";
import { useRouter } from "next/navigation";

type RegisterOrganizationMessages = {
  organizationName: string;
  siren: string;
  sirenHint: string;
  domain: string;
  domainHint: string;
  adminEmail: string;
  password: string;
  passwordHint: string;
  createAccount: string;
  creatingAccount: string;
  organizationTaken: string;
  registrationFailed: string;
};

export function RegisterOrganizationForm({
  locale,
  messages,
}: {
  locale: "en" | "fr";
  messages: RegisterOrganizationMessages;
}) {
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const router = useRouter();

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSubmitting(true);
    setError(null);
    const values = new FormData(event.currentTarget);

    try {
      const response = await fetch(
        `${process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000"}/auth/register`,
        {
          method: "POST",
          credentials: "include",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            siren: values.get("siren"),
            domain: values.get("domain"),
            organizationName: values.get("organizationName"),
            email: values.get("email"),
            password: values.get("password"),
            locale,
          }),
        },
      );

      if (response.ok) {
        router.push(`/${locale}/dashboard`);
        return;
      }
      setError(response.status === 409 ? messages.organizationTaken : messages.registrationFailed);
    } catch {
      setError(messages.registrationFailed);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <form className="mt-8 space-y-5" onSubmit={submit}>
      <div>
        <label className="mb-2 block text-sm font-semibold" htmlFor="organizationName">
          {messages.organizationName}
        </label>
        <input
          className="w-full rounded-xl border border-[var(--dark)]/20 bg-white px-4 py-3"
          id="organizationName"
          name="organizationName"
          autoComplete="organization"
          maxLength={120}
          required
        />
      </div>
      <div>
        <label className="mb-2 block text-sm font-semibold" htmlFor="siren">
          {messages.siren}
        </label>
        <input
          className="w-full rounded-xl border border-[var(--dark)]/20 bg-white px-4 py-3"
          id="siren"
          name="siren"
          autoComplete="off"
          inputMode="numeric"
          maxLength={9}
          minLength={9}
          pattern="[0-9]{9}"
          required
        />
        <p className="mt-2 text-xs text-[var(--text)]/60">{messages.sirenHint}</p>
      </div>
      <div>
        <label className="mb-2 block text-sm font-semibold" htmlFor="domain">
          {messages.domain}
        </label>
        <input
          className="w-full rounded-xl border border-[var(--dark)]/20 bg-white px-4 py-3"
          id="domain"
          name="domain"
          autoCapitalize="none"
          maxLength={253}
          pattern="[a-z0-9](?:[a-z0-9\-]*[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9\-]*[a-z0-9])?)+"
          placeholder="acme.com"
          required
        />
        <p className="mt-2 text-xs text-[var(--text)]/60">{messages.domainHint}</p>
      </div>
      <div>
        <label className="mb-2 block text-sm font-semibold" htmlFor="email">
          {messages.adminEmail}
        </label>
        <input
          className="w-full rounded-xl border border-[var(--dark)]/20 bg-white px-4 py-3"
          id="email"
          name="email"
          type="email"
          autoComplete="username"
          required
        />
      </div>
      <div>
        <label className="mb-2 block text-sm font-semibold" htmlFor="password">
          {messages.password}
        </label>
        <input
          className="w-full rounded-xl border border-[var(--dark)]/20 bg-white px-4 py-3"
          id="password"
          name="password"
          type="password"
          autoComplete="new-password"
          maxLength={1024}
          minLength={12}
          required
        />
        <p className="mt-2 text-xs text-[var(--text)]/60">{messages.passwordHint}</p>
      </div>
      <div aria-live="polite" className="min-h-6 text-sm font-semibold text-red-700">
        {error}
      </div>
      <button
        className="w-full rounded-xl bg-[var(--primary)] px-5 py-3 font-bold text-white disabled:cursor-wait disabled:opacity-60"
        disabled={submitting}
        type="submit"
      >
        {submitting ? messages.creatingAccount : messages.createAccount}
      </button>
    </form>
  );
}
