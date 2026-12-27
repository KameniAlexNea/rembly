"use client";

import { useEffect, useState } from "react";

import { PdfPreview } from "@/components/pdf-preview";
import { apiFetchBlob } from "@/utils/api";

export function ReceiptPreview({
  receiptId,
  previewLabel,
  openLabel,
  alt,
}: {
  receiptId: string;
  previewLabel: string;
  openLabel: string;
  alt: string;
}) {
  const [preview, setPreview] = useState<{ id: string; url: string; contentType: string } | null>(
    null,
  );

  useEffect(() => {
    let active = true;
    let objectUrl: string | null = null;
    void apiFetchBlob(`/expenses/receipts/${receiptId}`)
      .then((blob) => {
        if (!active) return;
        objectUrl = URL.createObjectURL(blob);
        setPreview({ id: receiptId, url: objectUrl, contentType: blob.type });
      })
      .catch(() => {
        if (active) setPreview(null);
      });
    return () => {
      active = false;
      if (objectUrl) {
        URL.revokeObjectURL(objectUrl);
      }
    };
  }, [receiptId]);

  const visible = preview && preview.id === receiptId ? preview : null;

  return (
    <aside className="rounded-xl border border-slate-200 bg-slate-50 p-2">
      <div className="mb-2 flex items-center justify-between gap-2 px-1">
        <p className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
          {previewLabel}
        </p>
        {visible ? (
          <a
            className="text-[11px] font-semibold text-[var(--primary)] hover:underline"
            href={visible.url}
            rel="noreferrer"
            target="_blank"
          >
            {openLabel}
          </a>
        ) : null}
      </div>
      {visible ? (
        visible.contentType.startsWith("image/") ? (
          // eslint-disable-next-line @next/next/no-img-element
          <img
            alt={alt}
            className="max-h-[420px] w-full rounded-lg bg-white object-contain"
            src={visible.url}
          />
        ) : visible.contentType === "application/pdf" ? (
          <PdfPreview title={alt} url={visible.url} />
        ) : (
          <iframe
            className="h-[420px] w-full rounded-lg bg-white"
            src={visible.url}
            title={alt}
          />
        )
      ) : (
        <p className="p-3 text-xs text-slate-400">{previewLabel}…</p>
      )}
    </aside>
  );
}
