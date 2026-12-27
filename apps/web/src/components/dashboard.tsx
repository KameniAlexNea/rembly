"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { LocaleSwitch } from "@/components/locale-switch";

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

type SessionUser = {
  id: string;
  email: string;
  roles: string[];
  orgId: string;
  teamIds: string[];
  active: boolean;
};

type Organization = {
  id: string;
  siren: string;
  domain: string;
  name: string;
  locale: string;
  active: boolean;
};

type AdminUser = {
  id: string;
  email: string;
  roles: string[];
  active: boolean;
};

type Team = {
  id: string;
  name: string;
  memberIds: string[];
  managerIds: string[];
  active: boolean;
};

type DashboardMessages = {
  dashboard: string;
  dashboardWelcome: string;
  dashboardSubtitle: string;
  yourAccount: string;
  workspace: string;
  companyName: string;
  companySiren: string;
  companyDomain: string;
  email: string;
  roles: string;
  teamMembers: string;
  teamsTitle: string;
  membersLabel: string;
  managersLabel: string;
  noTeams: string;
  loadingDashboard: string;
  sessionExpired: string;
  signIn: string;
  signOut: string;
  signOutFailed: string;
  activeLabel: string;
  pendingApprovalLabel: string;
  approve: string;
  approving: string;
  approveFailed: string;
  language: string;
};

function cookieValue(name: string) {
  return document.cookie
    .split("; ")
    .find((entry) => entry.startsWith(`${name}=`))
    ?.slice(name.length + 1);
}

function formatRole(role: string) {
  return role.charAt(0).toUpperCase() + role.slice(1);
}

export function Dashboard({
  locale,
  messages,
}: {
  locale: "en" | "fr";
  messages: DashboardMessages;
}) {
  const [state, setState] = useState<"loading" | "ready" | "expired">("loading");
  const [user, setUser] = useState<SessionUser | null>(null);
  const [organization, setOrganization] = useState<Organization | null>(null);
  const [users, setUsers] = useState<AdminUser[]>([]);
  const [teams, setTeams] = useState<Team[]>([]);
  const [signingOut, setSigningOut] = useState(false);
  const [logoutError, setLogoutError] = useState<string | null>(null);
  const [approvingId, setApprovingId] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const router = useRouter();

  useEffect(() => {
    let active = true;

    async function load() {
      try {
        const sessionResponse = await fetch(`${API_URL}/auth/session`, {
          credentials: "include",
        });
        if (!sessionResponse.ok) {
          if (active) setState("expired");
          return;
        }
        const session = (await sessionResponse.json()) as { user: SessionUser };
        if (!active) return;
        setUser(session.user);

        const organizationResponse = await fetch(`${API_URL}/organizations/me`, {
          credentials: "include",
        });
        if (organizationResponse.ok && active) {
          setOrganization((await organizationResponse.json()) as Organization);
        }

        if (session.user.roles.includes("admin")) {
          const [usersResponse, teamsResponse] = await Promise.all([
            fetch(`${API_URL}/admin/users`, { credentials: "include" }),
            fetch(`${API_URL}/admin/teams`, { credentials: "include" }),
          ]);
          if (!active) return;
          if (usersResponse.ok) {
            setUsers((await usersResponse.json()) as AdminUser[]);
          }
          if (teamsResponse.ok) {
            setTeams((await teamsResponse.json()) as Team[]);
          }
        }
        if (active) setState("ready");
      } catch {
        if (active) setState("expired");
      }
    }

    void load();
    return () => {
      active = false;
    };
  }, []);

  async function approveUser(userId: string) {
    setApprovingId(userId);
    setActionError(null);
    try {
      const response = await fetch(`${API_URL}/admin/users/${userId}/approve`, {
        method: "POST",
        credentials: "include",
        headers: { "X-CSRF-Token": cookieValue("rembly_csrf") ?? "" },
      });
      if (!response.ok) {
        setActionError(messages.approveFailed);
        return;
      }
      const approved = (await response.json()) as AdminUser;
      setUsers((current) =>
        current.map((member) => (member.id === approved.id ? approved : member)),
      );
    } catch {
      setActionError(messages.approveFailed);
    } finally {
      setApprovingId(null);
    }
  }

  async function signOut() {
    setSigningOut(true);
    setLogoutError(null);
    try {
      const response = await fetch(`${API_URL}/auth/logout`, {
        method: "POST",
        credentials: "include",
        headers: { "X-CSRF-Token": cookieValue("rembly_csrf") ?? "" },
      });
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

  const isAdmin = user?.roles.includes("admin") ?? false;
  const roleBadgeClass =
    "rounded-full bg-[var(--primary)]/10 px-3 py-1 text-xs font-bold uppercase tracking-wide text-[var(--primary)]";

  return (
    <div className="min-h-screen bg-[var(--background)] text-[var(--text)]">
      <header className="border-b border-[var(--dark)]/10 bg-white">
        <div className="mx-auto flex w-full max-w-6xl items-center justify-between gap-4 px-6 py-4 sm:px-10">
          <Link className="text-xl font-bold tracking-tight" href={`/${locale}/dashboard`}>
            rembly
          </Link>
          <div className="flex items-center gap-3">
            <LocaleSwitch locale={locale} path="dashboard" />
            <button
              className="rounded-full bg-[var(--primary)] px-4 py-2 text-sm font-semibold text-white disabled:opacity-60"
              disabled={signingOut}
              onClick={signOut}
              type="button"
            >
              {messages.signOut}
            </button>
          </div>
        </div>
      </header>

      <main className="mx-auto flex w-full max-w-6xl flex-col gap-8 px-6 py-10 sm:px-10">
        {state === "loading" ? (
          <p className="text-[var(--text)]/70">{messages.loadingDashboard}</p>
        ) : null}

        {state === "expired" ? (
          <div className="space-y-4 rounded-2xl bg-white p-8 shadow-sm">
            <p>{messages.sessionExpired}</p>
            <Link
              className="inline-block rounded-xl bg-[var(--primary)] px-5 py-3 font-semibold text-white"
              href={`/${locale}/sign-in`}
            >
              {messages.signIn}
            </Link>
          </div>
        ) : null}

        {state === "ready" && user ? (
          <>
            <section className="rounded-[2rem] bg-[var(--dark)] p-8 text-white shadow-2xl shadow-[var(--primary)]/10 sm:p-12">
              <p className="text-sm font-bold uppercase tracking-[0.2em] text-[var(--accent)]">
                {messages.dashboard}
              </p>
              <h1 className="mt-4 text-4xl font-bold tracking-[-0.04em] sm:text-5xl">
                {messages.dashboardWelcome}
                {organization ? `, ${organization.name}` : ""}
              </h1>
              <p className="mt-4 max-w-xl leading-7 text-white/70">
                {messages.dashboardSubtitle}
              </p>
              <div className="mt-6 flex flex-wrap items-center gap-2">
                <span className="rounded-full bg-white/10 px-3 py-1 text-sm font-semibold">
                  {user.email}
                </span>
                {user.roles.map((role) => (
                  <span
                    className="rounded-full bg-[var(--accent)]/20 px-3 py-1 text-sm font-semibold text-[var(--accent)]"
                    key={role}
                  >
                    {formatRole(role)}
                  </span>
                ))}
              </div>
            </section>

            <div className="grid gap-6 lg:grid-cols-2">
              <section className="rounded-2xl bg-white p-6 shadow-sm">
                <h2 className="text-lg font-bold">{messages.yourAccount}</h2>
                <dl className="mt-4 space-y-3 text-sm">
                  <div>
                    <dt className="text-[var(--text)]/60">{messages.email}</dt>
                    <dd className="mt-1 font-semibold">{user.email}</dd>
                  </div>
                  <div>
                    <dt className="text-[var(--text)]/60">{messages.roles}</dt>
                    <dd className="mt-2 flex flex-wrap gap-2">
                      {user.roles.map((role) => (
                        <span className={roleBadgeClass} key={role}>
                          {formatRole(role)}
                        </span>
                      ))}
                    </dd>
                  </div>
                </dl>
              </section>

              {organization ? (
                <section className="rounded-2xl bg-white p-6 shadow-sm">
                  <h2 className="text-lg font-bold">{messages.workspace}</h2>
                  <dl className="mt-4 space-y-3 text-sm">
                    <div>
                      <dt className="text-[var(--text)]/60">{messages.companyName}</dt>
                      <dd className="mt-1 font-semibold">{organization.name}</dd>
                    </div>
                    <div>
                      <dt className="text-[var(--text)]/60">{messages.companySiren}</dt>
                      <dd className="mt-1 font-mono">{organization.siren}</dd>
                    </div>
                    <div>
                      <dt className="text-[var(--text)]/60">{messages.companyDomain}</dt>
                      <dd className="mt-1 font-mono">{organization.domain}</dd>
                    </div>
                    <div>
                      <dt className="text-[var(--text)]/60">{messages.language}</dt>
                      <dd className="mt-1 font-semibold">{organization.locale}</dd>
                    </div>
                  </dl>
                </section>
              ) : null}
            </div>

            {isAdmin ? (
              <div className="grid gap-6 lg:grid-cols-2">
                <section className="rounded-2xl bg-white p-6 shadow-sm">
                  <h2 className="text-lg font-bold">{messages.teamMembers}</h2>
                  <ul className="mt-4 divide-y divide-[var(--dark)]/10">
                    {users.map((member) => (
                      <li
                        className="flex flex-wrap items-center justify-between gap-3 py-3"
                        key={member.id}
                      >
                        <div>
                          <p className="font-semibold">{member.email}</p>
                          <div className="mt-1 flex flex-wrap gap-2">
                            {member.roles.map((role) => (
                              <span className={roleBadgeClass} key={role}>
                                {formatRole(role)}
                              </span>
                            ))}
                          </div>
                        </div>
                        {member.active ? (
                          <span className="text-xs font-semibold text-[var(--text)]/60">
                            {messages.activeLabel}
                          </span>
                        ) : (
                          <div className="flex items-center gap-3">
                            <span className="text-xs font-semibold text-[var(--text)]/60">
                              {messages.pendingApprovalLabel}
                            </span>
                            <button
                              className="rounded-full bg-[var(--primary)] px-3 py-1 text-xs font-semibold text-white disabled:opacity-60"
                              disabled={approvingId === member.id}
                              onClick={() => approveUser(member.id)}
                              type="button"
                            >
                              {approvingId === member.id ? messages.approving : messages.approve}
                            </button>
                          </div>
                        )}
                      </li>
                    ))}
                  </ul>
                </section>

                <section className="rounded-2xl bg-white p-6 shadow-sm">
                  <h2 className="text-lg font-bold">{messages.teamsTitle}</h2>
                  {teams.length === 0 ? (
                    <p className="mt-4 text-sm text-[var(--text)]/60">{messages.noTeams}</p>
                  ) : (
                    <ul className="mt-4 divide-y divide-[var(--dark)]/10">
                      {teams.map((team) => (
                        <li className="py-3" key={team.id}>
                          <p className="font-semibold">{team.name}</p>
                          <p className="mt-1 text-xs font-semibold text-[var(--text)]/60">
                            {messages.membersLabel}: {team.memberIds.length}
                            {" · "}
                            {messages.managersLabel}: {team.managerIds.length}
                          </p>
                        </li>
                      ))}
                    </ul>
                  )}
                </section>
              </div>
            ) : null}

            {actionError ? (
              <p aria-live="polite" className="text-sm font-semibold text-red-700">
                {actionError}
              </p>
            ) : null}

            {logoutError ? (
              <p aria-live="polite" className="text-sm font-semibold text-red-700">
                {logoutError}
              </p>
            ) : null}
          </>
        ) : null}
      </main>
    </div>
  );
}
