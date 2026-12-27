"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { FormEvent, useEffect, useState } from "react";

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

type SettingsMessages = {
  dashboard: string;
  sidebarDashboard: string;
  sidebarExpenses: string;
  sidebarTeams: string;
  sidebarReimbursements: string;
  sidebarWorkspace: string;
  sidebarSettings: string;
  breadcrumbRoot: string;
  statusSelfHosted: string;
  signOut: string;
  signOutFailed: string;
  teamSelectorLabel: string;
  loadingDashboard: string;
  sessionExpired: string;
  signIn: string;
  settingsSubtitle: string;
  settingsAdminOnly: string;
  settingsBack: string;
  pendingApprovalsTitle: string;
  pendingApprovalLabel: string;
  approve: string;
  approving: string;
  approveFailed: string;
  teamsAndDepartments: string;
  createTeam: string;
  add: string;
  addTeamPlaceholder: string;
  membersLabel: string;
  managersLabel: string;
  mainTeam: string;
  approvalFlowActive: string;
  noTeams: string;
  cancel: string;
  addFailed: string;
  teamSelectFailed: string;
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

function initials(email: string) {
  const local = email.split("@")[0] ?? email;
  const parts = local.split(/[._-]/).filter(Boolean);
  return ((parts[0]?.[0] ?? local[0] ?? "?") + (parts[1]?.[0] ?? "")).toUpperCase();
}

export function Settings({
  locale,
  messages,
}: {
  locale: "en" | "fr";
  messages: SettingsMessages;
}) {
  const [state, setState] = useState<"loading" | "ready" | "expired">("loading");
  const [user, setUser] = useState<SessionUser | null>(null);
  const [users, setUsers] = useState<AdminUser[]>([]);
  const [teams, setTeams] = useState<Team[]>([]);
  const [availableTeams, setAvailableTeams] = useState<TeamOption[]>([]);
  const [signingOut, setSigningOut] = useState(false);
  const [logoutError, setLogoutError] = useState<string | null>(null);
  const [approvingId, setApprovingId] = useState<string | null>(null);
  const [selectingTeamId, setSelectingTeamId] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [showAddTeam, setShowAddTeam] = useState(false);
  const [teamName, setTeamName] = useState("");
  const [addTeamBusy, setAddTeamBusy] = useState(false);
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

  async function addTeam(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setAddTeamBusy(true);
    setActionError(null);
    try {
      const response = await fetch(`${API_URL}/admin/teams`, {
        method: "POST",
        credentials: "include",
        headers: {
          "Content-Type": "application/json",
          "X-CSRF-Token": cookieValue("rembly_csrf") ?? "",
        },
        body: JSON.stringify({ name: teamName, memberIds: [], managerIds: [] }),
      });
      if (!response.ok) {
        setActionError(messages.addFailed);
        return;
      }
      const created = (await response.json()) as Team;
      setTeams((current) => [...current, created]);
      setAvailableTeams((current) =>
        [...current, { id: created.id, name: created.name, selected: false }].sort((a, b) =>
          a.name.localeCompare(b.name),
        ),
      );
      setTeamName("");
      setShowAddTeam(false);
    } catch {
      setActionError(messages.addFailed);
    } finally {
      setAddTeamBusy(false);
    }
  }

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
  const pendingUsers = users.filter((member) => !member.active);
  const roleBadgeClass =
    "rounded-full bg-[var(--primary)]/10 px-2.5 py-1 text-[10px] font-bold uppercase tracking-wide text-[var(--primary)]";

  return (
    <AppShell
      activeNav="settings"
      breadcrumb={messages.sidebarSettings}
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
          <div className="flex flex-wrap items-end justify-between gap-3">
            <div>
              <h1 className="text-2xl font-bold tracking-[-0.02em] text-slate-900">
                {messages.sidebarSettings}
              </h1>
              <p className="mt-1 text-sm text-slate-500">{messages.settingsSubtitle}</p>
            </div>
            <Link
              className="rounded-lg border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-slate-600 transition hover:border-[var(--primary)] hover:text-[var(--primary)]"
              href={`/${locale}/dashboard`}
            >
              ← {messages.settingsBack}
            </Link>
          </div>

          {!isAdmin ? (
            <div className="rounded-2xl border border-slate-200/70 bg-white p-6 text-sm text-slate-600 shadow-sm">
              {messages.settingsAdminOnly}
            </div>
          ) : null}

          {isAdmin && pendingUsers.length > 0 ? (
            <section className="rounded-2xl border border-amber-200 bg-white p-6 shadow-sm">
              <h2 className="text-base font-bold text-slate-900">
                {messages.pendingApprovalsTitle} ({pendingUsers.length})
              </h2>
              <ul className="mt-4 divide-y divide-slate-100">
                {pendingUsers.map((member) => (
                  <li className="flex items-center justify-between gap-3 py-3" key={member.id}>
                    <div className="flex items-center gap-3">
                      <span className="grid h-8 w-8 shrink-0 place-items-center rounded-full bg-amber-100 text-[10px] font-bold text-amber-700">
                        {initials(member.email)}
                      </span>
                      <div className="min-w-0">
                        <p className="truncate text-sm font-semibold text-slate-800">
                          {member.email}
                        </p>
                        <div className="mt-1 flex flex-wrap gap-1.5">
                          {member.roles.map((role) => (
                            <span className={roleBadgeClass} key={role}>
                              {formatRole(role)}
                            </span>
                          ))}
                        </div>
                      </div>
                    </div>
                    <button
                      className="rounded-lg bg-[var(--primary)] px-3 py-1.5 text-[11px] font-bold text-white disabled:opacity-60"
                      disabled={approvingId === member.id}
                      onClick={() => approveUser(member.id)}
                      type="button"
                    >
                      {approvingId === member.id ? messages.approving : messages.approve}
                    </button>
                  </li>
                ))}
              </ul>
            </section>
          ) : null}

          {isAdmin ? (
            <section className="rounded-2xl border border-slate-200/70 bg-white p-6 shadow-sm">
              <div className="flex items-center justify-between gap-3">
                <h2 className="text-base font-bold text-slate-900">{messages.teamsAndDepartments}</h2>
                <button
                  className="rounded-lg border border-slate-200 px-3 py-1.5 text-[11px] font-semibold text-slate-600 transition hover:border-[var(--primary)] hover:text-[var(--primary)]"
                  onClick={() => setShowAddTeam((value) => !value)}
                  type="button"
                >
                  + {messages.createTeam}
                </button>
              </div>

              {showAddTeam ? (
                <form className="mt-4 flex flex-wrap gap-2 rounded-xl bg-slate-50 p-3" onSubmit={addTeam}>
                  <input
                    className="min-w-0 flex-1 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                    onChange={(event) => setTeamName(event.target.value)}
                    placeholder={messages.addTeamPlaceholder}
                    required
                    value={teamName}
                  />
                  <button
                    className="rounded-lg bg-[var(--primary)] px-3 py-2 text-xs font-bold text-white disabled:opacity-60"
                    disabled={addTeamBusy}
                    type="submit"
                  >
                    {messages.add}
                  </button>
                  <button
                    className="rounded-lg border border-slate-300 px-3 py-2 text-xs font-semibold text-slate-600"
                    onClick={() => setShowAddTeam(false)}
                    type="button"
                  >
                    {messages.cancel}
                  </button>
                </form>
              ) : null}

              {teams.length === 0 ? (
                <p className="mt-4 text-sm text-slate-400">{messages.noTeams}</p>
              ) : (
                <ul className="mt-4 space-y-3">
                  {teams.map((team, index) => (
                    <li
                      className="flex items-center justify-between gap-3 rounded-xl border border-slate-100 p-3"
                      key={team.id}
                    >
                      <div>
                        <p className="text-sm font-semibold text-slate-800">{team.name}</p>
                        <p className="mt-1 text-[11px] text-slate-400">
                          {messages.membersLabel} : {team.memberIds.length}
                          {" • "}
                          {messages.managersLabel} : {team.managerIds.length}
                        </p>
                      </div>
                      {index === 0 ? (
                        <span className="rounded-full bg-[#e8f6ee] px-2.5 py-1 text-[10px] font-semibold text-[var(--primary)]">
                          {messages.mainTeam}
                        </span>
                      ) : null}
                    </li>
                  ))}
                </ul>
              )}
              <p className="mt-4 flex items-center gap-1.5 border-t border-slate-100 pt-3 text-[11px] text-slate-500">
                <span className="text-[var(--primary)]">✓</span>
                {messages.approvalFlowActive}
              </p>
            </section>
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
