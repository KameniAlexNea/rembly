"use client";

import Link from "next/link";
import { ReactNode } from "react";

import { LocaleSwitch } from "@/components/locale-switch";

export type ShellUser = {
  email: string;
  roles: string[];
};

export type ShellMessages = {
  dashboard: string;
  sidebarDashboard: string;
  sidebarExpenses: string;
  sidebarReports: string;
  sidebarBudgets: string;
  sidebarReimbursements: string;
  sidebarSettings: string;
  breadcrumbRoot: string;
  statusSelfHosted: string;
  signOut: string;
  teamSelectorLabel: string;
  roleAdmin: string;
  roleEmployee: string;
  roleReviewer: string;
};

export type ShellTeam = {
  id: string;
  name: string;
  selected: boolean;
};

export type NavKey =
  | "dashboard"
  | "expenses"
  | "reports"
  | "budgets"
  | "reimbursements"
  | "settings";

function roleLabel(role: string, messages: ShellMessages) {
  switch (role) {
    case "admin":
      return messages.roleAdmin;
    case "employee":
      return messages.roleEmployee;
    case "reviewer":
      return messages.roleReviewer;
    default:
      return role.charAt(0).toUpperCase() + role.slice(1);
  }
}

function initials(email: string) {
  const local = email.split("@")[0] ?? email;
  const parts = local.split(/[._-]/).filter(Boolean);
  return ((parts[0]?.[0] ?? local[0] ?? "?") + (parts[1]?.[0] ?? "")).toUpperCase();
}

export function AppShell({
  locale,
  messages,
  user,
  activeNav,
  breadcrumb,
  signingOut,
  onSignOut,
  teams,
  selectingTeamId,
  onSelectTeam,
  children,
}: {
  locale: "en" | "fr";
  messages: ShellMessages;
  user: ShellUser | null;
  activeNav: NavKey;
  breadcrumb: string;
  signingOut: boolean;
  onSignOut: () => void;
  teams?: ShellTeam[];
  selectingTeamId?: string | null;
  onSelectTeam?: (teamId: string) => void;
  children: ReactNode;
}) {
  const roles = user?.roles ?? [];
  const isAdmin = roles.includes("admin");
  const isReviewer = isAdmin || roles.includes("reviewer");
  const isEmployee = roles.includes("employee");
  const navItems: Array<{ label: string; href?: string; active: boolean }> = [
    {
      label: messages.sidebarDashboard,
      href: `/${locale}/dashboard`,
      active: activeNav === "dashboard",
    },
    ...(isEmployee
      ? [
          {
            label: messages.sidebarExpenses,
            href: `/${locale}/expenses`,
            active: activeNav === "expenses",
          },
          {
            label: messages.sidebarReports,
            href: `/${locale}/reports`,
            active: activeNav === "reports",
          },
        ]
      : []),
    ...(isReviewer || isEmployee
      ? [
          {
            label: messages.sidebarBudgets,
            href: `/${locale}/budgets`,
            active: activeNav === "budgets",
          },
          {
            label: messages.sidebarReimbursements,
            href: `/${locale}/reimbursements`,
            active: activeNav === "reimbursements",
          },
        ]
      : []),
    ...(isAdmin
      ? [
          {
            label: messages.sidebarSettings,
            href: `/${locale}/settings`,
            active: activeNav === "settings",
          },
        ]
      : []),
  ];

  return (
    <div className="flex min-h-screen bg-[#eef3f0] text-slate-900">
      <aside className="hidden w-64 shrink-0 flex-col justify-between bg-[var(--dark)] px-4 py-6 text-white lg:flex">
        <div>
          <Link
            className="flex items-center gap-2 px-3 text-xl font-bold tracking-tight"
            href={`/${locale}/dashboard`}
          >
            <span className="grid h-8 w-8 place-items-center rounded-lg bg-white/10">
              <svg aria-hidden="true" className="h-4 w-4" viewBox="0 0 32 32">
                <path d="M5 22c0-9 6-15 21-16-1 13-7 20-16 20-2 0-4-.4-5-1Z" fill="var(--accent)" />
                <path d="M7 26 21 12" stroke="var(--dark)" strokeLinecap="round" strokeWidth="2" />
              </svg>
            </span>
            rembly
          </Link>
          <nav className="mt-8 space-y-1" aria-label={messages.dashboard}>
            {navItems.map((item) => {
              const className = `flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium ${
                item.active ? "bg-white/10 text-white" : "text-white/50"
              }`;
              const dot = (
                <span
                  aria-hidden="true"
                  className={`h-1.5 w-1.5 rounded-full ${item.active ? "bg-[var(--accent)]" : "bg-white/25"}`}
                />
              );
              return item.href ? (
                <Link className={className} href={item.href} key={item.label}>
                  {dot}
                  {item.label}
                </Link>
              ) : (
                <span className={className} key={item.label}>
                  {dot}
                  {item.label}
                </span>
              );
            })}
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
                    <span
                      className="rounded-full bg-white/10 px-1.5 py-0.5 text-[9px] font-semibold uppercase"
                      key={role}
                    >
                      {roleLabel(role, messages)}
                    </span>
                  ))}
                </div>
              </div>
            </div>
            <button
              className="mt-3 flex w-full items-center justify-center gap-1.5 rounded-lg border border-white/15 px-3 py-2 text-xs font-semibold text-white/80 transition hover:bg-white/10 disabled:opacity-60"
              disabled={signingOut}
              onClick={onSignOut}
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
            <span className="font-semibold text-slate-800">{breadcrumb}</span>
          </p>
          <div className="flex items-center gap-3">
            {teams && teams.length > 0 && onSelectTeam ? (
              <select
                aria-label={messages.teamSelectorLabel}
                className="rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-semibold text-slate-700"
                disabled={selectingTeamId != null}
                onChange={(event) => onSelectTeam(event.target.value)}
                value={teams.find((team) => team.selected)?.id ?? ""}
              >
                <option disabled value="">
                  {messages.teamSelectorLabel}
                </option>
                {teams.map((team) => (
                  <option key={team.id} value={team.id}>
                    {team.name}
                  </option>
                ))}
              </select>
            ) : null}
            <LocaleSwitch locale={locale} path={activeNav} />
            <span className="hidden rounded-full border border-[#bfe3cd] bg-[#e8f6ee] px-2.5 py-1 text-[10px] font-semibold text-[var(--primary)] md:inline">
              {messages.statusSelfHosted}
            </span>
            <button
              className="rounded-lg bg-[var(--primary)] px-3.5 py-2 text-xs font-bold text-white disabled:opacity-60 lg:hidden"
              disabled={signingOut}
              onClick={onSignOut}
              type="button"
            >
              {messages.signOut}
            </button>
          </div>
        </header>

        <main className="mx-auto flex w-full max-w-7xl flex-col gap-6 px-5 py-6 sm:px-8">
          {children}
        </main>
      </div>
    </div>
  );
}
