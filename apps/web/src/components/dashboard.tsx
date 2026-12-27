"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { FormEvent, useEffect, useState } from "react";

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
  sidebarDashboard: string;
  sidebarExpenses: string;
  sidebarTeams: string;
  sidebarReimbursements: string;
  sidebarWorkspace: string;
  sidebarSettings: string;
  breadcrumbRoot: string;
  inviteMember: string;
  statusSelfHosted: string;
  lastSync: string;
  statMembers: string;
  statActive: string;
  statTeams: string;
  statTeamCount: string;
  statPendingExpenses: string;
  statPendingCount: string;
  statNoPending: string;
  manageOrganization: string;
  verifiedDomain: string;
  statusField: string;
  activeSelfHosted: string;
  add: string;
  memberName: string;
  memberStatus: string;
  inviteFooterPrefix: string;
  teamsAndDepartments: string;
  createTeam: string;
  mainTeam: string;
  approvalFlowActive: string;
  accessType: string;
  globalAdminAccess: string;
  employeeAccess: string;
  addMemberPlaceholder: string;
  addTeamPlaceholder: string;
  cancel: string;
  addFailed: string;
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
  const [showAddMember, setShowAddMember] = useState(false);
  const [addMemberEmail, setAddMemberEmail] = useState("");
  const [addMemberBusy, setAddMemberBusy] = useState(false);
  const [showAddTeam, setShowAddTeam] = useState(false);
  const [teamName, setTeamName] = useState("");
  const [addTeamBusy, setAddTeamBusy] = useState(false);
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

  async function addMember(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setAddMemberBusy(true);
    setActionError(null);
    try {
      const response = await fetch(`${API_URL}/admin/users`, {
        method: "POST",
        credentials: "include",
        headers: {
          "Content-Type": "application/json",
          "X-CSRF-Token": cookieValue("rembly_csrf") ?? "",
        },
        body: JSON.stringify({ email: addMemberEmail, roles: ["employee"], active: true }),
      });
      if (!response.ok) {
        setActionError(messages.addFailed);
        return;
      }
      const created = (await response.json()) as AdminUser;
      setUsers((current) => [...current, created]);
      setAddMemberEmail("");
      setShowAddMember(false);
    } catch {
      setActionError(messages.addFailed);
    } finally {
      setAddMemberBusy(false);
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
      setTeamName("");
      setShowAddTeam(false);
    } catch {
      setActionError(messages.addFailed);
    } finally {
      setAddTeamBusy(false);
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
  const activeMembers = users.filter((member) => member.active).length;
  const pendingMembers = users.filter((member) => !member.active).length;
  const managerCount = teams.reduce((total, team) => total + team.managerIds.length, 0);
  const languageLabel =
    organization?.locale === "fr" ? "Français (fr)" : "English (en)";
  const roleBadgeClass =
    "rounded-full bg-[var(--primary)]/10 px-2.5 py-1 text-[10px] font-bold uppercase tracking-wide text-[var(--primary)]";
  const navItems = [
    { label: messages.sidebarDashboard, active: true },
    { label: messages.sidebarExpenses, active: false },
    { label: messages.sidebarTeams, active: false },
    { label: messages.sidebarReimbursements, active: false },
    { label: messages.sidebarWorkspace, active: false },
    { label: messages.sidebarSettings, active: false },
  ];

  return (
    <div className="flex min-h-screen bg-[#eef3f0] text-slate-900">
      <aside className="hidden w-64 shrink-0 flex-col justify-between bg-[var(--dark)] px-4 py-6 text-white lg:flex">
        <div>
          <Link className="flex items-center gap-2 px-3 text-xl font-bold tracking-tight" href={`/${locale}/dashboard`}>
            <span className="grid h-8 w-8 place-items-center rounded-lg bg-white/10">
              <svg aria-hidden="true" className="h-4 w-4" viewBox="0 0 32 32">
                <path d="M5 22c0-9 6-15 21-16-1 13-7 20-16 20-2 0-4-.4-5-1Z" fill="var(--accent)" />
                <path d="M7 26 21 12" stroke="var(--dark)" strokeLinecap="round" strokeWidth="2" />
              </svg>
            </span>
            rembly
          </Link>
          <nav className="mt-8 space-y-1" aria-label={messages.dashboard}>
            {navItems.map((item) => (
              <span
                className={`flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium ${
                  item.active
                    ? "bg-white/10 text-white"
                    : "text-white/50"
                }`}
                key={item.label}
              >
                <span
                  aria-hidden="true"
                  className={`h-1.5 w-1.5 rounded-full ${item.active ? "bg-[var(--accent)]" : "bg-white/25"}`}
                />
                {item.label}
              </span>
            ))}
          </nav>
        </div>

        {user ? (
          <div className="rounded-xl border border-white/10 bg-white/5 p-3">
            <div className="flex items-center gap-2.5">
              <span className="grid h-8 w-8 place-items-center rounded-full bg-[var(--accent)]/20 text-xs font-bold text-[var(--accent)]">
                {initials(user.email)}
              </span>
              <div className="min-w-0">
                <p className="truncate text-xs font-semibold">{user.email}</p>
                <div className="mt-1 flex flex-wrap gap-1">
                  {user.roles.map((role) => (
                    <span className="rounded-full bg-white/10 px-1.5 py-0.5 text-[9px] font-semibold uppercase" key={role}>
                      {formatRole(role)}
                    </span>
                  ))}
                </div>
              </div>
            </div>
            <button
              className="mt-3 flex w-full items-center justify-center gap-1.5 rounded-lg border border-white/15 px-3 py-2 text-xs font-semibold text-white/80 transition hover:bg-white/10 disabled:opacity-60"
              disabled={signingOut}
              onClick={signOut}
              type="button"
            >
              {messages.signOut}
            </button>
          </div>
        ) : null}
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex items-center justify-between gap-4 border-b border-slate-200 bg-white px-5 py-3 sm:px-8">
          <p className="text-sm text-slate-400">
            <span className="font-medium text-slate-500">{messages.breadcrumbRoot}</span>
            <span className="mx-2">/</span>
            <span className="font-semibold text-slate-800">{messages.dashboard}</span>
          </p>
          <div className="flex items-center gap-3">
            <LocaleSwitch locale={locale} path="dashboard" />
            <button
              aria-label={messages.inviteMember}
              className="hidden rounded-lg border border-slate-200 p-2 text-slate-500 transition hover:border-[var(--primary)] hover:text-[var(--primary)] sm:inline-flex"
              onClick={() => setShowAddMember(true)}
              type="button"
            >
              <svg aria-hidden="true" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="1.8" viewBox="0 0 24 24">
                <path d="M18 8a6 6 0 1 0-12 0c0 7-3 8-3 8h18s-3-1-3-8M10 21h4" strokeLinecap="round" strokeLinejoin="round" />
              </svg>
            </button>
            {isAdmin ? (
              <button
                className="hidden rounded-lg bg-[var(--primary)] px-3.5 py-2 text-xs font-bold text-white shadow-sm transition hover:brightness-110 sm:inline-flex"
                onClick={() => setShowAddMember(true)}
                type="button"
              >
                + {messages.inviteMember}
              </button>
            ) : null}
            <span className="hidden rounded-full border border-[#bfe3cd] bg-[#e8f6ee] px-2.5 py-1 text-[10px] font-semibold text-[var(--primary)] md:inline">
              {messages.statusSelfHosted}
            </span>
            <button
              className="rounded-lg bg-[var(--primary)] px-3.5 py-2 text-xs font-bold text-white disabled:opacity-60 lg:hidden"
              disabled={signingOut}
              onClick={signOut}
              type="button"
            >
              {messages.signOut}
            </button>
          </div>
        </header>

        <main className="mx-auto flex w-full max-w-7xl flex-col gap-6 px-5 py-6 sm:px-8">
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
                <div className="mt-5 flex flex-wrap items-center justify-between gap-3">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="rounded-full bg-white/10 px-3 py-1 text-xs font-semibold">
                      {user.email}
                    </span>
                    {user.roles.map((role) => (
                      <span
                        className="rounded-full bg-[var(--accent)]/20 px-3 py-1 text-xs font-semibold text-[var(--accent)]"
                        key={role}
                      >
                        {formatRole(role)}
                      </span>
                    ))}
                  </div>
                  <p className="text-[11px] text-white/60">
                    {messages.lastSync}
                    {organization ? ` • ${messages.companySiren} ${organization.siren}` : ""}
                  </p>
                </div>
              </section>

              <div className="grid gap-4 sm:grid-cols-3">
                <div className="rounded-2xl border border-slate-200/70 bg-white p-5 shadow-sm">
                  <p className="text-xs font-medium text-slate-500">{messages.statMembers}</p>
                  <p className="mt-2 text-2xl font-bold text-slate-900">
                    {activeMembers}{" "}
                    <span className="text-sm font-medium text-slate-500">{messages.statActive}</span>
                  </p>
                  <p className="mt-1 truncate text-[11px] text-slate-400">{user.email}</p>
                </div>
                <div className="rounded-2xl border border-slate-200/70 bg-white p-5 shadow-sm">
                  <p className="text-xs font-medium text-slate-500">{messages.statTeams}</p>
                  <p className="mt-2 text-2xl font-bold text-slate-900">
                    {teams.length}{" "}
                    <span className="text-sm font-medium text-slate-500">{messages.statTeamCount}</span>
                  </p>
                  <p className="mt-1 text-[11px] text-slate-400">
                    {teams[0]?.name ?? messages.noTeams}
                    {" • "}
                    {messages.managersLabel} : {managerCount}
                  </p>
                </div>
                <div className="rounded-2xl border border-slate-200/70 bg-white p-5 shadow-sm">
                  <p className="text-xs font-medium text-slate-500">{messages.statPendingExpenses}</p>
                  <p className="mt-2 text-2xl font-bold text-slate-900">
                    {pendingMembers}{" "}
                    <span className="text-sm font-medium text-slate-500">{messages.statPendingCount}</span>
                  </p>
                  <p className="mt-1 text-[11px] text-slate-400">
                    {pendingMembers === 0 ? messages.statNoPending : messages.pendingApprovalLabel}
                  </p>
                </div>
              </div>

              <div className="grid gap-6 lg:grid-cols-2">
                {organization ? (
                  <section className="rounded-2xl border border-slate-200/70 bg-white p-6 shadow-sm">
                    <div className="flex items-center justify-between gap-3">
                      <h2 className="text-base font-bold text-slate-900">{messages.workspace}</h2>
                      <span className="rounded-lg border border-slate-200 px-3 py-1.5 text-[11px] font-semibold text-slate-600">
                        {messages.manageOrganization}
                      </span>
                    </div>
                    <dl className="mt-5 space-y-3 text-sm">
                      <div className="flex items-center justify-between gap-4">
                        <dt className="text-slate-500">{messages.companyName}</dt>
                        <dd className="text-right font-semibold text-slate-800">{organization.name}</dd>
                      </div>
                      <div className="flex items-center justify-between gap-4">
                        <dt className="text-slate-500">{messages.companySiren}</dt>
                        <dd className="text-right font-mono text-slate-800">{organization.siren}</dd>
                      </div>
                      <div className="flex items-center justify-between gap-4">
                        <dt className="text-slate-500">{messages.companyDomain}</dt>
                        <dd className="flex items-center gap-2 text-right font-mono text-slate-800">
                          {organization.domain}
                          <span className="rounded-full bg-[#e8f6ee] px-2 py-0.5 text-[10px] font-semibold text-[var(--primary)]">
                            ✓ {messages.verifiedDomain}
                          </span>
                        </dd>
                      </div>
                      <div className="flex items-center justify-between gap-4">
                        <dt className="text-slate-500">{messages.language}</dt>
                        <dd className="text-right font-semibold text-slate-800">{languageLabel}</dd>
                      </div>
                      <div className="flex items-center justify-between gap-4">
                        <dt className="text-slate-500">{messages.statusField}</dt>
                        <dd className="text-right">
                          <span className="rounded-full bg-[#e8f6ee] px-2.5 py-1 text-[10px] font-semibold text-[var(--primary)]">
                            {messages.activeSelfHosted}
                          </span>
                        </dd>
                      </div>
                    </dl>
                  </section>
                ) : null}

                <section id="members" className="rounded-2xl border border-slate-200/70 bg-white p-6 shadow-sm">
                  <div className="flex items-center justify-between gap-3">
                    <h2 className="text-base font-bold text-slate-900">
                      {messages.teamMembers} ({users.length})
                    </h2>
                    {isAdmin ? (
                      <button
                        className="rounded-lg bg-[var(--primary)] px-3 py-1.5 text-[11px] font-bold text-white transition hover:brightness-110"
                        onClick={() => setShowAddMember((value) => !value)}
                        type="button"
                      >
                        + {messages.add}
                      </button>
                    ) : null}
                  </div>

                  {showAddMember && isAdmin ? (
                    <form className="mt-4 flex flex-wrap gap-2 rounded-xl bg-slate-50 p-3" onSubmit={addMember}>
                      <input
                        className="min-w-0 flex-1 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                        onChange={(event) => setAddMemberEmail(event.target.value)}
                        placeholder={messages.addMemberPlaceholder}
                        required
                        type="email"
                        value={addMemberEmail}
                      />
                      <button
                        className="rounded-lg bg-[var(--primary)] px-3 py-2 text-xs font-bold text-white disabled:opacity-60"
                        disabled={addMemberBusy}
                        type="submit"
                      >
                        {messages.add}
                      </button>
                      <button
                        className="rounded-lg border border-slate-300 px-3 py-2 text-xs font-semibold text-slate-600"
                        onClick={() => setShowAddMember(false)}
                        type="button"
                      >
                        {messages.cancel}
                      </button>
                    </form>
                  ) : null}

                  <table className="mt-4 w-full text-left text-sm">
                    <thead>
                      <tr className="border-b border-slate-100 text-[11px] uppercase tracking-wide text-slate-400">
                        <th className="pb-2 font-semibold">{messages.memberName}</th>
                        <th className="pb-2 text-right font-semibold">{messages.memberStatus}</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {users.map((member) => (
                        <tr key={member.id}>
                          <td className="py-3">
                            <div className="flex items-center gap-3">
                              <span className="grid h-8 w-8 shrink-0 place-items-center rounded-full bg-[var(--primary)]/10 text-[10px] font-bold text-[var(--primary)]">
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
                          </td>
                          <td className="py-3 text-right">
                            {member.active ? (
                              <span className="inline-flex items-center gap-1 rounded-full bg-[#e8f6ee] px-2.5 py-1 text-[10px] font-semibold text-[var(--primary)]">
                                ● {messages.activeLabel}
                              </span>
                            ) : (
                              <div className="flex items-center justify-end gap-2">
                                <span className="inline-flex items-center gap-1 rounded-full bg-amber-50 px-2.5 py-1 text-[10px] font-semibold text-amber-700">
                                  ● {messages.pendingApprovalLabel}
                                </span>
                                {isAdmin ? (
                                  <button
                                    className="rounded-lg bg-[var(--primary)] px-2.5 py-1 text-[10px] font-bold text-white disabled:opacity-60"
                                    disabled={approvingId === member.id}
                                    onClick={() => approveUser(member.id)}
                                    type="button"
                                  >
                                    {approvingId === member.id ? messages.approving : messages.approve}
                                  </button>
                                ) : null}
                              </div>
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                  {organization ? (
                    <p className="mt-4 border-t border-slate-100 pt-3 text-[11px] text-slate-400">
                      {messages.inviteFooterPrefix}
                      <span className="font-semibold text-slate-500">{organization.domain}</span>
                    </p>
                  ) : null}
                </section>
              </div>

              <div className="grid gap-6 lg:grid-cols-2">
                <section className="rounded-2xl border border-slate-200/70 bg-white p-6 shadow-sm">
                  <div className="flex items-center justify-between gap-3">
                    <h2 className="text-base font-bold text-slate-900">{messages.teamsAndDepartments}</h2>
                    {isAdmin ? (
                      <button
                        className="rounded-lg border border-slate-200 px-3 py-1.5 text-[11px] font-semibold text-slate-600 transition hover:border-[var(--primary)] hover:text-[var(--primary)]"
                        onClick={() => setShowAddTeam((value) => !value)}
                        type="button"
                      >
                        + {messages.createTeam}
                      </button>
                    ) : null}
                  </div>

                  {showAddTeam && isAdmin ? (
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
                        <li className="flex items-center justify-between gap-3 rounded-xl border border-slate-100 p-3" key={team.id}>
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

                <section className="rounded-2xl border border-slate-200/70 bg-white p-6 shadow-sm">
                  <h2 className="text-base font-bold text-slate-900">{messages.yourAccount}</h2>
                  <dl className="mt-5 space-y-3 text-sm">
                    <div className="flex items-center justify-between gap-4">
                      <dt className="text-slate-500">{messages.email}</dt>
                      <dd className="text-right font-semibold text-slate-800">{user.email}</dd>
                    </div>
                    <div className="flex items-center justify-between gap-4">
                      <dt className="text-slate-500">{messages.roles}</dt>
                      <dd className="flex flex-wrap justify-end gap-1.5">
                        {user.roles.map((role) => (
                          <span className={roleBadgeClass} key={role}>
                            {formatRole(role)}
                          </span>
                        ))}
                      </dd>
                    </div>
                    <div className="flex items-center justify-between gap-4">
                      <dt className="text-slate-500">{messages.accessType}</dt>
                      <dd className="text-right font-semibold text-slate-800">
                        {isAdmin ? messages.globalAdminAccess : messages.employeeAccess}
                      </dd>
                    </div>
                  </dl>
                </section>
              </div>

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
    </div>
  );
}
