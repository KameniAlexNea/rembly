"use client";

import { useRouter } from "next/navigation";
import { FormEvent, useCallback, useEffect, useState } from "react";

import { AppShell } from "@/components/app-shell";
import { Modal } from "@/components/modal";
import { ReportHistory } from "@/components/report-history";
import { StatusBadge, type StatusMessages } from "@/components/status-badge";
import { useWorkspace } from "@/hooks/use-workspace";
import { apiFetch, apiFetchBlob } from "@/utils/api";
import {
  type Expense,
  type ReportDetail,
  type ReportSummary,
  formatDate,
  formatDateTime,
  formatPeriod,
} from "@/utils/types";

type ReportsMessages = StatusMessages & {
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
  reportsTitle: string;
  reportsSubtitle: string;
  createReport: string;
  reportTitle: string;
  reportPeriod: string;
  periodFrom: string;
  periodTo: string;
  reportExpenses: string;
  statusColumn: string;
  total: string;
  actions: string;
  open: string;
  close: string;
  cancel: string;
  save: string;
  saving: string;
  noReports: string;
  noReportExpenses: string;
  reportLoadFailed: string;
  reportCreateFailed: string;
  reportDetail: string;
  expenseTitle: string;
  expenseCategory: string;
  expenseDate: string;
  attachExpense: string;
  attach: string;
  detach: string;
  submitReport: string;
  submitting: string;
  reportSubmitFailed: string;
  reportActionFailed: string;
  noAttachableExpenses: string;
  decisionNote: string;
  reportDescription: string;
  reportDescriptionPlaceholder: string;
  reportSearchPlaceholder: string;
  reportExport: string;
  reportExportFailed: string;
  noMatchingReports: string;
  reportHistory: string;
  eventCreated: string;
  eventSubmitted: string;
  eventApproved: string;
  eventRejected: string;
  eventReimbursed: string;
  validatorLabel: string;
  decidedBy: string;
  filterAll: string;
  filterDraft: string;
  filterSubmitted: string;
  filterApproved: string;
  filterRejected: string;
  filterReimbursed: string;
};

const REPORT_FILTERS = ["all", "draft", "submitted", "approved", "rejected", "reimbursed"] as const;
type ReportFilter = (typeof REPORT_FILTERS)[number];

export function Reports({
  locale,
  messages,
}: {
  locale: "en" | "fr";
  messages: ReportsMessages;
}) {
  const workspace = useWorkspace(locale, messages);
  const { state, user, isEmployee } = workspace;
  const router = useRouter();
  const [reports, setReports] = useState<ReportSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [detail, setDetail] = useState<ReportDetail | null>(null);
  const [attachable, setAttachable] = useState<Expense[]>([]);
  const [selectedExpenseId, setSelectedExpenseId] = useState("");
  const [createOpen, setCreateOpen] = useState(false);
  const [createTitle, setCreateTitle] = useState("");
  const [createDescription, setCreateDescription] = useState("");
  const [createStart, setCreateStart] = useState("");
  const [createEnd, setCreateEnd] = useState("");
  const [createError, setCreateError] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState<ReportFilter>("all");
  const [exporting, setExporting] = useState(false);

  const [refreshKey, setRefreshKey] = useState(0);
  const refresh = useCallback(() => setRefreshKey((value) => value + 1), []);
  const loadFailed = messages.reportLoadFailed;

  const actionFailed = messages.reportActionFailed;
  const openDetail = useCallback(
    async (reportId: string) => {
      try {
        const report = await apiFetch<ReportDetail>(`/reports/${reportId}`);
        setDetail(report);
        setSelectedExpenseId("");
        if (report.status === "draft") {
          const ownExpenses = await apiFetch<Expense[]>("/expenses");
          setAttachable(ownExpenses.filter((expense) => expense.status === "draft" && !expense.reportId));
        } else {
          setAttachable([]);
        }
      } catch {
        setError(actionFailed);
      }
    },
    [actionFailed],
  );

  useEffect(() => {
    if (state === "ready" && user && !isEmployee) {
      router.replace(`/${locale}/dashboard`);
    }
  }, [state, user, isEmployee, locale, router]);

  useEffect(() => {
    if (state !== "ready" || !isEmployee) {
      return;
    }
    let active = true;
    async function load() {
      try {
        const data = await apiFetch<ReportSummary[]>("/reports");
        if (!active) return;
        setReports(data);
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
  }, [state, isEmployee, loadFailed, refreshKey]);

  async function createReport(event: FormEvent) {
    event.preventDefault();
    setCreating(true);
    setCreateError(null);
    try {
      const created = await apiFetch<ReportDetail>("/reports", {
        method: "POST",
        body: {
          title: createTitle,
          description: createDescription,
          periodStart: createStart || null,
          periodEnd: createEnd || null,
        },
      });
      setCreateOpen(false);
      setCreateTitle("");
      setCreateDescription("");
      setCreateStart("");
      setCreateEnd("");
      refresh();
      await openDetail(created.id);
    } catch {
      setCreateError(messages.reportCreateFailed);
    } finally {
      setCreating(false);
    }
  }

  async function attachExpense() {
    if (!detail || !selectedExpenseId) {
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const updated = await apiFetch<ReportDetail>(
        `/reports/${detail.id}/expenses/${selectedExpenseId}`,
        { method: "POST" },
      );
      setDetail(updated);
      setSelectedExpenseId("");
      const ownExpenses = await apiFetch<Expense[]>("/expenses");
      setAttachable(
        ownExpenses.filter((expense) => expense.status === "draft" && !expense.reportId),
      );
      refresh();
    } catch {
      setError(messages.reportActionFailed);
    } finally {
      setBusy(false);
    }
  }

  async function detachExpense(expenseId: string) {
    if (!detail) {
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const updated = await apiFetch<ReportDetail>(
        `/reports/${detail.id}/expenses/${expenseId}`,
        { method: "DELETE" },
      );
      setDetail(updated);
      const ownExpenses = await apiFetch<Expense[]>("/expenses");
      setAttachable(
        ownExpenses.filter((expense) => expense.status === "draft" && !expense.reportId),
      );
      refresh();
    } catch {
      setError(messages.reportActionFailed);
    } finally {
      setBusy(false);
    }
  }

  async function submitReport() {
    if (!detail) {
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const updated = await apiFetch<ReportDetail>(`/reports/${detail.id}/submit`, {
        method: "POST",
      });
      setDetail(updated);
      setAttachable([]);
      refresh();
    } catch {
      setError(messages.reportSubmitFailed);
    } finally {
      setBusy(false);
    }
  }

  async function exportReports() {
    setExporting(true);
    setError(null);
    try {
      const blob = await apiFetchBlob("/reports/export");
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = "rembly-reports.csv";
      link.click();
      URL.revokeObjectURL(url);
    } catch {
      setError(messages.reportExportFailed);
    } finally {
      setExporting(false);
    }
  }

  const query = search.trim().toLocaleLowerCase();
  const visibleReports = reports.filter((report) => {
    const matchesStatus = statusFilter === "all" || report.status === statusFilter;
    const matchesSearch =
      query.length === 0 ||
      report.title.toLocaleLowerCase().includes(query) ||
      report.description.toLocaleLowerCase().includes(query);
    return matchesStatus && matchesSearch;
  });
  const filterLabel: Record<ReportFilter, string> = {
    all: messages.filterAll,
    draft: messages.filterDraft,
    submitted: messages.filterSubmitted,
    approved: messages.filterApproved,
    rejected: messages.filterRejected,
    reimbursed: messages.filterReimbursed,
  };
  const isDetailDraft = detail?.status === "draft";

  return (
    <AppShell
      activeNav="reports"
      breadcrumb={messages.sidebarReports}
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

      {state === "ready" && isEmployee ? (
        <>
          <div className="flex flex-wrap items-end justify-between gap-4">
            <div>
              <h1 className="text-2xl font-bold tracking-[-0.02em] text-slate-900">
                {messages.reportsTitle}
              </h1>
              <p className="mt-1 text-sm text-slate-500">{messages.reportsSubtitle}</p>
            </div>
            <button
              className="rounded-xl bg-[var(--primary)] px-4 py-2.5 text-sm font-bold text-white"
              onClick={() => {
                setCreateError(null);
                setCreateOpen(true);
              }}
              type="button"
            >
              + {messages.createReport}
            </button>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap gap-2">
              {REPORT_FILTERS.map((key) => (
                <button
                  className={`rounded-full px-3.5 py-1.5 text-xs font-semibold transition ${
                    statusFilter === key
                      ? "bg-[var(--primary)] text-white"
                      : "border border-slate-200 bg-white text-slate-600 hover:border-[var(--primary)]"
                  }`}
                  key={key}
                  onClick={() => setStatusFilter(key)}
                  type="button"
                >
                  {filterLabel[key]}
                </button>
              ))}
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <input
                aria-label={messages.reportSearchPlaceholder}
                className="w-56 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                onChange={(event) => setSearch(event.target.value)}
                placeholder={messages.reportSearchPlaceholder}
                type="search"
                value={search}
              />
              <button
                className="rounded-lg border border-slate-200 px-3 py-2 text-xs font-semibold text-slate-600 transition hover:border-[var(--primary)] hover:text-[var(--primary)] disabled:opacity-60"
                disabled={exporting || reports.length === 0}
                onClick={exportReports}
                type="button"
              >
                {messages.reportExport}
              </button>
            </div>
          </div>

          {error ? (
            <p aria-live="polite" className="text-sm font-semibold text-red-700">
              {error}
            </p>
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

          <section className="overflow-hidden rounded-2xl border border-slate-200/70 bg-white shadow-sm">
            {loading ? (
              <p className="p-6 text-sm text-slate-500">{messages.loading}</p>
            ) : reports.length === 0 ? (
              <p className="p-6 text-sm text-slate-500">{messages.noReports}</p>
            ) : visibleReports.length === 0 ? (
              <p className="p-6 text-sm text-slate-500">{messages.noMatchingReports}</p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full min-w-[720px] text-left text-sm">
                  <thead className="border-b border-slate-200 bg-slate-50 text-[11px] uppercase tracking-wide text-slate-500">
                    <tr>
                      <th className="px-4 py-3 font-semibold">{messages.reportTitle}</th>
                      <th className="px-4 py-3 font-semibold">{messages.reportPeriod}</th>
                      <th className="px-4 py-3 text-right font-semibold">{messages.total}</th>
                      <th className="px-4 py-3 text-right font-semibold">{messages.reportExpenses}</th>
                      <th className="px-4 py-3 font-semibold">{messages.statusColumn}</th>
                      <th className="px-4 py-3 text-right font-semibold">{messages.actions}</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {visibleReports.map((report) => (
                      <tr key={report.id}>
                        <td className="px-4 py-3 font-semibold text-slate-800">{report.title}</td>
                        <td className="px-4 py-3 text-slate-600">
                          {formatPeriod(report.periodStart, report.periodEnd)}
                        </td>
                        <td className="px-4 py-3 text-right font-semibold text-slate-800">
                          {report.total} EUR
                        </td>
                        <td className="px-4 py-3 text-right text-slate-600">{report.expenseCount}</td>
                        <td className="px-4 py-3">
                          <StatusBadge messages={messages} status={report.status} />
                        </td>
                        <td className="px-4 py-3 text-right">
                          <button
                            className="rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-semibold text-slate-600 transition hover:border-[var(--primary)] hover:text-[var(--primary)]"
                            onClick={() => openDetail(report.id)}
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

          {createOpen ? (
            <Modal
              closeLabel={messages.close}
              onClose={() => setCreateOpen(false)}
              title={messages.createReport}
            >
              <form className="space-y-3" onSubmit={createReport}>
                <label className="block text-xs font-semibold text-slate-600">
                  {messages.reportTitle}
                  <input
                    className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm font-normal text-slate-800"
                    maxLength={120}
                    onChange={(event) => setCreateTitle(event.target.value)}
                    required
                    value={createTitle}
                  />
                </label>
                <label className="block text-xs font-semibold text-slate-600">
                  {messages.reportDescription}
                  <textarea
                    className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm font-normal text-slate-800"
                    maxLength={1000}
                    onChange={(event) => setCreateDescription(event.target.value)}
                    placeholder={messages.reportDescriptionPlaceholder}
                    rows={2}
                    value={createDescription}
                  />
                </label>
                <div className="grid grid-cols-2 gap-3">
                  <label className="block text-xs font-semibold text-slate-600">
                    {messages.periodFrom}
                    <input
                      className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm font-normal text-slate-800"
                      onChange={(event) => setCreateStart(event.target.value)}
                      type="date"
                      value={createStart}
                    />
                  </label>
                  <label className="block text-xs font-semibold text-slate-600">
                    {messages.periodTo}
                    <input
                      className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm font-normal text-slate-800"
                      onChange={(event) => setCreateEnd(event.target.value)}
                      type="date"
                      value={createEnd}
                    />
                  </label>
                </div>
                {createError ? (
                  <p aria-live="polite" className="text-sm font-semibold text-red-700">
                    {createError}
                  </p>
                ) : null}
                <div className="flex justify-end gap-2 pt-1">
                  <button
                    className="rounded-lg border border-slate-300 px-3 py-2 text-xs font-semibold text-slate-600"
                    onClick={() => setCreateOpen(false)}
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
              size="lg"
              title={detail.title}
            >
              <div className="flex flex-wrap items-center gap-3 text-sm text-slate-600">
                <StatusBadge messages={messages} status={detail.status} />
                <span>
                  {messages.reportPeriod} : {formatPeriod(detail.periodStart, detail.periodEnd)}
                </span>
                <span className="font-semibold text-slate-800">
                  {detail.total} EUR · {messages.reportExpenses} : {detail.expenseCount}
                </span>
              </div>

              {detail.description ? (
                <p className="mt-3 text-sm text-slate-600">{detail.description}</p>
              ) : null}

              {detail.validatorEmail ? (
                <p className="mt-2 text-xs text-slate-500">
                  <span className="font-semibold">{messages.validatorLabel} : </span>
                  {detail.validatorEmail}
                </p>
              ) : null}

              {detail.decidedByEmail || detail.decisionNote ? (
                <div className="mt-3 rounded-lg bg-slate-50 px-3 py-2 text-xs text-slate-600">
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
                  ) : null}
                </div>
              ) : null}

              {detail.expenses.length === 0 ? (
                <p className="mt-4 text-sm text-slate-500">{messages.noReportExpenses}</p>
              ) : (
                <div className="mt-4 overflow-x-auto rounded-xl border border-slate-200">
                  <table className="w-full text-left text-sm">
                    <thead className="border-b border-slate-200 bg-slate-50 text-[11px] uppercase tracking-wide text-slate-500">
                      <tr>
                        <th className="px-3 py-2 font-semibold">{messages.expenseTitle}</th>
                        <th className="px-3 py-2 font-semibold">{messages.expenseCategory}</th>
                        <th className="px-3 py-2 font-semibold">{messages.expenseDate}</th>
                        <th className="px-3 py-2 text-right font-semibold">{messages.total}</th>
                        <th className="px-3 py-2" />
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {detail.expenses.map((expense) => (
                        <tr key={expense.id}>
                          <td className="px-3 py-2 font-medium text-slate-800">{expense.title}</td>
                          <td className="px-3 py-2 text-slate-600">{expense.categoryName}</td>
                          <td className="px-3 py-2 text-slate-600">{formatDate(expense.date)}</td>
                          <td className="px-3 py-2 text-right font-semibold text-slate-800">
                            {expense.amount} {expense.currency}
                          </td>
                          <td className="px-3 py-2 text-right">
                            {isDetailDraft ? (
                              <button
                                className="rounded-lg border border-slate-200 px-2 py-1 text-[11px] font-semibold text-slate-600 transition hover:border-red-300 hover:text-red-600 disabled:opacity-60"
                                disabled={busy}
                                onClick={() => detachExpense(expense.id)}
                                type="button"
                              >
                                {messages.detach}
                              </button>
                            ) : null}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}

              {isDetailDraft ? (
                <>
                  <div className="mt-4 flex flex-wrap items-end gap-2 rounded-xl bg-slate-50 p-3">
                    <label className="min-w-[200px] flex-1 text-xs font-semibold text-slate-600">
                      {messages.attachExpense}
                      <select
                        className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-normal text-slate-800"
                        disabled={attachable.length === 0}
                        onChange={(event) => setSelectedExpenseId(event.target.value)}
                        value={selectedExpenseId}
                      >
                        <option value="">
                          {attachable.length === 0
                            ? messages.noAttachableExpenses
                            : `${messages.attach}…`}
                        </option>
                        {attachable.map((expense) => (
                          <option key={expense.id} value={expense.id}>
                            {expense.title} · {expense.amount} {expense.currency} ·{" "}
                            {formatDate(expense.date)}
                          </option>
                        ))}
                      </select>
                    </label>
                    <button
                      className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-700 disabled:opacity-50"
                      disabled={busy || !selectedExpenseId}
                      onClick={attachExpense}
                      type="button"
                    >
                      {messages.attach}
                    </button>
                  </div>
                  <div className="mt-4 flex justify-end">
                    <button
                      className="rounded-lg bg-[var(--primary)] px-4 py-2 text-xs font-bold text-white disabled:opacity-60"
                      disabled={busy || detail.expenses.length === 0}
                      onClick={submitReport}
                      type="button"
                    >
                      {busy ? messages.submitting : messages.submitReport}
                    </button>
                  </div>
                </>
              ) : null}

              <ReportHistory events={detail.events} locale={locale} messages={messages} />
            </Modal>
          ) : null}
        </>
      ) : null}
    </AppShell>
  );
}
