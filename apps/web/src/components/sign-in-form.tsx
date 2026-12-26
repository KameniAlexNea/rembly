"use client";

import { FormEvent, useState } from "react";
import { useRouter } from "next/navigation";

type SignInMessages = {
  organization: string;
  email: string;
  password: string;
  signIn: string;
  signingIn: string;
  loginFailed: string;
  rateLimited: string;
};

export function SignInForm({
  locale,
  messages,
}: {
  locale: "en" | "fr";
  messages: SignInMessages;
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
        `${process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000"}/auth/login`,
        {
          method: "POST",
          credentials: "include",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            organization: values.get("organization"),
            email: values.get("email"),
            password: values.get("password"),
          }),
        },
      );

      if (response.ok) {
        router.push(`/${locale}/dashboard`);
        return;
      }
      setError(response.status === 429 ? messages.rateLimited : messages.loginFailed);
    } catch {
      setError(messages.loginFailed);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <form className="mt-8 space-y-5" onSubmit={submit}>
      <div>
        <label className="mb-2 block text-sm font-semibold" htmlFor="organization">
          {messages.organization}
        </label>
        <input
          className="w-full rounded-xl border border-[var(--dark)]/20 bg-white px-4 py-3"
          id="organization"
          name="organization"
          autoCapitalize="none"
          autoComplete="organization"
          pattern="[a-z0-9\-]+"
          required
        />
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
          autoComplete="current-password"
          maxLength={1024}
          required
        />
      </div>
      <div aria-live="polite" className="min-h-6 text-sm font-semibold text-red-700">
        {error}
      </div>
      <button
        className="w-full rounded-xl bg-[var(--primary)] px-5 py-3 font-bold text-white disabled:cursor-wait disabled:opacity-60"
        disabled={submitting}
        type="submit"
      >
        {submitting ? messages.signingIn : messages.signIn}
      </button>
    </form>
  );
}
