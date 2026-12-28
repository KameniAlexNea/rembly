"use client";

import { useRouter } from "next/navigation";
import { ChangeEvent, FormEvent, useCallback, useEffect, useRef, useState } from "react";

import { AppShell } from "@/components/app-shell";
import { Modal } from "@/components/modal";
import { PdfPreview } from "@/components/pdf-preview";
import { StatusBadge, type StatusMessages } from "@/components/status-badge";
import { useWorkspace } from "@/hooks/use-workspace";
import { apiFetch, apiFetchBlob } from "@/utils/api";
import {
  CURRENCIES,
  type Budget,
  type Category,
  type Expense,
  type ExtractionResult,
  type MileageRate,
  type ReceiptInfo,
  type ReportDetail,
  type ReportSummary,
  formatDate,
} from "@/utils/types";

type ExpensesMessages = StatusMessages & {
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
  expensesTitle: string;
  expensesSubtitle: string;
  addExpense: string;
  addExpenseFromReceipt: string;
  addExpenseManual: string;
  addExpenseMileage: string;
  mileageRate: string;
  mileageDistance: string;
  mileageComputed: string;
  expenseBudget: string;
  noBudgetOption: string;
  expenseTitle: string;
  expenseCategory: string;
  expenseDate: string;
  expenseAmount: string;
  expenseCurrency: string;
  expenseDescription: string;
  expenseCountry: string;
  countryPlaceholder: string;
  currencyPolicyNotice: string;
  countryPolicyNotice: string;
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
  submitExpense: string;
  submitSelection: string;
  submittingSelection: string;
  selectExpense: string;
  selectAllExpenses: string;
  expenseSubmitFailed: string;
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
  country: string;
  receiptId: string | null;
  budgetId: string;
  mileage: boolean;
  mileageRateId: string;
  distanceKm: string;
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
  const { state, user, isEmployee } = workspace;
  const router = useRouter();
  const [expenses, setExpenses] = useState<Expense[]>([]);
  const [categories, setCategories] = useState<Category[]>([]);
  const [reports, setReports] = useState<ReportSummary[]>([]);
  const [mileageRates, setMileageRates] = useState<MileageRate[]>([]);
  const [budgets, setBudgets] = useState<Budget[]>([]);
  const [loading, setLoading] = useState(true);
  const [form, setForm] = useState<ExpenseForm | null>(null);
  const [formError, setFormError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [batchBusy, setBatchBusy] = useState(false);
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
        const [expensesData, categoriesData, reportsData, ratesData, budgetsData] =
          await Promise.all([
            apiFetch<Expense[]>("/expenses"),
            apiFetch<Category[]>("/categories"),
            apiFetch<ReportSummary[]>("/reports"),
            apiFetch<MileageRate[]>("/mileage-rates"),
            apiFetch<Budget[]>("/budgets"),
          ]);
        if (!active) return;
        setExpenses(expensesData);
        setCategories(categoriesData);
        setReports(reportsData);
        setMileageRates(ratesData);
        setBudgets(budgetsData.filter((budget) => budget.status === "approved"));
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

  function emptyForm(): ExpenseForm {
    return {
      id: null,
      title: "",
      date: today(),
      categoryId: selectableCategories[0]?.id ?? "",
      amount: "",
      currency: "EUR",
      description: "",
      country: "",
      receiptId: null,
      budgetId: "",
      mileage: false,
      mileageRateId: "",
      distanceKm: "",
    };
  }

  function openCreate() {
    setFormError(null);
    setWarnings([]);
    setForm(emptyForm());
  }

  function openMileage() {
    setFormError(null);
    setWarnings([]);
    setForm({
      ...emptyForm(),
      title: messages.addExpenseMileage,
      mileage: true,
      mileageRateId: mileageRates[0]?.id ?? "",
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
      country: expense.country ?? "",
      receiptId: expense.receiptId,
      budgetId: expense.budgetId ?? "",
      mileage: expense.mileageRateId !== null,
      mileageRateId: expense.mileageRateId ?? "",
      distanceKm: expense.distanceKm ?? "",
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
      ...emptyForm(),
      title: titleFromFilename(uploaded.filename),
      categoryId: selectableCategories[0]?.id ?? "",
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
        ...emptyForm(),
        title: result.title,
        date: result.date,
        categoryId: result.categoryId ?? selectableCategories[0]?.id ?? "",
        amount: result.amount ?? "",
        currency: result.currency,
        description: result.description,
        country: result.country ?? "",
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

  async function persistExpense(current: ExpenseForm): Promise<Expense> {
    const common = {
      title: current.title,
      date: current.date,
      categoryId: current.categoryId,
      description: current.description,
      budgetId: current.budgetId || null,
    };
    const payload = current.mileage
      ? {
          ...common,
          mileage: { rateId: current.mileageRateId, distanceKm: current.distanceKm },
        }
      : {
          ...common,
          amount: current.amount,
          currency: current.currency,
          country: current.country.trim().toUpperCase() || null,
          receiptId: current.receiptId,
        };
    if (current.id) {
      return apiFetch<Expense>(`/expenses/${current.id}`, { method: "PATCH", body: payload });
    }
    return apiFetch<Expense>("/expenses", { method: "POST", body: payload });
  }

  function toggleSelected(id: string) {
    setSelectedIds((current) =>
      current.includes(id) ? current.filter((item) => item !== id) : [...current, id],
    );
  }

  async function submitSelection() {
    if (selectedIds.length === 0) {
      return;
    }
    setBatchBusy(true);
    setError(null);
    try {
      await apiFetch<ReportDetail>("/expenses/submit", {
        method: "POST",
        body: { expenseIds: selectedIds },
      });
      setSelectedIds([]);
      refresh();
    } catch {
      setError(messages.expenseSubmitFailed);
    } finally {
      setBatchBusy(false);
    }
  }

  async function saveExpense(event: FormEvent) {
    event.preventDefault();
    if (!form) {
      return;
    }
    setSaving(true);
    setFormError(null);
    try {
      await persistExpense(form);
      closeOverlay();
      refresh();
    } catch {
      setFormError(messages.expenseSaveFailed);
    } finally {
      setSaving(false);
    }
  }

  async function saveAndSubmitExpense() {
    if (!form) {
      return;
    }
    setSaving(true);
    setFormError(null);
    try {
      const saved = await persistExpense(form);
      await apiFetch<Expense>(`/expenses/${saved.id}/submit`, { method: "POST" });
      closeOverlay();
      refresh();
    } catch {
      setFormError(messages.expenseSubmitFailed);
    } finally {
      setSaving(false);
    }
  }

  async function submitExpense(id: string) {
    setBusyId(id);
    setError(null);
    try {
      await apiFetch<Expense>(`/expenses/${id}/submit`, { method: "POST" });
      refresh();
    } catch {
      setError(messages.expenseSubmitFailed);
    } finally {
      setBusyId(null);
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

  const allowedCategoryIds = user?.allowedCategoryIds ?? null;
  const selectableCategories =
    allowedCategoryIds && allowedCategoryIds.length > 0
      ? categories.filter((category) => allowedCategoryIds.includes(category.id))
      : categories;
  const mileageTotal =
    form?.mileage && form.mileageRateId && form.distanceKm
      ? (() => {
          const rate = mileageRates.find((item) => item.id === form.mileageRateId);
          const distance = Number(form.distanceKm.replace(",", "."));
          if (!rate || !Number.isFinite(distance) || distance <= 0) {
            return null;
          }
          return (Math.round(distance * Number(rate.ratePerKm) * 100) / 100).toFixed(2);
        })()
      : null;
  const reportTitles = new Map(reports.map((report) => [report.id, report.title]));
  const overlayOpen = form !== null || processing !== null;
  const notices: string[] = [];
  if (warnings.includes("llm_not_configured")) {
    notices.push(messages.llmNotConfiguredNotice);
  }
  if (warnings.includes("llm_failed") || warnings.includes("extraction_failed")) {
    notices.push(messages.extractionFailedNotice);
  }
  if (warnings.includes("currency_not_allowed")) {
    notices.push(messages.currencyPolicyNotice);
  }
  if (warnings.includes("country_not_allowed")) {
    notices.push(messages.countryPolicyNotice);
  }
  const draftExpenses = expenses.filter((expense) => expense.status === "draft");
  const selectableIds = draftExpenses.map((expense) => expense.id);
  const allSelected =
    selectableIds.length > 0 && selectableIds.every((id) => selectedIds.includes(id));
  const selectedTotal = expenses
    .filter((expense) => selectedIds.includes(expense.id))
    .reduce((sum, expense) => sum + Number(expense.amount), 0)
    .toFixed(2);
  const overlayTitle =
    form?.id
      ? messages.edit
      : processing || form?.receiptId
        ? messages.addExpenseFromReceipt
        : form?.mileage
          ? messages.addExpenseMileage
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

      {state === "ready" && isEmployee ? (
        <>
          <div className="flex flex-wrap items-end justify-between gap-4">
            <div>
              <h1 className="text-2xl font-bold tracking-[-0.02em] text-slate-900">
                {messages.expensesTitle}
              </h1>
              <p className="mt-1 text-sm text-slate-500">{messages.expensesSubtitle}</p>
            </div>
            <div className="flex items-center gap-2">
              {selectedIds.length > 0 ? (
                <button
                  className="rounded-xl border border-[var(--primary)] bg-white px-4 py-2.5 text-sm font-bold text-[var(--primary)] disabled:opacity-60"
                  disabled={batchBusy}
                  onClick={submitSelection}
                  type="button"
                >
                  {batchBusy
                    ? messages.submittingSelection
                    : `${messages.submitSelection} (${selectedIds.length}) · ${selectedTotal} EUR`}
                </button>
              ) : null}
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
                    <button
                      className="block w-full rounded-lg px-3 py-2 text-left text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
                      disabled={mileageRates.length === 0}
                      onClick={() => {
                        setAddMenuOpen(false);
                        openMileage();
                      }}
                      type="button"
                    >
                      {messages.addExpenseMileage}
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
                      <th className="px-3 py-3">
                        <input
                          aria-label={messages.selectAllExpenses}
                          checked={allSelected}
                          className="h-4 w-4"
                          disabled={selectableIds.length === 0}
                          onChange={() =>
                            setSelectedIds(allSelected ? [] : selectableIds)
                          }
                          type="checkbox"
                        />
                      </th>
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
                        <td className="px-3 py-3 align-top">
                          <input
                            aria-label={`${messages.selectExpense} ${expense.title}`}
                            checked={selectedIds.includes(expense.id)}
                            className="h-4 w-4"
                            disabled={expense.status !== "draft"}
                            onChange={() => toggleSelected(expense.id)}
                            type="checkbox"
                          />
                        </td>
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
                            {expense.distanceKm ? (
                              <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[10px] font-semibold text-slate-500">
                                {expense.distanceKm} km × {expense.mileageRate}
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
                                  className="rounded-lg bg-[var(--primary)] px-2.5 py-1.5 text-xs font-bold text-white disabled:opacity-60"
                                  disabled={busyId === expense.id}
                                  onClick={() => submitExpense(expense.id)}
                                  type="button"
                                >
                                  {messages.submitExpense}
                                </button>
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
                            {selectableCategories.map((category) => (
                              <option key={category.id} value={category.id}>
                                {category.name}
                              </option>
                            ))}
                          </select>
                        </label>
                      </div>
                      {form.mileage ? (
                        <div className="space-y-3 rounded-xl bg-slate-50 p-3">
                          <div className="grid grid-cols-2 gap-3">
                            <label className="block text-xs font-semibold text-slate-600">
                              {messages.mileageRate}
                              <select
                                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-normal text-slate-800"
                                onChange={(event) =>
                                  setForm({ ...form, mileageRateId: event.target.value })
                                }
                                required
                                value={form.mileageRateId}
                              >
                                {mileageRates.map((rate) => (
                                  <option key={rate.id} value={rate.id}>
                                    {rate.name} · {rate.ratePerKm} / km
                                  </option>
                                ))}
                              </select>
                            </label>
                            <label className="block text-xs font-semibold text-slate-600">
                              {messages.mileageDistance}
                              <input
                                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm font-normal text-slate-800"
                                inputMode="decimal"
                                onChange={(event) =>
                                  setForm({ ...form, distanceKm: event.target.value })
                                }
                                placeholder="0"
                                required
                                value={form.distanceKm}
                              />
                            </label>
                          </div>
                          <p className="text-xs font-semibold text-slate-600">
                            {messages.mileageComputed} :{" "}
                            <span className="text-sm font-bold text-slate-900">
                              {mileageTotal ?? "0.00"}
                            </span>
                          </p>
                        </div>
                      ) : (
                        <>
                          <div className="grid grid-cols-[1fr_120px] gap-3">
                            <label className="block text-xs font-semibold text-slate-600">
                              {messages.expenseAmount}
                              <input
                                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm font-normal text-slate-800"
                                inputMode="decimal"
                                onChange={(event) =>
                                  setForm({ ...form, amount: event.target.value })
                                }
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
                          <label className="block w-1/2 text-xs font-semibold text-slate-600">
                            {messages.expenseCountry}
                            <input
                              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm font-normal uppercase text-slate-800"
                              maxLength={2}
                              onChange={(event) =>
                                setForm({ ...form, country: event.target.value.toUpperCase() })
                              }
                              placeholder={messages.countryPlaceholder}
                              value={form.country}
                            />
                          </label>
                        </>
                      )}
                      {budgets.length > 0 ? (
                        <label className="block text-xs font-semibold text-slate-600">
                          {messages.expenseBudget}
                          <select
                            className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-normal text-slate-800"
                            onChange={(event) =>
                              setForm({ ...form, budgetId: event.target.value })
                            }
                            value={form.budgetId}
                          >
                            <option value="">{messages.noBudgetOption}</option>
                            {budgets.map((budget) => (
                              <option key={budget.id} value={budget.id}>
                                {budget.title} · {budget.remaining} {budget.currency}
                              </option>
                            ))}
                          </select>
                        </label>
                      ) : null}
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
                        ) : visiblePreview.contentType === "application/pdf" ? (
                          <PdfPreview title={messages.receiptPreview} url={visiblePreview.url} />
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
                      className="rounded-lg border border-[var(--primary)] bg-white px-4 py-2 text-xs font-bold text-[var(--primary)] disabled:opacity-60"
                      disabled={saving}
                      onClick={saveAndSubmitExpense}
                      type="button"
                    >
                      {messages.submitExpense}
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
