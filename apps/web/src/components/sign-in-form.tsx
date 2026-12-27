"use client";

import { FormEvent, useState } from "react";
import { useRouter } from "next/navigation";

type SignInMessages = {
  signIn: string;
  email: string;
  password: string;
  passwordOptionalHint: string;
  enterEmail: string;
  entering: string;
  loginFailed: string;
  rateLimited: string;
  noCompany: string;
  pendingApproval: string;
  signInModeEmployee: string;
  signInModeAdmin: string;
  signInEmployeeHint: string;
  signInAdminHint: string;
  signInEmailLabel: string;
  signInEmailPlaceholder: string;
  signInHelper: string;
};

type SignInMode = "employee" | "admin";

function FieldIcon({ children }: { children: React.ReactNode }) {
  return (
    <span className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-400">
      {children}
    </span>
  );
}

export function SignInForm({
  locale,
  messages,
}: {
  locale: "en" | "fr";
  messages: SignInMessages;
}) {
  const [mode, setMode] = useState<SignInMode>("employee");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const router = useRouter();

  function chooseMode(next: SignInMode) {
    setMode(next);
    setError(null);
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSubmitting(true);
    setError(null);
    const values = new FormData(event.currentTarget);
    const body: { email: FormDataEntryValue | null; password?: FormDataEntryValue | null } = {
      email: values.get("email"),
    };
    if (mode === "admin") {
      body.password = values.get("password");
    }

    try {
      const response = await fetch(
        `${process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000"}/auth/login`,
        {
          method: "POST",
          credentials: "include",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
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

  const inputClass =
    "w-full rounded-lg border border-slate-300 bg-slate-50/40 py-2.5 pl-10 pr-3.5 text-sm text-slate-900 placeholder:text-slate-400 focus:border-[var(--primary)] focus:bg-white focus:outline-none";

  return (
    <form className="mt-7 space-y-4" onSubmit={submit}>
      <div>
        <div
          aria-label={messages.signIn}
          className="grid grid-cols-2 gap-1 rounded-xl bg-slate-100 p-1"
          role="tablist"
        >
          <button
            aria-selected={mode === "employee"}
            className={`flex items-center justify-center gap-2 rounded-lg px-3 py-2 text-xs font-bold transition ${
              mode === "employee"
                ? "bg-[var(--dark)] text-white shadow-sm"
                : "text-slate-500 hover:text-slate-700"
            }`}
            onClick={() => chooseMode("employee")}
            role="tab"
            type="button"
          >
            <svg aria-hidden="true" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="1.8" viewBox="0 0 24 24">
              <circle cx="12" cy="8" r="4" />
              <path d="M4 21a8 8 0 0 1 16 0" strokeLinecap="round" />
            </svg>
            {messages.signInModeEmployee}
          </button>
          <button
            aria-selected={mode === "admin"}
            className={`flex items-center justify-center gap-2 rounded-lg px-3 py-2 text-xs font-bold transition ${
              mode === "admin"
                ? "bg-[var(--dark)] text-white shadow-sm"
                : "text-slate-500 hover:text-slate-700"
            }`}
            onClick={() => chooseMode("admin")}
            role="tab"
            type="button"
          >
            <svg aria-hidden="true" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="1.8" viewBox="0 0 24 24">
              <rect height="10" rx="2" width="16" x="4" y="10" />
              <path d="M8 10V7a4 4 0 0 1 8 0v3" strokeLinecap="round" />
            </svg>
            {messages.signInModeAdmin}
          </button>
        </div>
        <p
          className={`mt-2.5 flex items-start gap-2 rounded-lg border px-3 py-2 text-[11px] leading-4 ${
            mode === "employee"
              ? "border-[#bfe3cd] bg-[#eef8f2] text-slate-600"
              : "border-slate-200 bg-slate-50 text-slate-600"
          }`}
        >
          <span aria-hidden="true" className="text-xs">💡</span>
          <span>{mode === "employee" ? messages.signInEmployeeHint : messages.signInAdminHint}</span>
        </p>
      </div>

      <div>
        <label className="mb-1.5 block text-xs font-semibold text-slate-700" htmlFor="email">
          {messages.signInEmailLabel}
        </label>
        <div className="relative">
          <FieldIcon>
            <svg aria-hidden="true" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="1.8" viewBox="0 0 24 24">
              <rect height="14" rx="2" width="18" x="3" y="5" />
              <path d="m3.5 7 8.5 6 8.5-6" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
          </FieldIcon>
          <input
            className={inputClass}
            id="email"
            name="email"
            type="email"
            autoComplete="username"
            placeholder={messages.signInEmailPlaceholder}
            required
          />
        </div>
      </div>

      {mode === "admin" ? (
        <div>
          <label className="mb-1.5 block text-xs font-semibold text-slate-700" htmlFor="password">
            {messages.password}
          </label>
          <div className="relative">
            <FieldIcon>
              <svg aria-hidden="true" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="1.8" viewBox="0 0 24 24">
                <rect height="10" rx="2" width="16" x="4" y="10" />
                <path d="M8 10V7a4 4 0 0 1 8 0v3" strokeLinecap="round" />
              </svg>
            </FieldIcon>
            <input
              className={inputClass}
              id="password"
              name="password"
              type="password"
              autoComplete="current-password"
              maxLength={1024}
              required
            />
          </div>
          <p className="mt-1.5 text-[11px] text-slate-500">{messages.passwordOptionalHint}</p>
        </div>
      ) : null}

      <div aria-live="polite" className="min-h-5 text-xs font-semibold text-red-700">
        {error}
      </div>
      <button
        className="flex w-full items-center justify-center gap-2 rounded-lg bg-[var(--primary)] px-5 py-3 text-sm font-bold text-white shadow-sm transition hover:brightness-110 disabled:cursor-wait disabled:opacity-60"
        disabled={submitting}
        type="submit"
      >
        {submitting ? messages.entering : messages.enterEmail}
        <svg aria-hidden="true" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="2" viewBox="0 0 24 24">
          <path d="M5 12h14m-6-6 6 6-6 6" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      </button>
      <p className="text-center text-[11px] text-slate-500">{messages.signInHelper}</p>
    </form>
  );
}
