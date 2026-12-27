"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { AppShell } from "@/components/app-shell";
import { StatusBadge, type StatusMessages } from "@/components/status-badge";
import { useWorkspace } from "@/hooks/use-workspace";
import { apiFetch } from "@/utils/api";
import { type Expense, type ReportSummary, formatDate } from "@/utils/types";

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

type DashboardMessages = StatusMessages & {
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
  sidebarReports: string;
  sidebarBudgets: string;
  sidebarReimbursements: string;
  sidebarSettings: string;
  breadcrumbRoot: string;
  statusSelfHosted: string;
  teamSelectorLabel: string;
  teamSelectFailed: string;
  roleAdmin: string;
  roleEmployee: string;
  roleReviewer: string;
  statReportsToReview: string;
  statMembers: string;
  statActive: string;
  statTeams: string;
  statTeamCount: string;
  statPendingExpenses: string;
  statPendingCount: string;
  statNoPending: string;
  pendingApprovalLabel: string;
  dashboardMyExpenses: string;
  dashboardNoExpenses: string;
  estimatedReimbursement: string;
  viewAll: string;
  expenseTitle: string;
  expenseDate: string;
  statusColumn: string;
  total: string;
};

const PENDING_STATUSES = new Set(["draft", "submitted", "approved"]);

function estimatedTotals(expenses: Expense[]): string {
  const cents = new Map<string, number>();
  for (const expense of expenses) {
    if (!PENDING_STATUSES.has(expense.status)) {
      continue;
    }
    const value = Math.round(Number(expense.amount) * 100);
    cents.set(expense.currency, (cents.get(expense.currency) ?? 0) + value);
  }
  if (cents.size === 0) {
    return "0.00 EUR";
  }
  return [...cents.entries()]
    .map(([currency, value]) => `${(value / 100).toFixed(2)} ${currency}`)
    .join(" · ");
}

export function Dashboard({
  locale,
  messages,
}: {
  locale: "en" | "fr";
  messages: DashboardMessages;
}) {
  const workspace = useWorkspace(locale, messages);
  const { state, user, organization, isAdmin, isReviewer, isEmployee } = workspace;
  const [users, setUsers] = useState<AdminUser[]>([]);
  const [teams, setTeams] = useState<Team[]>([]);
  const [expenses, setExpenses] = useState<Expense[]>([]);
  const [reportsToReview, setReportsToReview] = useState(0);

  useEffect(() => {
    if (state !== "ready") {
      return;
    }
    let active = true;

    async function load() {
      try {
        if (isEmployee) {
          const expensesData = await apiFetch<Expense[]>("/expenses");
          if (active) setExpenses(expensesData);
        }
        if (isAdmin) {
          const [usersData, teamsData] = await Promise.all([
            apiFetch<AdminUser[]>("/admin/users"),
            apiFetch<Team[]>("/admin/teams"),
          ]);
          if (!active) return;
          setUsers(usersData);
          setTeams(teamsData);
        }
        if (isReviewer) {
          const queue = await apiFetch<ReportSummary[]>("/admin/reports?status=submitted");
          if (active) setReportsToReview(queue.length);
        }
      } catch {
        // Stats and recent expenses stay empty when the workspace call fails.
      }
    }

    void load();
    return () => {
      active = false;
    };
  }, [state, isAdmin, isReviewer, isEmployee]);

  const activeMembers = users.filter((member) => member.active).length;
  const pendingMembers = users.filter((member) => !member.active).length;
  const recentExpenses = expenses.slice(0, 5);

  return (
    <AppShell
      activeNav="dashboard"
      breadcrumb={messages.dashboard}
      locale={locale}
      messages={messages}
      onSelectTeam={workspace.selectTeam}
      onSignOut={workspace.signOut}
      selectingTeamId={workspace.selectingTeamId}
      signingOut={workspace.signingOut}
      teams={workspace.teams}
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

          {isReviewer || isAdmin ? (
            <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
              <Link
                className="rounded-2xl border border-slate-200/70 bg-white p-5 shadow-sm transition hover:border-[var(--primary)]/40"
                href={`/${locale}/reimbursements`}
              >
                <p className="text-xs font-medium text-slate-500">{messages.statReportsToReview}</p>
                <p className="mt-2 text-2xl font-bold text-slate-900">
                  {reportsToReview}{" "}
                  <span className="text-sm font-medium text-slate-500">{messages.statPendingCount}</span>
                </p>
                <p className="mt-1 text-[11px] text-slate-400">
                  {messages.sidebarReimbursements} {"›"}
                </p>
              </Link>
              {isAdmin ? (
                <>
                  <div className="rounded-2xl border border-slate-200/70 bg-white p-5 shadow-sm">
                    <p className="text-xs font-medium text-slate-500">{messages.statMembers}</p>
                    <p className="mt-2 text-2xl font-bold text-slate-900">
                      {activeMembers}{" "}
                      <span className="text-sm font-medium text-slate-500">
                        {messages.statActive}
                      </span>
                    </p>
                  </div>
                  <Link
                    className="rounded-2xl border border-slate-200/70 bg-white p-5 shadow-sm transition hover:border-[var(--primary)]/40"
                    href={`/${locale}/settings`}
                  >
                    <p className="text-xs font-medium text-slate-500">{messages.statTeams}</p>
                    <p className="mt-2 text-2xl font-bold text-slate-900">
                      {teams.length}{" "}
                      <span className="text-sm font-medium text-slate-500">
                        {messages.statTeamCount}
                      </span>
                    </p>
                    <p className="mt-1 text-[11px] text-slate-400">
                      {messages.sidebarSettings} {"›"}
                    </p>
                  </Link>
                  <Link
                    className="rounded-2xl border border-slate-200/70 bg-white p-5 shadow-sm transition hover:border-[var(--primary)]/40"
                    href={`/${locale}/settings`}
                  >
                    <p className="text-xs font-medium text-slate-500">
                      {messages.statPendingExpenses}
                    </p>
                    <p className="mt-2 text-2xl font-bold text-slate-900">
                      {pendingMembers}{" "}
                      <span className="text-sm font-medium text-slate-500">
                        {messages.statPendingCount}
                      </span>
                    </p>
                    <p className="mt-1 text-[11px] text-slate-400">
                      {pendingMembers === 0 ? messages.statNoPending : messages.pendingApprovalLabel}
                    </p>
                  </Link>
                </>
              ) : null}
            </div>
          ) : null}

          {isEmployee ? (
          <div className="grid gap-4 lg:grid-cols-[300px_1fr]">
            <div className="rounded-2xl border border-slate-200/70 bg-white p-5 shadow-sm">
              <p className="text-xs font-medium text-slate-500">
                {messages.estimatedReimbursement}
              </p>
              <p className="mt-3 text-2xl font-bold tracking-[-0.02em] text-slate-900">
                {estimatedTotals(expenses)}
              </p>
              <Link
                className="mt-4 inline-flex items-center gap-1 text-xs font-semibold text-[var(--primary)] hover:underline"
                href={`/${locale}/reports`}
              >
                {messages.sidebarReports} {"→"}
              </Link>
            </div>

            <section className="overflow-hidden rounded-2xl border border-slate-200/70 bg-white shadow-sm">
              <div className="flex items-center justify-between gap-3 px-5 py-4">
                <h2 className="text-sm font-bold text-slate-900">{messages.dashboardMyExpenses}</h2>
                <Link
                  className="text-xs font-semibold text-[var(--primary)] hover:underline"
                  href={`/${locale}/expenses`}
                >
                  {messages.viewAll} {"→"}
                </Link>
              </div>
              {recentExpenses.length === 0 ? (
                <p className="px-5 pb-5 text-sm text-slate-500">{messages.dashboardNoExpenses}</p>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full min-w-[480px] text-left text-sm">
                    <thead className="border-y border-slate-100 bg-slate-50 text-[11px] uppercase tracking-wide text-slate-500">
                      <tr>
                        <th className="px-5 py-2.5 font-semibold">{messages.expenseTitle}</th>
                        <th className="px-5 py-2.5 font-semibold">{messages.expenseDate}</th>
                        <th className="px-5 py-2.5 text-right font-semibold">{messages.total}</th>
                        <th className="px-5 py-2.5 font-semibold">{messages.statusColumn}</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {recentExpenses.map((expense) => (
                        <tr key={expense.id}>
                          <td className="px-5 py-2.5 font-medium text-slate-800">
                            {expense.title}
                          </td>
                          <td className="px-5 py-2.5 text-slate-600">{formatDate(expense.date)}</td>
                          <td className="px-5 py-2.5 text-right font-semibold text-slate-800">
                            {expense.amount} {expense.currency}
                          </td>
                          <td className="px-5 py-2.5">
                            <StatusBadge messages={messages} status={expense.status} />
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>
          </div>
          ) : null}

          {workspace.actionError ? (
            <p aria-live="polite" className="text-sm font-semibold text-red-700">
              {workspace.actionError}
            </p>
          ) : null}
          {workspace.logoutError ? (
            <p aria-live="polite" className="text-sm font-semibold text-red-700">
              {workspace.logoutError}
            </p>
          ) : null}
        </>
      ) : null}
    </AppShell>
  );
}
