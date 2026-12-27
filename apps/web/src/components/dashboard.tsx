"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { AppShell } from "@/components/app-shell";
import { useSessionGuard } from "@/hooks/use-session-guard";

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

type TeamOption = {
  id: string;
  name: string;
  selected: boolean;
};

type DashboardMessages = {
  dashboard: string;
  dashboardWelcome: string;
  dashboardSubtitle: string;
  loadingDashboard: string;
  sessionExpired: string;
  signIn: string;
  signOut: string;
  signOutFailed: string;
  sidebarDashboard: string;
  sidebarExpenses: string;
  sidebarTeams: string;
  sidebarReimbursements: string;
  sidebarWorkspace: string;
  sidebarSettings: string;
  breadcrumbRoot: string;
  statusSelfHosted: string;
  teamSelectorLabel: string;
  statMembers: string;
  statActive: string;
  statTeams: string;
  statTeamCount: string;
  statPendingExpenses: string;
  statPendingCount: string;
  statNoPending: string;
  pendingApprovalLabel: string;
  teamSelectFailed: string;
};

function cookieValue(name: string) {
  return document.cookie
    .split("; ")
    .find((entry) => entry.startsWith(`${name}=`))
    ?.slice(name.length + 1);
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
  const [availableTeams, setAvailableTeams] = useState<TeamOption[]>([]);
  const [signingOut, setSigningOut] = useState(false);
  const [logoutError, setLogoutError] = useState<string | null>(null);
  const [selectingTeamId, setSelectingTeamId] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const router = useRouter();
  useSessionGuard(locale);

  useEffect(() => {
    let active = true;

    async function load() {
      try {
        const sessionResponse = await fetch(`${API_URL}/auth/session`, {
          credentials: "include",
        });
        if (!sessionResponse.ok) {
          if (active) {
            setState("expired");
            router.replace(`/${locale}/sign-in`);
          }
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

        const teamsResponse = await fetch(`${API_URL}/auth/teams`, {
          credentials: "include",
        });
        if (teamsResponse.ok && active) {
          setAvailableTeams((await teamsResponse.json()) as TeamOption[]);
        }

        if (session.user.roles.includes("admin")) {
          const [usersResponse, adminTeamsResponse] = await Promise.all([
            fetch(`${API_URL}/admin/users`, { credentials: "include" }),
            fetch(`${API_URL}/admin/teams`, { credentials: "include" }),
          ]);
          if (!active) return;
          if (usersResponse.ok) {
            setUsers((await usersResponse.json()) as AdminUser[]);
          }
          if (adminTeamsResponse.ok) {
            setTeams((await adminTeamsResponse.json()) as Team[]);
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
  }, [locale, router]);

  async function selectTeam(teamId: string) {
    if (!teamId) {
      return;
    }
    setSelectingTeamId(teamId);
    setActionError(null);
    try {
      const response = await fetch(`${API_URL}/auth/team`, {
        method: "POST",
        credentials: "include",
        headers: {
          "Content-Type": "application/json",
          "X-CSRF-Token": cookieValue("rembly_csrf") ?? "",
        },
        body: JSON.stringify({ teamId }),
      });
      if (!response.ok) {
        setActionError(messages.teamSelectFailed);
        return;
      }
      const result = (await response.json()) as { teamId: string };
      setAvailableTeams((current) =>
        current.map((option) => ({ ...option, selected: option.id === result.teamId })),
      );
      setUser((current) =>
        current ? { ...current, teamIds: [result.teamId] } : current,
      );
      if (user) {
        setTeams((current) =>
          current.map((team) => {
            const members = team.memberIds.filter((id) => id !== user.id);
            return team.id === result.teamId
              ? { ...team, memberIds: [...members, user.id] }
              : { ...team, memberIds: members };
          }),
        );
      }
    } catch {
      setActionError(messages.teamSelectFailed);
    } finally {
      setSelectingTeamId(null);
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
      window.location.replace(`/${locale}/sign-in`);
    } catch {
      setLogoutError(messages.signOutFailed);
    } finally {
      setSigningOut(false);
    }
  }

  const isAdmin = user?.roles.includes("admin") ?? false;
  const activeMembers = users.filter((member) => member.active).length;
  const pendingMembers = users.filter((member) => !member.active).length;

  return (
    <AppShell
      activeNav="dashboard"
      breadcrumb={messages.dashboard}
      locale={locale}
      messages={messages}
      onSelectTeam={selectTeam}
      onSignOut={signOut}
      selectingTeamId={selectingTeamId}
      signingOut={signingOut}
      teams={availableTeams}
      user={user}
    >
      {state === "loading" ? (
        <p className="text-sm text-slate-500">{messages.loadingDashboard}</p>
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
          <section className="relative overflow-hidden rounded-2xl bg-[var(--dark)] p-6 text-white shadow-lg sm:p-8">
            <div className="absolute right-0 top-0 h-full w-56 opacity-20">
              <svg aria-hidden="true" className="h-full w-full" viewBox="0 0 200 160">
                <rect fill="none" height="44" rx="6" stroke="currentColor" strokeWidth="2" width="44" x="120" y="18" />
                <rect fill="none" height="40" rx="6" stroke="currentColor" strokeWidth="2" width="60" x="90" y="80" />
                <rect fill="none" height="6" rx="3" stroke="currentColor" strokeWidth="2" width="26" x="10" y="132" />
              </svg>
            </div>
            <p className="text-[11px] font-bold uppercase tracking-[0.2em] text-[var(--accent)]">
              {messages.dashboard}
            </p>
            <h1 className="mt-3 text-3xl font-bold tracking-[-0.03em] sm:text-4xl">
              {messages.dashboardWelcome}
              {organization ? `, ${organization.name}` : ""}
            </h1>
            <p className="mt-3 max-w-xl text-sm leading-6 text-white/70">
              {messages.dashboardSubtitle}
            </p>
          </section>

          {isAdmin ? (
            <div className="grid gap-4 sm:grid-cols-3">
              <div className="rounded-2xl border border-slate-200/70 bg-white p-5 shadow-sm">
                <p className="text-xs font-medium text-slate-500">{messages.statMembers}</p>
                <p className="mt-2 text-2xl font-bold text-slate-900">
                  {activeMembers}{" "}
                  <span className="text-sm font-medium text-slate-500">{messages.statActive}</span>
                </p>
              </div>
              <Link
                className="rounded-2xl border border-slate-200/70 bg-white p-5 shadow-sm transition hover:border-[var(--primary)]/40"
                href={`/${locale}/settings`}
              >
                <p className="text-xs font-medium text-slate-500">{messages.statTeams}</p>
                <p className="mt-2 text-2xl font-bold text-slate-900">
                  {teams.length}{" "}
                  <span className="text-sm font-medium text-slate-500">{messages.statTeamCount}</span>
                </p>
                <p className="mt-1 text-[11px] text-slate-400">
                  {messages.sidebarSettings} {"›"}
                </p>
              </Link>
              <Link
                className="rounded-2xl border border-slate-200/70 bg-white p-5 shadow-sm transition hover:border-[var(--primary)]/40"
                href={`/${locale}/settings`}
              >
                <p className="text-xs font-medium text-slate-500">{messages.statPendingExpenses}</p>
                <p className="mt-2 text-2xl font-bold text-slate-900">
                  {pendingMembers}{" "}
                  <span className="text-sm font-medium text-slate-500">{messages.statPendingCount}</span>
                </p>
                <p className="mt-1 text-[11px] text-slate-400">
                  {pendingMembers === 0 ? messages.statNoPending : messages.pendingApprovalLabel}
                </p>
              </Link>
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
    </AppShell>
  );
}
