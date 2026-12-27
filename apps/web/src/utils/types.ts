export type Category = {
  id: string;
  name: string;
  description: string;
  requiresReceipt: boolean;
  maxAmount: string | null;
  periodMaxAmount: string | null;
  periodDays: number | null;
  active: boolean;
};

export type MileageRate = {
  id: string;
  name: string;
  ratePerKm: string;
  active: boolean;
};

export type Budget = {
  id: string;
  title: string;
  purpose: string;
  amount: string;
  currency: string;
  status: string;
  decisionNote: string;
  decidedAt: string | null;
  decidedByEmail: string | null;
  consumed: string;
  remaining: string;
  ownerEmail?: string | null;
};

export type Expense = {
  id: string;
  title: string;
  date: string;
  categoryId: string;
  categoryName: string;
  amount: string;
  currency: string;
  description: string;
  country: string | null;
  status: string;
  reportId: string | null;
  receiptId: string | null;
  budgetId: string | null;
  mileageRateId: string | null;
  mileageRate: string | null;
  distanceKm: string | null;
};

export type ExpensePolicy = {
  defaultCurrency: string;
  country: string;
  allowForeignCurrency: boolean;
  allowInternationalExpenses: boolean;
  llmModel: string;
  llmApiKeySet: boolean;
  llmApiKeyHint: string | null;
  llmApiBase: string | null;
};

export type LlmTestResult = {
  ok: boolean;
  model: string;
  detail: string;
};

export type ReceiptInfo = {
  id: string;
  filename: string;
  contentType: string;
  size: number;
};

export type ExtractionResult = {
  receiptId: string;
  engine: "llm" | "fallback";
  title: string;
  date: string;
  amount: string | null;
  currency: string;
  categoryId: string | null;
  description: string;
  country: string | null;
  warnings: string[];
};

export type ReportEvent = {
  type: string;
  at: string;
  actorEmail: string | null;
  note: string;
};

export type ReportSummary = {
  id: string;
  title: string;
  description: string;
  periodStart: string | null;
  periodEnd: string | null;
  status: string;
  expenseCount: number;
  total: string;
  reimbursableTotal: string;
  ownerEmail: string | null;
  validatorEmail: string | null;
  decidedAt: string | null;
  decidedByEmail: string | null;
  decisionNote: string;
  events: ReportEvent[];
};

export type ReportDetail = ReportSummary & {
  expenses: Expense[];
};

export const CURRENCIES = ["EUR", "USD", "GBP", "CHF"] as const;

export function formatDateTime(value: string | null, locale: "en" | "fr"): string {
  if (!value) {
    return "—";
  }
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) {
    return value;
  }
  return new Intl.DateTimeFormat(locale === "fr" ? "fr-FR" : "en-GB", {
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  }).format(parsed);
}

export function formatDate(value: string | null): string {
  if (!value) {
    return "—";
  }
  const [year, month, day] = value.split("-");
  if (!year || !month || !day) {
    return value;
  }
  return `${day}/${month}/${year}`;
}

export function formatPeriod(start: string | null, end: string | null): string {
  if (!start && !end) {
    return "—";
  }
  return `${formatDate(start)} → ${formatDate(end)}`;
}
