"use client";

import { ChangeEvent, FormEvent, useCallback, useEffect, useRef, useState } from "react";

import { AppShell } from "@/components/app-shell";
import { Modal } from "@/components/modal";
import { StatusBadge, type StatusMessages } from "@/components/status-badge";
import { useWorkspace } from "@/hooks/use-workspace";
import { apiFetch, apiFetchBlob } from "@/utils/api";
import {
  CURRENCIES,
  type Category,
  type Expense,
  type ExtractionResult,
  type ReceiptInfo,
  type ReportSummary,
  formatDate,
} from "@/utils/types";

type ExpensesMessages = StatusMessages & {
  dashboard: string;
  sidebarDashboard: string;
  sidebarExpenses: string;
  sidebarReports: string;
  sidebarReimbursements: string;
  sidebarSettings: string;
  breadcrumbRoot: string;
  statusSelfHosted: string;
  signOut: string;
  signOutFailed: string;
  teamSelectorLabel: string;
  teamSelectFailed: string;
  loading: string;
  sessionExpired: string;
  signIn: string;
  expensesTitle: string;
  expensesSubtitle: string;
  addExpense: string;
  addExpenseFromReceipt: string;
  addExpenseManual: string;
  expenseTitle: string;
  expenseCategory: string;
  expenseDate: string;
  expenseAmount: string;
  expenseCurrency: string;
  expenseDescription: string;
  reportColumn: string;
  statusColumn: string;
  total: string;
  actions: string;
  edit: string;
  delete: string;
  save: string;
  saving: string;
  cancel: string;
  close: string;
  noExpenses: string;
  noCategories: string;
  noCategoriesHint: string;
  expenseLoadFailed: string;
  expenseSaveFailed: string;
  expenseDeleteFailed: string;
  confirmDeleteExpense: string;
  uploadingReceipt: string;
  extractingReceipt: string;
  receiptUploadFailed: string;
  extractionFailedNotice: string;
  llmNotConfiguredNotice: string;
  receiptPreview: string;
  openReceipt: string;
  receiptAttached: string;
};

type ExpenseForm = {
  id: string | null;
  title: string;
  date: string;
  categoryId: string;
  amount: string;
  currency: string;
  description: string;
  receiptId: string | null;
};

type Preview = {
  id: string;
  url: string;
  contentType: string;
};

function today() {
  return new Date().toISOString().slice(0, 10);
}

function titleFromFilename(filename: string) {
  const stem = filename.replace(/\.[^.]+$/, "");
  return stem.replace(/[-_]+/g, " ").trim() || "Expense";
}

export function Expenses({
  locale,
  messages,
}: {
  locale: "en" | "fr";
  messages: ExpensesMessages;
}) {
  const workspace = useWorkspace(locale, messages);
  const { state, user } = workspace;
  const [expenses, setExpenses] = useState<Expense[]>([]);
  const [categories, setCategories] = useState<Category[]>([]);
  const [reports, setReports] = useState<ReportSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [form, setForm] = useState<ExpenseForm | null>(null);
  const [formError, setFormError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [addMenuOpen, setAddMenuOpen] = useState(false);
  const [processing, setProcessing] = useState<"uploading" | "extracting" | null>(null);
  const [warnings, setWarnings] = useState<string[]>([]);
  const [preview, setPreview] = useState<Preview | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [refreshKey, setRefreshKey] = useState(0);
  const refresh = useCallback(() => setRefreshKey((value) => value + 1), []);
  const loadFailed = messages.expenseLoadFailed;

  useEffect(() => {
    if (state !== "ready") {
      return;
    }
    let active = true;
    async function load() {
      try {
        const [expensesData, categoriesData, reportsData] = await Promise.all([
          apiFetch<Expense[]>("/expenses"),
          apiFetch<Category[]>("/categories"),
          apiFetch<ReportSummary[]>("/reports"),
        ]);
        if (!active) return;
        setExpenses(expensesData);
        setCategories(categoriesData);
        setReports(reportsData);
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
  }, [state, loadFailed, refreshKey]);

  const previewId = form?.receiptId ?? null;
  useEffect(() => {
    if (!previewId) {
      return;
    }
    let active = true;
    let objectUrl: string | null = null;
    void apiFetchBlob(`/expenses/receipts/${previewId}`)
      .then((blob) => {
        if (!active) return;
        objectUrl = URL.createObjectURL(blob);
        setPreview({ id: previewId, url: objectUrl, contentType: blob.type });
      })
      .catch(() => {
        // Preview stays empty when the receipt cannot be loaded.
      });
    return () => {
      active = false;
      if (objectUrl) {
        URL.revokeObjectURL(objectUrl);
      }
    };
  }, [previewId]);
  const visiblePreview = preview && preview.id === previewId ? preview : null;

  function closeOverlay() {
    setForm(null);
    setFormError(null);
    setWarnings([]);
  }

  function openCreate() {
    setFormError(null);
    setWarnings([]);
    setForm({
      id: null,
      title: "",
      date: today(),
      categoryId: categories[0]?.id ?? "",
      amount: "",
      currency: "EUR",
      description: "",
      receiptId: null,
    });
  }

  function openEdit(expense: Expense) {
    setFormError(null);
    setWarnings([]);
    setForm({
      id: expense.id,
      title: expense.title,
      date: expense.date,
      categoryId: expense.categoryId,
      amount: expense.amount,
      currency: expense.currency,
      description: expense.description,
      receiptId: expense.receiptId,
    });
  }

  async function handleReceiptFile(file: File) {
    closeOverlay();
    setError(null);
    setProcessing("uploading");
    let uploaded: ReceiptInfo;
    try {
      const body = new FormData();
      body.append("file", file);
      uploaded = await apiFetch<ReceiptInfo>("/expenses/receipts", { method: "POST", body });
    } catch {
      setProcessing(null);
      setError(messages.receiptUploadFailed);
      return;
    }
    setForm({
      id: null,
      title: titleFromFilename(uploaded.filename),
      date: today(),
      categoryId: categories[0]?.id ?? "",
      amount: "",
      currency: "EUR",
      description: "",
      receiptId: uploaded.id,
    });
    setProcessing("extracting");
    try {
      const result = await apiFetch<ExtractionResult>(
        `/expenses/receipts/${uploaded.id}/extract`,
        { method: "POST" },
      );
      setWarnings(result.warnings);
      setForm({
        id: null,
        title: result.title,
        date: result.date,
        categoryId: result.categoryId ?? categories[0]?.id ?? "",
        amount: result.amount ?? "",
        currency: result.currency,
        description: result.description,
        receiptId: uploaded.id,
      });
    } catch {
      setWarnings(["extraction_failed"]);
    } finally {
      setProcessing(null);
    }
  }

  function handleFileInput(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (file) {
      void handleReceiptFile(file);
    }
  }

  async function saveExpense(event: FormEvent) {
    event.preventDefault();
    if (!form) {
      return;
    }
    setSaving(true);
    setFormError(null);
    const payload = {
      title: form.title,
      date: form.date,
      categoryId: form.categoryId,
      amount: form.amount,
      currency: form.currency,
      description: form.description,
      receiptId: form.receiptId,
    };
    try {
      if (form.id) {
        await apiFetch<Expense>(`/expenses/${form.id}`, { method: "PATCH", body: payload });
      } else {
        await apiFetch<Expense>("/expenses", { method: "POST", body: payload });
      }
      closeOverlay();
      refresh();
    } catch {
      setFormError(messages.expenseSaveFailed);
    } finally {
      setSaving(false);
    }
  }

  async function deleteExpense(id: string) {
    if (!window.confirm(messages.confirmDeleteExpense)) {
      return;
    }
    setBusyId(id);
    setError(null);
    try {
      await apiFetch<void>(`/expenses/${id}`, { method: "DELETE" });
      refresh();
    } catch {
      setError(messages.expenseDeleteFailed);
    } finally {
      setBusyId(null);
    }
  }

  const reportTitles = new Map(reports.map((report) => [report.id, report.title]));
  const overlayOpen = form !== null || processing !== null;
  const notices: string[] = [];
  if (warnings.includes("llm_not_configured")) {
    notices.push(messages.llmNotConfiguredNotice);
  }
  if (warnings.includes("llm_failed") || warnings.includes("extraction_failed")) {
    notices.push(messages.extractionFailedNotice);
  }
  const overlayTitle =
    form?.id
      ? messages.edit
      : form?.receiptId || processing
        ? messages.addExpenseFromReceipt
        : messages.addExpense;

  return (
    <AppShell
      activeNav="expenses"
      breadcrumb={messages.sidebarExpenses}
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
                {messages.expensesTitle}
              </h1>
              <p className="mt-1 text-sm text-slate-500">{messages.expensesSubtitle}</p>
            </div>
            <div className="relative">
              <button
                aria-expanded={addMenuOpen}
                className="rounded-xl bg-[var(--primary)] px-4 py-2.5 text-sm font-bold text-white disabled:opacity-60"
                disabled={categories.length === 0}
                onClick={() => setAddMenuOpen((value) => !value)}
                type="button"
              >
                + {messages.addExpense} ▾
              </button>
              {addMenuOpen ? (
                <div className="absolute right-0 z-20 mt-2 w-56 rounded-xl border border-slate-200 bg-white p-1 shadow-lg">
                  <button
                    className="block w-full rounded-lg px-3 py-2 text-left text-sm font-medium text-slate-700 hover:bg-slate-50"
                    onClick={() => {
                      setAddMenuOpen(false);
                      fileInputRef.current?.click();
                    }}
                    type="button"
                  >
                    {messages.addExpenseFromReceipt}
                  </button>
                  <button
                    className="block w-full rounded-lg px-3 py-2 text-left text-sm font-medium text-slate-700 hover:bg-slate-50"
                    onClick={() => {
                      setAddMenuOpen(false);
                      openCreate();
                    }}
                    type="button"
                  >
                    {messages.addExpenseManual}
                  </button>
                </div>
              ) : null}
              <input
                accept="application/pdf,image/png,image/jpeg"
                className="hidden"
                onChange={handleFileInput}
                ref={fileInputRef}
                type="file"
              />
            </div>
          </div>

          {categories.length === 0 ? (
            <div className="rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800">
              <p className="font-semibold">{messages.noCategories}</p>
              <p className="mt-0.5 text-xs">{messages.noCategoriesHint}</p>
            </div>
          ) : null}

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
            ) : expenses.length === 0 ? (
              <p className="p-6 text-sm text-slate-500">{messages.noExpenses}</p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full min-w-[820px] text-left text-sm">
                  <thead className="border-b border-slate-200 bg-slate-50 text-[11px] uppercase tracking-wide text-slate-500">
                    <tr>
                      <th className="px-4 py-3 font-semibold">{messages.expenseTitle}</th>
                      <th className="px-4 py-3 font-semibold">{messages.expenseCategory}</th>
                      <th className="px-4 py-3 font-semibold">{messages.expenseDate}</th>
                      <th className="px-4 py-3 font-semibold">{messages.reportColumn}</th>
                      <th className="px-4 py-3 text-right font-semibold">{messages.total}</th>
                      <th className="px-4 py-3 font-semibold">{messages.statusColumn}</th>
                      <th className="px-4 py-3 text-right font-semibold">{messages.actions}</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {expenses.map((expense) => (
                      <tr key={expense.id}>
                        <td className="px-4 py-3">
                          <p className="font-semibold text-slate-800">{expense.title}</p>
                          <div className="mt-0.5 flex items-center gap-2">
                            {expense.description ? (
                              <p className="max-w-xs truncate text-xs text-slate-400">
                                {expense.description}
                              </p>
                            ) : null}
                            {expense.receiptId ? (
                              <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[10px] font-semibold text-slate-500">
                                {messages.receiptAttached}
                              </span>
                            ) : null}
                          </div>
                        </td>
                        <td className="px-4 py-3 text-slate-600">{expense.categoryName}</td>
                        <td className="px-4 py-3 text-slate-600">{formatDate(expense.date)}</td>
                        <td className="px-4 py-3 text-slate-600">
                          {expense.reportId ? (reportTitles.get(expense.reportId) ?? "—") : "—"}
                        </td>
                        <td className="px-4 py-3 text-right font-semibold text-slate-800">
                          {expense.amount} {expense.currency}
                        </td>
                        <td className="px-4 py-3">
                          <StatusBadge messages={messages} status={expense.status} />
                        </td>
                        <td className="px-4 py-3">
                          <div className="flex justify-end gap-2">
                            {expense.status === "draft" ? (
                              <>
                                <button
                                  className="rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-semibold text-slate-600 transition hover:border-[var(--primary)] hover:text-[var(--primary)]"
                                  onClick={() => openEdit(expense)}
                                  type="button"
                                >
                                  {messages.edit}
                                </button>
                                <button
                                  className="rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-semibold text-slate-600 transition hover:border-red-300 hover:text-red-600 disabled:opacity-60"
                                  disabled={busyId === expense.id}
                                  onClick={() => deleteExpense(expense.id)}
                                  type="button"
                                >
                                  {messages.delete}
                                </button>
                              </>
                            ) : (
                              <span className="text-xs text-slate-300">—</span>
                            )}
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>

          {overlayOpen ? (
            <Modal
              closeLabel={messages.close}
              onClose={closeOverlay}
              size={visiblePreview || processing ? "xl" : "md"}
              title={overlayTitle}
            >
              {processing ? (
                <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_320px]">
                  <div className="space-y-3">
                    <div className="h-9 animate-pulse rounded-lg bg-slate-100" />
                    <div className="grid grid-cols-2 gap-3">
                      <div className="h-9 animate-pulse rounded-lg bg-slate-100" />
                      <div className="h-9 animate-pulse rounded-lg bg-slate-100" />
                    </div>
                    <div className="h-9 animate-pulse rounded-lg bg-slate-100" />
                    <div className="h-20 animate-pulse rounded-lg bg-slate-100" />
                  </div>
                  <div className="relative grid min-h-[260px] place-items-center overflow-hidden rounded-xl bg-slate-100">
                    {visiblePreview?.contentType.startsWith("image/") ? (
                      // eslint-disable-next-line @next/next/no-img-element
                      <img
                        alt=""
                        className="absolute inset-0 h-full w-full object-cover opacity-30 blur-[2px]"
                        src={visiblePreview.url}
                      />
                    ) : null}
                    <div className="relative flex flex-col items-center gap-3 px-4 text-center">
                      <span className="h-8 w-8 animate-spin rounded-full border-2 border-slate-300 border-t-[var(--primary)]" />
                      <p className="text-xs font-semibold text-slate-600">
                        {processing === "uploading"
                          ? messages.uploadingReceipt
                          : messages.extractingReceipt}
                      </p>
                    </div>
                  </div>
                </div>
              ) : form ? (
                <form onSubmit={saveExpense}>
                  <div
                    className={
                      visiblePreview
                        ? "grid gap-6 lg:grid-cols-[minmax(0,1fr)_320px]"
                        : "space-y-3"
                    }
                  >
                    <div className="space-y-3">
                      <label className="block text-xs font-semibold text-slate-600">
                        {messages.expenseTitle}
                        <input
                          className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm font-normal text-slate-800"
                          maxLength={120}
                          onChange={(event) => setForm({ ...form, title: event.target.value })}
                          required
                          value={form.title}
                        />
                      </label>
                      <div className="grid grid-cols-2 gap-3">
                        <label className="block text-xs font-semibold text-slate-600">
                          {messages.expenseDate}
                          <input
                            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm font-normal text-slate-800"
                            onChange={(event) => setForm({ ...form, date: event.target.value })}
                            required
                            type="date"
                            value={form.date}
                          />
                        </label>
                        <label className="block text-xs font-semibold text-slate-600">
                          {messages.expenseCategory}
                          <select
                            className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-normal text-slate-800"
                            onChange={(event) =>
                              setForm({ ...form, categoryId: event.target.value })
                            }
                            required
                            value={form.categoryId}
                          >
                            {categories.map((category) => (
                              <option key={category.id} value={category.id}>
                                {category.name}
                              </option>
                            ))}
                          </select>
                        </label>
                      </div>
                      <div className="grid grid-cols-[1fr_120px] gap-3">
                        <label className="block text-xs font-semibold text-slate-600">
                          {messages.expenseAmount}
                          <input
                            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm font-normal text-slate-800"
                            inputMode="decimal"
                            onChange={(event) => setForm({ ...form, amount: event.target.value })}
                            placeholder="0.00"
                            required
                            value={form.amount}
                          />
                        </label>
                        <label className="block text-xs font-semibold text-slate-600">
                          {messages.expenseCurrency}
                          <select
                            className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-normal text-slate-800"
                            onChange={(event) =>
                              setForm({ ...form, currency: event.target.value })
                            }
                            value={form.currency}
                          >
                            {CURRENCIES.map((currency) => (
                              <option key={currency} value={currency}>
                                {currency}
                              </option>
                            ))}
                          </select>
                        </label>
                      </div>
                      <label className="block text-xs font-semibold text-slate-600">
                        {messages.expenseDescription}
                        <textarea
                          className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm font-normal text-slate-800"
                          maxLength={1000}
                          onChange={(event) =>
                            setForm({ ...form, description: event.target.value })
                          }
                          rows={3}
                          value={form.description}
                        />
                      </label>
                    </div>

                    {visiblePreview ? (
                      <aside className="rounded-xl border border-slate-200 bg-slate-50 p-2">
                        <div className="mb-2 flex items-center justify-between gap-2 px-1">
                          <p className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                            {messages.receiptPreview}
                          </p>
                          <a
                            className="text-[11px] font-semibold text-[var(--primary)] hover:underline"
                            href={visiblePreview.url}
                            rel="noreferrer"
                            target="_blank"
                          >
                            {messages.openReceipt}
                          </a>
                        </div>
                        {visiblePreview.contentType.startsWith("image/") ? (
                          // eslint-disable-next-line @next/next/no-img-element
                          <img
                            alt={messages.receiptPreview}
                            className="max-h-[420px] w-full rounded-lg bg-white object-contain"
                            src={visiblePreview.url}
                          />
                        ) : (
                          <iframe
                            className="h-[420px] w-full rounded-lg bg-white"
                            src={visiblePreview.url}
                            title={messages.receiptPreview}
                          />
                        )}
                      </aside>
                    ) : null}
                  </div>

                  {notices.map((notice) => (
                    <p
                      className="mt-3 rounded-lg border border-blue-200 bg-blue-50 px-3 py-2 text-xs text-blue-800"
                      key={notice}
                    >
                      {notice}
                    </p>
                  ))}

                  {formError ? (
                    <p aria-live="polite" className="mt-3 text-sm font-semibold text-red-700">
                      {formError}
                    </p>
                  ) : null}

                  <div className="mt-4 flex justify-end gap-2">
                    <button
                      className="rounded-lg border border-slate-300 px-3 py-2 text-xs font-semibold text-slate-600"
                      onClick={closeOverlay}
                      type="button"
                    >
                      {messages.cancel}
                    </button>
                    <button
                      className="rounded-lg bg-[var(--primary)] px-4 py-2 text-xs font-bold text-white disabled:opacity-60"
                      disabled={saving}
                      type="submit"
                    >
                      {saving ? messages.saving : messages.save}
                    </button>
                  </div>
                </form>
              ) : null}
            </Modal>
          ) : null}
        </>
      ) : null}
    </AppShell>
  );
}
