"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";

import { AppShell } from "@/components/app-shell";
import { Modal } from "@/components/modal";
import { useWorkspace } from "@/hooks/use-workspace";
import { apiFetch } from "@/utils/api";
import { CURRENCIES, type Budget, formatDateTime } from "@/utils/types";

type BudgetsMessages = {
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
  signOutFailed: string;
  teamSelectorLabel: string;
  teamSelectFailed: string;
  roleAdmin: string;
  roleEmployee: string;
  roleReviewer: string;
  loading: string;
  sessionExpired: string;
  signIn: string;
  close: string;
  cancel: string;
  save: string;
  saving: string;
  open: string;
  budgetsTitle: string;
  budgetsSubtitleEmployee: string;
  budgetsSubtitleReviewer: string;
  requestBudget: string;
  budgetTitle: string;
  budgetPurpose: string;
  budgetAmount: string;
  expenseCurrency: string;
  budgetConsumed: string;
  budgetRemaining: string;
  statusColumn: string;
  total: string;
  actions: string;
  owner: string;
  decisionNote: string;
  decisionNotePlaceholder: string;
  decidedBy: string;
  approve: string;
  reject: string;
  filterAll: string;
  filterSubmitted: string;
  filterApproved: string;
  filterRejected: string;
  noBudgets: string;
  noBudgetsInQueue: string;
  budgetCreateFailed: string;
  budgetActionFailed: string;
  budgetStatusPending: string;
  budgetStatusApproved: string;
  budgetStatusRejected: string;
};

const BUDGET_STATUS_STYLES: Record<string, string> = {
  pending: "bg-amber-50 text-amber-700",
  approved: "bg-emerald-50 text-emerald-700",
  rejected: "bg-red-50 text-red-700",
};

const FILTERS = ["all", "pending", "approved", "rejected"] as const;
type Filter = (typeof FILTERS)[number];

function BudgetStatus({ status, messages }: { status: string; messages: BudgetsMessages }) {
  const label =
    status === "pending"
      ? messages.budgetStatusPending
      : status === "approved"
        ? messages.budgetStatusApproved
        : status === "rejected"
          ? messages.budgetStatusRejected
          : status;
  return (
    <span
      className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-full px-2.5 py-1 text-[11px] font-semibold ${
        BUDGET_STATUS_STYLES[status] ?? "bg-slate-100 text-slate-600"
      }`}
    >
      <span aria-hidden="true" className="h-1.5 w-1.5 rounded-full bg-current" />
      {label}
    </span>
  );
}

export function Budgets({
  locale,
  messages,
}: {
  locale: "en" | "fr";
  messages: BudgetsMessages;
}) {
  const workspace = useWorkspace(locale, messages);
  const { state, user, isReviewer } = workspace;
  const [budgets, setBudgets] = useState<Budget[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [refreshKey, setRefreshKey] = useState(0);
  const refresh = useCallback(() => setRefreshKey((value) => value + 1), []);
  const [formOpen, setFormOpen] = useState(false);
  const [title, setTitle] = useState("");
  const [purpose, setPurpose] = useState("");
  const [amount, setAmount] = useState("");
  const [currency, setCurrency] = useState("EUR");
  const [formError, setFormError] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);
  const [detail, setDetail] = useState<Budget | null>(null);
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [filter, setFilter] = useState<Filter>("all");
  const loadFailed = messages.budgetActionFailed;

  useEffect(() => {
    if (state !== "ready") {
      return;
    }
    let active = true;
    async function load() {
      try {
        const path = isReviewer ? "/admin/budgets" : "/budgets";
        const data = await apiFetch<Budget[]>(path);
        if (!active) return;
        setBudgets(data);
        setError(null);
      } catch {
        if (active) setError(loadFailed);
      } finally {
        if (active) setLoading(false);
      }
    }
    void load();
    return () => {
      active = false;
    };
  }, [state, isReviewer, loadFailed, refreshKey]);

  async function createBudget(event: FormEvent) {
    event.preventDefault();
    setCreating(true);
    setFormError(null);
    try {
      await apiFetch<Budget>("/budgets", {
        method: "POST",
        body: { title, purpose, amount, currency },
      });
      setFormOpen(false);
      setTitle("");
      setPurpose("");
      setAmount("");
      refresh();
    } catch {
      setFormError(messages.budgetCreateFailed);
    } finally {
      setCreating(false);
    }
  }

  async function decide(action: "approve" | "reject", budgetId: string) {
    setBusy(true);
    setError(null);
    try {
      const updated = await apiFetch<Budget>(`/admin/budgets/${budgetId}/${action}`, {
        method: "POST",
        body: { note },
      });
      setDetail(updated);
      setNote("");
      refresh();
    } catch {
      setError(messages.budgetActionFailed);
    } finally {
      setBusy(false);
    }
  }

  const visible = budgets.filter((budget) => filter === "all" || budget.status === filter);
  const filterLabel: Record<Filter, string> = {
    all: messages.filterAll,
    pending: messages.filterSubmitted,
    approved: messages.filterApproved,
    rejected: messages.filterRejected,
  };

  return (
    <AppShell
      activeNav="budgets"
      breadcrumb={messages.sidebarBudgets}
      locale={locale}
      messages={messages}
      onSelectTeam={workspace.selectTeam}
      onSignOut={workspace.signOut}
      selectingTeamId={workspace.selectingTeamId}
      signingOut={workspace.signingOut}
      teams={workspace.teams}
      user={user}
    >
      {state === "loading" ? <p className="text-sm text-slate-500">{messages.loading}</p> : null}

      {state === "expired" ? (
        <div className="space-y-4 rounded-2xl bg-white p-8 shadow-sm">
          <p>{messages.sessionExpired}</p>
          <a
            className="inline-block rounded-xl bg-[var(--primary)] px-5 py-3 font-semibold text-white"
            href={`/${locale}/sign-in`}
          >
            {messages.signIn}
          </a>
        </div>
      ) : null}

      {state === "ready" ? (
        <>
          <div className="flex flex-wrap items-end justify-between gap-4">
            <div>
              <h1 className="text-2xl font-bold tracking-[-0.02em] text-slate-900">
                {messages.budgetsTitle}
              </h1>
              <p className="mt-1 text-sm text-slate-500">
                {isReviewer ? messages.budgetsSubtitleReviewer : messages.budgetsSubtitleEmployee}
              </p>
            </div>
            {isReviewer ? null : (
              <button
                className="rounded-xl bg-[var(--primary)] px-4 py-2.5 text-sm font-bold text-white"
                onClick={() => {
                  setFormError(null);
                  setFormOpen(true);
                }}
                type="button"
              >
                + {messages.requestBudget}
              </button>
            )}
          </div>

          {isReviewer ? (
            <div className="flex flex-wrap gap-2">
              {FILTERS.map((key) => (
                <button
                  className={`rounded-full px-3.5 py-1.5 text-xs font-semibold transition ${
                    filter === key
                      ? "bg-[var(--primary)] text-white"
                      : "border border-slate-200 bg-white text-slate-600 hover:border-[var(--primary)]"
                  }`}
                  key={key}
                  onClick={() => setFilter(key)}
                  type="button"
                >
                  {filterLabel[key]}
                </button>
              ))}
            </div>
          ) : null}

          {error ? (
            <p aria-live="polite" className="text-sm font-semibold text-red-700">
              {error}
            </p>
          ) : null}

          <section className="overflow-hidden rounded-2xl border border-slate-200/70 bg-white shadow-sm">
            {loading ? (
              <p className="p-6 text-sm text-slate-500">{messages.loading}</p>
            ) : visible.length === 0 ? (
              <p className="p-6 text-sm text-slate-500">
                {isReviewer ? messages.noBudgetsInQueue : messages.noBudgets}
              </p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full min-w-[760px] text-left text-sm">
                  <thead className="border-b border-slate-200 bg-slate-50 text-[11px] uppercase tracking-wide text-slate-500">
                    <tr>
                      <th className="px-4 py-3 font-semibold">{messages.budgetTitle}</th>
                      {isReviewer ? (
                        <th className="px-4 py-3 font-semibold">{messages.owner}</th>
                      ) : null}
                      <th className="px-4 py-3 text-right font-semibold">{messages.budgetAmount}</th>
                      <th className="px-4 py-3 text-right font-semibold">
                        {messages.budgetConsumed}
                      </th>
                      <th className="px-4 py-3 text-right font-semibold">
                        {messages.budgetRemaining}
                      </th>
                      <th className="px-4 py-3 font-semibold">{messages.statusColumn}</th>
                      <th className="px-4 py-3 text-right font-semibold">{messages.actions}</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {visible.map((budget) => (
                      <tr key={budget.id}>
                        <td className="px-4 py-3">
                          <p className="font-semibold text-slate-800">{budget.title}</p>
                          {budget.purpose ? (
                            <p className="mt-0.5 max-w-xs truncate text-xs text-slate-400">
                              {budget.purpose}
                            </p>
                          ) : null}
                        </td>
                        {isReviewer ? (
                          <td className="px-4 py-3 text-slate-600">{budget.ownerEmail ?? "—"}</td>
                        ) : null}
                        <td className="px-4 py-3 text-right font-semibold text-slate-800">
                          {budget.amount} {budget.currency}
                        </td>
                        <td className="px-4 py-3 text-right text-slate-600">
                          {budget.consumed} {budget.currency}
                        </td>
                        <td className="px-4 py-3 text-right text-slate-600">
                          {budget.remaining} {budget.currency}
                        </td>
                        <td className="px-4 py-3">
                          <BudgetStatus messages={messages} status={budget.status} />
                        </td>
                        <td className="px-4 py-3 text-right">
                          <button
                            className="rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-semibold text-slate-600 transition hover:border-[var(--primary)] hover:text-[var(--primary)]"
                            onClick={() => {
                              setNote("");
                              setDetail(budget);
                            }}
                            type="button"
                          >
                            {messages.open}
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>

          {formOpen ? (
            <Modal
              closeLabel={messages.close}
              onClose={() => setFormOpen(false)}
              title={messages.requestBudget}
            >
              <form className="space-y-3" onSubmit={createBudget}>
                <label className="block text-xs font-semibold text-slate-600">
                  {messages.budgetTitle}
                  <input
                    className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm font-normal text-slate-800"
                    maxLength={120}
                    onChange={(event) => setTitle(event.target.value)}
                    required
                    value={title}
                  />
                </label>
                <label className="block text-xs font-semibold text-slate-600">
                  {messages.budgetPurpose}
                  <textarea
                    className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm font-normal text-slate-800"
                    maxLength={1000}
                    onChange={(event) => setPurpose(event.target.value)}
                    rows={2}
                    value={purpose}
                  />
                </label>
                <div className="grid grid-cols-[1fr_120px] gap-3">
                  <label className="block text-xs font-semibold text-slate-600">
                    {messages.budgetAmount}
                    <input
                      className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm font-normal text-slate-800"
                      inputMode="decimal"
                      onChange={(event) => setAmount(event.target.value)}
                      placeholder="0.00"
                      required
                      value={amount}
                    />
                  </label>
                  <label className="block text-xs font-semibold text-slate-600">
                    {messages.expenseCurrency}
                    <select
                      className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-normal text-slate-800"
                      onChange={(event) => setCurrency(event.target.value)}
                      value={currency}
                    >
                      {CURRENCIES.map((code) => (
                        <option key={code} value={code}>
                          {code}
                        </option>
                      ))}
                    </select>
                  </label>
                </div>
                {formError ? (
                  <p aria-live="polite" className="text-sm font-semibold text-red-700">
                    {formError}
                  </p>
                ) : null}
                <div className="flex justify-end gap-2 pt-1">
                  <button
                    className="rounded-lg border border-slate-300 px-3 py-2 text-xs font-semibold text-slate-600"
                    onClick={() => setFormOpen(false)}
                    type="button"
                  >
                    {messages.cancel}
                  </button>
                  <button
                    className="rounded-lg bg-[var(--primary)] px-4 py-2 text-xs font-bold text-white disabled:opacity-60"
                    disabled={creating}
                    type="submit"
                  >
                    {creating ? messages.saving : messages.save}
                  </button>
                </div>
              </form>
            </Modal>
          ) : null}

          {detail ? (
            <Modal
              closeLabel={messages.close}
              onClose={() => setDetail(null)}
              title={detail.title}
            >
              <div className="space-y-3 text-sm text-slate-600">
                <div className="flex flex-wrap items-center gap-3">
                  <BudgetStatus messages={messages} status={detail.status} />
                  {detail.ownerEmail ? <span>{detail.ownerEmail}</span> : null}
                  <span className="font-semibold text-slate-800">
                    {detail.amount} {detail.currency}
                  </span>
                  <span>
                    {messages.budgetConsumed} : {detail.consumed} {detail.currency}
                  </span>
                  <span>
                    {messages.budgetRemaining} : {detail.remaining} {detail.currency}
                  </span>
                </div>
                {detail.purpose ? <p className="text-xs text-slate-500">{detail.purpose}</p> : null}

                {isReviewer && detail.status === "pending" ? (
                  <>
                    <label className="block text-xs font-semibold text-slate-600">
                      {messages.decisionNote}
                      <textarea
                        className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm font-normal text-slate-800"
                        maxLength={1000}
                        onChange={(event) => setNote(event.target.value)}
                        placeholder={messages.decisionNotePlaceholder}
                        rows={2}
                        value={note}
                      />
                    </label>
                    <div className="flex justify-end gap-2">
                      <button
                        className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-xs font-semibold text-red-600 disabled:opacity-60"
                        disabled={busy}
                        onClick={() => decide("reject", detail.id)}
                        type="button"
                      >
                        {messages.reject}
                      </button>
                      <button
                        className="rounded-lg bg-[var(--primary)] px-4 py-2 text-xs font-bold text-white disabled:opacity-60"
                        disabled={busy}
                        onClick={() => decide("approve", detail.id)}
                        type="button"
                      >
                        {messages.approve}
                      </button>
                    </div>
                  </>
                ) : null}

                {detail.status !== "pending" ? (
                  <div className="rounded-lg bg-slate-50 px-3 py-2 text-xs text-slate-600">
                    {detail.decidedByEmail ? (
                      <p>
                        <span className="font-semibold">{messages.decidedBy} : </span>
                        {detail.decidedByEmail}
                        {detail.decidedAt
                          ? ` · ${formatDateTime(detail.decidedAt, locale)}`
                          : ""}
                      </p>
                    ) : null}
                    {detail.decisionNote ? (
                      <p className="mt-1">
                        <span className="font-semibold">{messages.decisionNote} : </span>
                        {detail.decisionNote}
                      </p>
                    ) : !detail.decidedByEmail ? (
                      <p className="italic text-slate-400">{messages.decisionNotePlaceholder}</p>
                    ) : null}
                  </div>
                ) : null}
              </div>
            </Modal>
          ) : null}
        </>
      ) : null}
    </AppShell>
  );
}
