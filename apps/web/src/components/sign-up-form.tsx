"use client";

import { FormEvent, useState } from "react";
import { useRouter } from "next/navigation";

type SignUpMessages = {
  organizationName: string;
  organization: string;
  organizationHint: string;
  email: string;
  password: string;
  passwordHint: string;
  createAccount: string;
  creatingAccount: string;
  slugTaken: string;
  registrationFailed: string;
};

function slugify(value: string) {
  return value
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, 63)
    .replace(/-+$/g, "");
}

export function SignUpForm({
  locale,
  messages,
}: {
  locale: "en" | "fr";
  messages: SignUpMessages;
}) {
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [organizationName, setOrganizationName] = useState("");
  const [organization, setOrganization] = useState("");
  const [slugEdited, setSlugEdited] = useState(false);
  const router = useRouter();

  function onNameChange(value: string) {
    setOrganizationName(value);
    if (!slugEdited) {
      setOrganization(slugify(value));
    }
  }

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
            organization: values.get("organization"),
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
      setError(response.status === 409 ? messages.slugTaken : messages.registrationFailed);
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
          onChange={(event) => onNameChange(event.target.value)}
          required
          value={organizationName}
        />
      </div>
      <div>
        <label className="mb-2 block text-sm font-semibold" htmlFor="organization">
          {messages.organization}
        </label>
        <input
          className="w-full rounded-xl border border-[var(--dark)]/20 bg-white px-4 py-3"
          id="organization"
          name="organization"
          autoCapitalize="none"
          maxLength={63}
          minLength={2}
          onChange={(event) => {
            setSlugEdited(true);
            setOrganization(event.target.value);
          }}
          pattern="[a-z0-9]+(?:-[a-z0-9]+)*"
          required
          value={organization}
        />
        <p className="mt-2 text-xs text-[var(--text)]/60">{messages.organizationHint}</p>
      </div>
      <div>
        <label className="mb-2 block text-sm font-semibold" htmlFor="email">
          {messages.email}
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
