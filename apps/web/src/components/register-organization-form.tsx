"use client";

import { FormEvent, useState } from "react";
import { useRouter } from "next/navigation";

type RegisterOrganizationMessages = {
  organizationName: string;
  companyPlaceholder: string;
  siren: string;
  sirenPlaceholder: string;
  sirenHint: string;
  domain: string;
  domainHint: string;
  adminEmail: string;
  adminEmailPlaceholder: string;
  password: string;
  passwordHint: string;
  createAccount: string;
  creatingAccount: string;
  organizationTaken: string;
  sirenTaken: string;
  domainTaken: string;
  publicDomain: string;
  invalidSiren: string;
  invalidDomain: string;
  invalidAdminEmail: string;
  registerTerms: string;
  registrationFailed: string;
};

type ValidationIssue = {
  loc?: Array<string | number>;
  msg?: string;
};

type ValidationErrorBody = {
  detail?: ValidationIssue[];
};

function isValidSiren(value: string) {
  if (!/^[0-9]{9}$/.test(value)) {
    return false;
  }
  let total = 0;
  const digits = value.split("").reverse();
  for (let index = 0; index < digits.length; index += 1) {
    let digit = Number(digits[index]);
    if (index % 2 === 1) {
      digit *= 2;
      if (digit > 9) {
        digit -= 9;
      }
    }
    total += digit;
  }
  return total % 10 === 0;
}

const PUBLIC_EMAIL_PROVIDER_LABELS = new Set([
  "aol",
  "fastmail",
  "gmail",
  "googlemail",
  "gmx",
  "hey",
  "hotmail",
  "icloud",
  "live",
  "mail",
  "msn",
  "outlook",
  "proton",
  "protonmail",
  "tuta",
  "tutanota",
  "yahoo",
  "yandex",
  "ymail",
]);

function isPublicEmailDomain(domain: string) {
  const normalized = domain.trim().toLowerCase().replace(/^@/, "");
  return PUBLIC_EMAIL_PROVIDER_LABELS.has(normalized.split(".")[0] ?? "");
}

function FieldIcon({ children }: { children: React.ReactNode }) {
  return (
    <span className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-400">
      {children}
    </span>
  );
}

export function RegisterOrganizationForm({
  locale,
  messages,
}: {
  locale: "en" | "fr";
  messages: RegisterOrganizationMessages;
}) {
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [siren, setSiren] = useState("");
  const router = useRouter();

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    const values = new FormData(event.currentTarget);
    const domain = String(values.get("domain") ?? "");
    if (isPublicEmailDomain(domain)) {
      setError(messages.publicDomain);
      return;
    }
    if (!isValidSiren(siren)) {
      setError(messages.invalidSiren);
      return;
    }
    setSubmitting(true);

    try {
      const response = await fetch(
        `${process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000"}/auth/register`,
        {
          method: "POST",
          credentials: "include",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            siren,
            domain,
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
      if (response.status === 409) {
        const payload = (await response.json().catch(() => null)) as { detail?: string } | null;
        if (payload?.detail?.includes("SIREN")) {
          setError(messages.sirenTaken);
        } else if (payload?.detail?.includes("domain")) {
          setError(messages.domainTaken);
        } else {
          setError(messages.organizationTaken);
        }
        return;
      }
      if (response.status === 422) {
        const payload = (await response.json().catch(() => null)) as ValidationErrorBody | null;
        const issue = payload?.detail?.[0];
        const location = issue?.loc ?? [];
        const field = location[location.length - 1];
        if (field === "siren") {
          setError(messages.invalidSiren);
        } else if (field === "domain") {
          setError(messages.invalidDomain);
        } else if (field === "email") {
          setError(messages.invalidAdminEmail);
        } else {
          setError(messages.registrationFailed);
        }
        return;
      }
      setError(messages.registrationFailed);
    } catch {
      setError(messages.registrationFailed);
    } finally {
      setSubmitting(false);
    }
  }

  const inputClass =
    "w-full rounded-lg border border-slate-300 bg-slate-50/40 py-2.5 pl-10 pr-3.5 text-sm text-slate-900 placeholder:text-slate-400 focus:border-[var(--primary)] focus:bg-white focus:outline-none";

  return (
    <form className="mt-7 space-y-4" onSubmit={submit}>
      <div>
        <label className="mb-1.5 block text-xs font-semibold text-slate-700" htmlFor="organizationName">
          {messages.organizationName}
        </label>
        <div className="relative">
          <FieldIcon>
            <svg aria-hidden="true" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="1.8" viewBox="0 0 24 24">
              <path d="M4 21V5a1 1 0 0 1 1-1h9a1 1 0 0 1 1 1v16M15 9h4a1 1 0 0 1 1 1v11M8 8h3M8 12h3M8 16h3M2 21h20" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
          </FieldIcon>
          <input
            className={inputClass}
            id="organizationName"
            name="organizationName"
            autoComplete="organization"
            maxLength={120}
            placeholder={messages.companyPlaceholder}
            required
          />
        </div>
      </div>
      <div>
        <label className="mb-1.5 block text-xs font-semibold text-slate-700" htmlFor="siren">
          {messages.siren}
        </label>
        <div className="relative">
          <FieldIcon>
            <svg aria-hidden="true" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="1.8" viewBox="0 0 24 24">
              <path d="M5 9h14M5 15h14M9 4 7 20M17 4l-2 16" strokeLinecap="round" />
            </svg>
          </FieldIcon>
          <input
            className={inputClass}
            id="siren"
            name="siren"
            autoComplete="off"
            inputMode="numeric"
            maxLength={15}
            minLength={9}
            onChange={(event) =>
              setSiren(event.target.value.replace(/\D/g, "").slice(0, 9))
            }
            pattern="[0-9]{9}"
            placeholder={messages.sirenPlaceholder}
            required
            value={siren}
          />
        </div>
        <p className="mt-1.5 text-[11px] text-slate-500">{messages.sirenHint}</p>
      </div>
      <div>
        <label className="mb-1.5 block text-xs font-semibold text-slate-700" htmlFor="domain">
          {messages.domain}
        </label>
        <div className="relative">
          <FieldIcon>
            <svg aria-hidden="true" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="1.8" viewBox="0 0 24 24">
              <circle cx="12" cy="12" r="9" />
              <path d="M3 12h18M12 3c2.5 2.7 3.8 5.7 3.8 9s-1.3 6.3-3.8 9c-2.5-2.7-3.8-5.7-3.8-9S9.5 5.7 12 3Z" />
            </svg>
          </FieldIcon>
          <input
            className={inputClass}
            id="domain"
            name="domain"
            autoCapitalize="none"
            maxLength={253}
            pattern="[a-z0-9](?:[a-z0-9\-]*[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9\-]*[a-z0-9])?)+"
            placeholder="acme.com"
            required
          />
        </div>
        <p className="mt-1.5 text-[11px] text-slate-500">{messages.domainHint}</p>
      </div>
      <div>
        <label className="mb-1.5 block text-xs font-semibold text-slate-700" htmlFor="email">
          {messages.adminEmail}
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
            placeholder={messages.adminEmailPlaceholder}
            required
          />
        </div>
      </div>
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
            autoComplete="new-password"
            maxLength={1024}
            minLength={12}
            required
          />
        </div>
        <p className="mt-1.5 text-[11px] text-slate-500">{messages.passwordHint}</p>
      </div>
      <label className="flex items-start gap-2.5 pt-1 text-[11px] leading-4 text-slate-600">
        <input
          className="mt-0.5 h-3.5 w-3.5 rounded border-slate-300 accent-[var(--primary)]"
          name="terms"
          required
          type="checkbox"
        />
        <span>{messages.registerTerms}</span>
      </label>
      <div aria-live="polite" className="min-h-5 text-xs font-semibold text-red-700">
        {error}
      </div>
      <button
        className="flex w-full items-center justify-center gap-2 rounded-lg bg-[var(--primary)] px-5 py-3 text-sm font-bold text-white shadow-sm transition hover:brightness-110 disabled:cursor-wait disabled:opacity-60"
        disabled={submitting}
        type="submit"
      >
        {submitting ? messages.creatingAccount : messages.createAccount}
        <svg aria-hidden="true" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="2" viewBox="0 0 24 24">
          <path d="M5 12h14m-6-6 6 6-6 6" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      </button>
    </form>
  );
}
