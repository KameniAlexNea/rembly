export type StatusMessages = {
  statusDraft: string;
  statusSubmitted: string;
  statusApproved: string;
  statusRejected: string;
  statusReimbursed: string;
};

const STATUS_STYLES: Record<string, string> = {
  draft: "bg-slate-100 text-slate-600",
  submitted: "bg-amber-50 text-amber-700",
  approved: "bg-emerald-50 text-emerald-700",
  rejected: "bg-red-50 text-red-700",
  reimbursed: "bg-[#e8f6ee] text-[var(--primary)]",
};

function statusLabel(status: string, messages: StatusMessages) {
  switch (status) {
    case "draft":
      return messages.statusDraft;
    case "submitted":
      return messages.statusSubmitted;
    case "approved":
      return messages.statusApproved;
    case "rejected":
      return messages.statusRejected;
    case "reimbursed":
      return messages.statusReimbursed;
    default:
      return status;
  }
}

export function StatusBadge({
  status,
  messages,
}: {
  status: string;
  messages: StatusMessages;
}) {
  return (
    <span
      className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-full px-2.5 py-1 text-[11px] font-semibold ${
        STATUS_STYLES[status] ?? "bg-slate-100 text-slate-600"
      }`}
    >
      <span aria-hidden="true" className="h-1.5 w-1.5 rounded-full bg-current" />
      {statusLabel(status, messages)}
    </span>
  );
}
