"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

type User = {
  email: string;
  roles: string[];
  orgId: string;
};

type AccountMessages = {
  signIn: string;
  signedInAs: string;
  roles: string;
  organizationLabel: string;
  signOut: string;
  signOutFailed: string;
  loadingAccount: string;
  sessionExpired: string;
};

function cookieValue(name: string) {
  return document.cookie
    .split("; ")
    .find((entry) => entry.startsWith(`${name}=`))
    ?.slice(name.length + 1);
}

export function AccountSession({
  locale,
  messages,
}: {
  locale: "en" | "fr";
  messages: AccountMessages;
}) {
  const [user, setUser] = useState<User | null>(null);
  const [expired, setExpired] = useState(false);
  const [signingOut, setSigningOut] = useState(false);
  const [logoutError, setLogoutError] = useState<string | null>(null);
  const router = useRouter();

  useEffect(() => {
    let active = true;
    void fetch(
        `${process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000"}/auth/session`,
        { credentials: "include" },
      )
        .then(async (response) => {
          if (!response.ok) {
            if (active) setExpired(true);
            return;
          }
          const session = (await response.json()) as { user: User };
          if (active) setUser(session.user);
        })
        .catch(() => {
          if (active) setExpired(true);
        });
    return () => {
      active = false;
    };
  }, []);

  async function signOut() {
    setSigningOut(true);
    setLogoutError(null);
    try {
      const response = await fetch(
        `${process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000"}/auth/logout`,
        {
          method: "POST",
          credentials: "include",
          headers: { "X-CSRF-Token": cookieValue("rembly_csrf") ?? "" },
        },
      );
      if (!response.ok) {
        setLogoutError(messages.signOutFailed);
        return;
      }
      router.replace(`/${locale}/sign-in`);
    } catch {
      setLogoutError(messages.signOutFailed);
    } finally {
      setSigningOut(false);
    }
  }

  if (expired) {
    return (
      <div className="space-y-5">
        <p>{messages.sessionExpired}</p>
        <Link className="font-semibold text-[var(--primary)]" href={`/${locale}/sign-in`}>
          {messages.signIn}
        </Link>
      </div>
    );
  }

  if (!user) {
    return <p>{messages.loadingAccount}</p>;
  }

  return (
    <div className="space-y-7">
      <div>
        <p className="text-sm text-[var(--text)]/60">{messages.signedInAs}</p>
        <p className="mt-1 text-2xl font-bold">{user.email}</p>
      </div>
      <dl className="grid gap-4 rounded-2xl bg-[var(--background)] p-5">
        <div>
          <dt className="text-sm text-[var(--text)]/60">{messages.roles}</dt>
          <dd className="mt-1 font-semibold">{user.roles.join(", ")}</dd>
        </div>
        <div>
          <dt className="text-sm text-[var(--text)]/60">{messages.organizationLabel}</dt>
          <dd className="mt-1 break-all font-mono text-sm">{user.orgId}</dd>
        </div>
      </dl>
      <button
        className="rounded-xl border border-[var(--dark)]/20 px-5 py-3 font-semibold disabled:opacity-60"
        disabled={signingOut}
        onClick={signOut}
        type="button"
      >
        {messages.signOut}
      </button>
      {logoutError ? (
        <p aria-live="polite" className="text-sm font-semibold text-red-700">
          {logoutError}
        </p>
      ) : null}
    </div>
  );
}
