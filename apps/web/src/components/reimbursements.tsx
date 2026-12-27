"use client";

import { useCallback, useEffect, useState } from "react";

import { AppShell } from "@/components/app-shell";
import { Modal } from "@/components/modal";
import { ReceiptPreview } from "@/components/receipt-preview";
import { ReportHistory } from "@/components/report-history";
import { StatusBadge, type StatusMessages } from "@/components/status-badge";
import { useWorkspace } from "@/hooks/use-workspace";
import { apiFetch, apiFetchBlob } from "@/utils/api";
import {
  type ReportDetail,
  type ReportSummary,
  formatDate,
  formatDateTime,
  formatPeriod,
} from "@/utils/types";

type ReimbursementsMessages = StatusMessages & {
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
  reimbursementsTitle: string;
  reimbursementsSubtitleAdmin: string;
  reimbursementsSubtitleReviewer: string;
  reimbursementsSubtitleEmployee: string;
  filterAll: string;
  filterSubmitted: string;
  filterApproved: string;
  filterReimbursed: string;
  filterRejected: string;
  reportTitle: string;
  owner: string;
  reportPeriod: string;
  total: string;
  reportExpenses: string;
  statusColumn: string;
  actions: string;
  approve: string;
  reject: string;
  reimburse: string;
  decisionNote: string;
  decisionNotePlaceholder: string;
  acceptExpense: string;
  reimbursable: string;
  decisionSectionHint: string;
  expenseDecisionFailed: string;
  receiptPreview: string;
  openReceipt: string;
  noReportsInQueue: string;
  noSubmittedReports: string;
  reportLoadFailed: string;
  reportActionFailed: string;
  close: string;
  open: string;
  reportDetail: string;
  expenseTitle: string;
  expenseCategory: string;
  expenseDate: string;
  reportDescription: string;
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
};

const FILTERS = ["all", "submitted", "approved", "reimbursed", "rejected"] as const;
type Filter = (typeof FILTERS)[number];

export function Reimbursements({
  locale,
  messages,
}: {
  locale: "en" | "fr";
  messages: ReimbursementsMessages;
}) {
  const workspace = useWorkspace(locale, messages);
  const { state, user, isAdmin, isReviewer } = workspace;
  const [reports, setReports] = useState<ReportSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [filter, setFilter] = useState<Filter>("all");
  const [detail, setDetail] = useState<ReportDetail | null>(null);
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [exporting, setExporting] = useState(false);
  const [previewReceiptId, setPreviewReceiptId] = useState<string | null>(null);

  const [refreshKey, setRefreshKey] = useState(0);
  const refresh = useCallback(() => setRefreshKey((value) => value + 1), []);
  const loadFailed = messages.reportLoadFailed;

  useEffect(() => {
    if (state !== "ready") {
      return;
    }
    let active = true;
    async function load() {
      try {
        const path = isReviewer ? "/admin/reports" : "/reports";
        const data = await apiFetch<ReportSummary[]>(path);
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
  }, [state, isReviewer, loadFailed, refreshKey]);

  const actionFailed = messages.reportActionFailed;
  async function openDetail(reportId: string) {
    setError(null);
    setNote("");
    setPreviewReceiptId(null);
    try {
      setDetail(await apiFetch<ReportDetail>(`/reports/${reportId}`));
    } catch {
      setError(actionFailed);
    }
  }

  async function decide(action: "approve" | "reject" | "reimburse", reportId: string) {
    setBusy(true);
    setError(null);
    try {
      const body = action === "reimburse" ? undefined : { note };
      const updated = await apiFetch<ReportDetail>(`/admin/reports/${reportId}/${action}`, {
        method: "POST",
        body,
      });
      setDetail(updated);
      setNote("");
      refresh();
    } catch {
      setError(messages.reportActionFailed);
    } finally {
      setBusy(false);
    }
  }

  async function exportReports() {
    setExporting(true);
    setError(null);
    try {
      const path = isReviewer
        ? `/admin/reports/export${filter === "all" ? "" : `?status=${filter}`}`
        : "/reports/export";
      const blob = await apiFetchBlob(path);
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

  async function decideExpense(
    reportId: string,
    expenseId: string,
    decision: "approve" | "reject",
  ) {
    setBusy(true);
    setError(null);
    try {
      setDetail(
        await apiFetch<ReportDetail>(
          `/admin/reports/${reportId}/expenses/${expenseId}/decision`,
          { method: "POST", body: { decision, note } },
        ),
      );
      refresh();
    } catch {
      setError(messages.expenseDecisionFailed);
    } finally {
      setBusy(false);
    }
  }

  async function decideRemaining(reportId: string, decision: "approve" | "reject") {
    setBusy(true);
    setError(null);
    try {
      setDetail(
        await apiFetch<ReportDetail>(`/admin/reports/${reportId}/${decision}`, {
          method: "POST",
          body: { note },
        }),
      );
      setNote("");
      refresh();
    } catch {
      setError(messages.reportActionFailed);
    } finally {
      setBusy(false);
    }
  }

  const query = search.trim().toLocaleLowerCase();
  const visible = reports.filter((report) => {
    const matchesStatus = filter === "all" || report.status === filter;
    const matchesSearch =
      query.length === 0 ||
      report.title.toLocaleLowerCase().includes(query) ||
      report.description.toLocaleLowerCase().includes(query) ||
      (report.ownerEmail ?? "").toLocaleLowerCase().includes(query);
    return matchesStatus && matchesSearch;
  });
  const filterLabel: Record<Filter, string> = {
    all: messages.filterAll,
    submitted: messages.filterSubmitted,
    approved: messages.filterApproved,
    reimbursed: messages.filterReimbursed,
    rejected: messages.filterRejected,
  };

  return (
    <AppShell
      activeNav="reimbursements"
      breadcrumb={messages.sidebarReimbursements}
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
          <div>
            <h1 className="text-2xl font-bold tracking-[-0.02em] text-slate-900">
              {messages.reimbursementsTitle}
            </h1>
            <p className="mt-1 text-sm text-slate-500">
              {isAdmin
                ? messages.reimbursementsSubtitleAdmin
                : isReviewer
                  ? messages.reimbursementsSubtitleReviewer
                  : messages.reimbursementsSubtitleEmployee}
            </p>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3">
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
            ) : (
              <span />
            )}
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
              <p className="p-6 text-sm text-slate-500">
                {isReviewer ? messages.noReportsInQueue : messages.noSubmittedReports}
              </p>
            ) : visible.length === 0 ? (
              <p className="p-6 text-sm text-slate-500">{messages.noMatchingReports}</p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full min-w-[760px] text-left text-sm">
                  <thead className="border-b border-slate-200 bg-slate-50 text-[11px] uppercase tracking-wide text-slate-500">
                    <tr>
                      <th className="px-4 py-3 font-semibold">{messages.reportTitle}</th>
                      {isReviewer ? (
                        <th className="px-4 py-3 font-semibold">{messages.owner}</th>
                      ) : null}
                      <th className="px-4 py-3 font-semibold">{messages.reportPeriod}</th>
                      <th className="px-4 py-3 text-right font-semibold">{messages.total}</th>
                      <th className="px-4 py-3 text-right font-semibold">
                        {messages.reportExpenses}
                      </th>
                      <th className="px-4 py-3 font-semibold">{messages.statusColumn}</th>
                      <th className="px-4 py-3 text-right font-semibold">{messages.actions}</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {visible.map((report) => (
                      <tr key={report.id}>
                        <td className="px-4 py-3">
                          <p className="font-semibold text-slate-800">{report.title}</p>
                          {report.decisionNote ? (
                            <p className="mt-0.5 max-w-xs truncate text-xs text-slate-400">
                              {report.decisionNote}
                            </p>
                          ) : null}
                        </td>
                        {isReviewer ? (
                          <td className="px-4 py-3 text-slate-600">{report.ownerEmail ?? "—"}</td>
                        ) : null}
                        <td className="px-4 py-3 text-slate-600">
                          {formatPeriod(report.periodStart, report.periodEnd)}
                        </td>
                        <td className="px-4 py-3 text-right">
                          <p className="font-semibold text-slate-800">{report.total} EUR</p>
                          {report.reimbursableTotal !== report.total ? (
                            <p className="text-[11px] text-slate-400">
                              {messages.reimbursable} : {report.reimbursableTotal} EUR
                            </p>
                          ) : null}
                        </td>
                        <td className="px-4 py-3 text-right text-slate-600">
                          {report.expenseCount}
                        </td>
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

          {detail ? (
            <Modal
              closeLabel={messages.close}
              onClose={() => setDetail(null)}
              size="lg"
              title={detail.title}
            >
              <div className="flex flex-wrap items-center gap-3 text-sm text-slate-600">
                <StatusBadge messages={messages} status={detail.status} />
                {isReviewer && detail.ownerEmail ? (
                  <span>
                    {messages.owner} : {detail.ownerEmail}
                  </span>
                ) : null}
                <span>
                  {messages.reportPeriod} : {formatPeriod(detail.periodStart, detail.periodEnd)}
                </span>
                <span className="font-semibold text-slate-800">{detail.total} EUR</span>
                {detail.reimbursableTotal !== detail.total ? (
                  <span className="text-xs text-slate-500">
                    {messages.reimbursable} : {detail.reimbursableTotal} EUR
                  </span>
                ) : null}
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

              <div className="mt-4 grid gap-4 lg:grid-cols-[minmax(0,1fr)_300px]">
                <div className="overflow-x-auto rounded-xl border border-slate-200">
                  <table className="w-full min-w-[520px] text-left text-sm">
                    <thead className="border-b border-slate-200 bg-slate-50 text-[11px] uppercase tracking-wide text-slate-500">
                      <tr>
                        <th className="px-3 py-2 font-semibold">{messages.expenseTitle}</th>
                        <th className="px-3 py-2 font-semibold">{messages.expenseCategory}</th>
                        <th className="px-3 py-2 font-semibold">{messages.expenseDate}</th>
                        <th className="px-3 py-2 text-right font-semibold">{messages.total}</th>
                        <th className="px-3 py-2 font-semibold">{messages.statusColumn}</th>
                        <th className="px-3 py-2 text-right font-semibold">{messages.actions}</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {detail.expenses.map((expense) => (
                        <tr
                          className={
                            previewReceiptId === expense.receiptId ? "bg-slate-50" : undefined
                          }
                          key={expense.id}
                        >
                          <td className="px-3 py-2 font-medium text-slate-800">
                            {expense.title}
                          </td>
                          <td className="px-3 py-2 text-slate-600">{expense.categoryName}</td>
                          <td className="px-3 py-2 text-slate-600">{formatDate(expense.date)}</td>
                          <td className="px-3 py-2 text-right font-semibold text-slate-800">
                            {expense.amount} {expense.currency}
                          </td>
                          <td className="px-3 py-2">
                            <StatusBadge messages={messages} status={expense.status} />
                          </td>
                          <td className="px-3 py-2">
                            <div className="flex justify-end gap-1.5">
                              {expense.receiptId ? (
                                <button
                                  className="rounded-lg border border-slate-200 px-2 py-1 text-[11px] font-semibold text-slate-600 transition hover:border-[var(--primary)] hover:text-[var(--primary)]"
                                  onClick={() =>
                                    setPreviewReceiptId((current) =>
                                      current === expense.receiptId ? null : expense.receiptId,
                                    )
                                  }
                                  type="button"
                                >
                                  {messages.receiptPreview}
                                </button>
                              ) : null}
                              {isReviewer && detail.status === "submitted" &&
                              expense.status === "submitted" ? (
                                <>
                                  <button
                                    className="rounded-lg border border-slate-200 px-2 py-1 text-[11px] font-semibold text-red-600 transition hover:border-red-300 disabled:opacity-60"
                                    disabled={busy}
                                    onClick={() =>
                                      decideExpense(detail.id, expense.id, "reject")
                                    }
                                    type="button"
                                  >
                                    {messages.reject}
                                  </button>
                                  <button
                                    className="rounded-lg bg-[var(--primary)] px-2 py-1 text-[11px] font-bold text-white disabled:opacity-60"
                                    disabled={busy}
                                    onClick={() =>
                                      decideExpense(detail.id, expense.id, "approve")
                                    }
                                    type="button"
                                  >
                                    {messages.acceptExpense}
                                  </button>
                                </>
                              ) : null}
                            </div>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                {previewReceiptId ? (
                  <ReceiptPreview
                    alt={messages.receiptPreview}
                    openLabel={messages.openReceipt}
                    previewLabel={messages.receiptPreview}
                    receiptId={previewReceiptId}
                  />
                ) : null}
              </div>

              {isReviewer && detail.status === "submitted" ? (
                <div className="mt-4 space-y-3 rounded-xl bg-slate-50 p-3">
                  <p className="text-[11px] text-slate-500">{messages.decisionSectionHint}</p>
                  <label className="block text-xs font-semibold text-slate-600">
                    {messages.decisionNote}
                    <textarea
                      className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-normal text-slate-800"
                      maxLength={1000}
                      onChange={(event) => setNote(event.target.value)}
                      placeholder={messages.decisionNotePlaceholder}
                      rows={2}
                      value={note}
                    />
                  </label>
                  <div className="flex flex-wrap justify-end gap-2">
                    <button
                      className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-xs font-semibold text-red-600 disabled:opacity-60"
                      disabled={busy}
                      onClick={() => decideRemaining(detail.id, "reject")}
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
                </div>
              ) : null}

              {isAdmin && detail.status === "approved" ? (
                <div className="mt-4 flex justify-end">
                  <button
                    className="rounded-lg bg-[var(--primary)] px-4 py-2 text-xs font-bold text-white disabled:opacity-60"
                    disabled={busy}
                    onClick={() => decide("reimburse", detail.id)}
                    type="button"
                  >
                    {messages.reimburse}
                  </button>
                </div>
              ) : null}

              {detail.decisionNote || detail.decidedByEmail ? (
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

              <ReportHistory events={detail.events} locale={locale} messages={messages} />
            </Modal>
          ) : null}
        </>
      ) : null}
    </AppShell>
  );
}
