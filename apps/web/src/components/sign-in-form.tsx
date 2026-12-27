"use client";

import { FormEvent, useState } from "react";
import { useRouter } from "next/navigation";

type SignInMessages = {
  email: string;
  password: string;
  passwordOptionalHint: string;
  enterEmail: string;
  entering: string;
  loginFailed: string;
  rateLimited: string;
  noCompany: string;
  pendingApproval: string;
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
    const password = String(values.get("password") ?? "");

    try {
      const response = await fetch(
        `${process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000"}/auth/login`,
        {
          method: "POST",
          credentials: "include",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            email: values.get("email"),
            ...(password ? { password } : {}),
          }),
        },
      );

      if (response.ok) {
        router.push(`/${locale}/dashboard`);
        return;
      }
      if (response.status === 404) {
        setError(messages.noCompany);
      } else if (response.status === 403) {
        setError(messages.pendingApproval);
      } else if (response.status === 429) {
        setError(messages.rateLimited);
      } else {
        setError(messages.loginFailed);
      }
    } catch {
      setError(messages.loginFailed);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <form className="mt-8 space-y-5" onSubmit={submit}>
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
          placeholder="name@company.com"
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
        />
        <p className="mt-2 text-xs text-[var(--text)]/60">{messages.passwordOptionalHint}</p>
      </div>
      <div aria-live="polite" className="min-h-6 text-sm font-semibold text-red-700">
        {error}
      </div>
      <button
        className="w-full rounded-xl bg-[var(--primary)] px-5 py-3 font-bold text-white disabled:cursor-wait disabled:opacity-60"
        disabled={submitting}
        type="submit"
      >
        {submitting ? messages.entering : messages.enterEmail}
      </button>
    </form>
  );
}
