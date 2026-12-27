"use client";

import { type ReportEvent, formatDateTime } from "@/utils/types";

export type ReportHistoryMessages = {
  reportHistory: string;
  eventCreated: string;
  eventSubmitted: string;
  eventApproved: string;
  eventRejected: string;
  eventReimbursed: string;
};

export function ReportHistory({
  events,
  locale,
  messages,
}: {
  events: ReportEvent[];
  locale: "en" | "fr";
  messages: ReportHistoryMessages;
}) {
  if (events.length === 0) {
    return null;
  }
  const label: Record<string, string> = {
    created: messages.eventCreated,
    submitted: messages.eventSubmitted,
    approved: messages.eventApproved,
    rejected: messages.eventRejected,
    reimbursed: messages.eventReimbursed,
  };
  const ordered = [...events].reverse();
  return (
    <div className="mt-4">
      <h3 className="text-[11px] font-bold uppercase tracking-wide text-slate-500">
        {messages.reportHistory}
      </h3>
      <ol className="mt-2 space-y-2">
        {ordered.map((event, index) => (
          <li
            className="flex flex-wrap items-baseline gap-x-2 text-xs text-slate-600"
            key={`${event.type}-${event.at}-${index}`}
          >
            <span className="text-[11px] text-slate-400">
              {formatDateTime(event.at, locale)}
            </span>
            <span>
              <span className="font-semibold text-slate-700">{event.actorEmail ?? "—"}</span>{" "}
              {label[event.type] ?? event.type}
            </span>
            {event.note ? <span className="italic text-slate-500">“{event.note}”</span> : null}
          </li>
        ))}
      </ol>
    </div>
  );
}
