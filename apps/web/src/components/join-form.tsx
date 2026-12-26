"use client";

import Link from "next/link";
import { FormEvent, useState } from "react";

type JoinMessages = {
  email: string;
  password: string;
  passwordHint: string;
  joinSubmit: string;
  joinSubmitting: string;
  joinSuccess: string;
  joinFailed: string;
  joinNoCompany: string;
  joinAccountExists: string;
  signIn: string;
};

export function JoinForm({
  locale,
  messages,
}: {
  locale: "en" | "fr";
  messages: JoinMessages;
}) {
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSubmitting(true);
    setError(null);
    const values = new FormData(event.currentTarget);

    try {
      const response = await fetch(
        `${process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000"}/auth/join`,
        {
          method: "POST",
          credentials: "include",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            email: values.get("email"),
            password: values.get("password"),
          }),
        },
      );

      if (response.ok) {
        setDone(true);
        return;
      }
      if (response.status === 404) {
        setError(messages.joinNoCompany);
      } else if (response.status === 409) {
        setError(messages.joinAccountExists);
      } else {
        setError(messages.joinFailed);
      }
    } catch {
      setError(messages.joinFailed);
    } finally {
      setSubmitting(false);
    }
  }

  if (done) {
    return (
      <div className="mt-8 space-y-5">
        <p className="leading-7">{messages.joinSuccess}</p>
        <Link
          className="inline-block rounded-xl bg-[var(--primary)] px-5 py-3 font-semibold text-white"
          href={`/${locale}`}
        >
          {messages.signIn}
        </Link>
      </div>
    );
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
        {submitting ? messages.joinSubmitting : messages.joinSubmit}
      </button>
    </form>
  );
}
