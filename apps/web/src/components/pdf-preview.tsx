"use client";

import { useEffect, useRef, useState } from "react";

const MAX_PAGES = 5;

export function PdfPreview({ url, title }: { url: string; title: string }) {
  const containerRef = useRef<HTMLDivElement>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let cancelled = false;
    let destroy: (() => Promise<void>) | null = null;
    const container = containerRef.current;
    if (!container) {
      return;
    }
    const target = container;
    target.replaceChildren();
    setFailed(false);

    async function render() {
      const pdfjs = await import("pdfjs-dist");
      pdfjs.GlobalWorkerOptions.workerSrc = new URL(
        "pdfjs-dist/build/pdf.worker.min.mjs",
        import.meta.url,
      ).toString();
      const task = pdfjs.getDocument({ url });
      destroy = () => task.destroy();
      const pdf = await task.promise;
      const pages = Math.min(pdf.numPages, MAX_PAGES);
      for (let index = 1; index <= pages; index += 1) {
        if (cancelled) {
          return;
        }
        const page = await pdf.getPage(index);
        const base = page.getViewport({ scale: 1 });
        const width = Math.min(target.clientWidth || 320, 720);
        const viewport = page.getViewport({ scale: width / base.width });
        const canvas = document.createElement("canvas");
        canvas.className = "w-full rounded-lg border border-slate-200 bg-white";
        canvas.height = Math.floor(viewport.height);
        canvas.width = Math.floor(viewport.width);
        target.append(canvas);
        const context = canvas.getContext("2d");
        if (context === null) {
          continue;
        }
        await page.render({ canvas, canvasContext: context, viewport }).promise;
      }
    }

    render().catch(() => {
      if (!cancelled) {
        setFailed(true);
      }
    });
    return () => {
      cancelled = true;
      if (destroy !== null) {
        void destroy();
      }
    };
  }, [url]);

  return (
    <div className="max-h-[420px] overflow-y-auto">
      <div className="space-y-2" ref={containerRef} />
      {failed ? (
        <p className="rounded-lg border border-slate-200 bg-white p-3 text-xs text-slate-500">
          {title}
        </p>
      ) : null}
    </div>
  );
}
