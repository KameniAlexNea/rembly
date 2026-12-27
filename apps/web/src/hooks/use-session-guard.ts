"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export function useSessionGuard(locale: "en" | "fr") {
  const router = useRouter();

  useEffect(() => {
    function handlePageShow(event: PageTransitionEvent) {
      if (!event.persisted) {
        return;
      }
      void fetch(`${API_URL}/auth/session`, { credentials: "include" })
        .then((response) => {
          if (!response.ok) {
            router.replace(`/${locale}/sign-in`);
          }
        })
        .catch(() => {
          router.replace(`/${locale}/sign-in`);
        });
    }
    window.addEventListener("pageshow", handlePageShow);
    return () => {
      window.removeEventListener("pageshow", handlePageShow);
    };
  }, [locale, router]);
}
