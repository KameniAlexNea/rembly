"use client";

import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";

import { useSessionGuard } from "@/hooks/use-session-guard";
import { API_URL, apiFetch, cookieValue } from "@/utils/api";

export type SessionUser = {
  id: string;
  email: string;
  roles: string[];
  orgId: string;
  teamIds: string[];
  active: boolean;
  spendingLimit: string | null;
  spendingPeriodDays: number | null;
  allowedCategoryIds: string[] | null;
  allowForeignCurrency: boolean | null;
  allowInternationalExpenses: boolean | null;
};

export type Organization = {
  id: string;
  siren: string;
  domain: string;
  name: string;
  locale: string;
  active: boolean;
};

export type TeamOption = {
  id: string;
  name: string;
  selected: boolean;
};

export type WorkspaceErrors = {
  signOutFailed: string;
  teamSelectFailed: string;
};

export function useWorkspace(locale: "en" | "fr", errors: WorkspaceErrors) {
  const [state, setState] = useState<"loading" | "ready" | "expired">("loading");
  const [user, setUser] = useState<SessionUser | null>(null);
  const [organization, setOrganization] = useState<Organization | null>(null);
  const [teams, setTeams] = useState<TeamOption[]>([]);
  const [signingOut, setSigningOut] = useState(false);
  const [selectingTeamId, setSelectingTeamId] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [logoutError, setLogoutError] = useState<string | null>(null);
  const router = useRouter();
  useSessionGuard(locale);

  useEffect(() => {
    let active = true;

    async function load() {
      try {
        const sessionResponse = await fetch(`${API_URL}/auth/session`, {
          credentials: "include",
        });
        if (!sessionResponse.ok) {
          if (active) {
            setState("expired");
            router.replace(`/${locale}/sign-in`);
          }
          return;
        }
        const session = (await sessionResponse.json()) as { user: SessionUser };
        if (!active) return;
        setUser(session.user);

        const organizationResponse = await fetch(`${API_URL}/organizations/me`, {
          credentials: "include",
        });
        if (organizationResponse.ok && active) {
          setOrganization((await organizationResponse.json()) as Organization);
        }

        const teamsResponse = await fetch(`${API_URL}/auth/teams`, {
          credentials: "include",
        });
        if (teamsResponse.ok && active) {
          setTeams((await teamsResponse.json()) as TeamOption[]);
        }
        if (active) setState("ready");
      } catch {
        if (active) setState("expired");
      }
    }

    void load();
    return () => {
      active = false;
    };
  }, [locale, router]);

  const selectTeam = useCallback(
    async (teamId: string) => {
      if (!teamId) {
        return;
      }
      setSelectingTeamId(teamId);
      setActionError(null);
      try {
        const result = await apiFetch<{ teamId: string }>("/auth/team", {
          method: "POST",
          body: { teamId },
        });
        setTeams((current) =>
          current.map((option) => ({ ...option, selected: option.id === result.teamId })),
        );
        setUser((current) =>
          current ? { ...current, teamIds: [result.teamId] } : current,
        );
      } catch {
        setActionError(errors.teamSelectFailed);
      } finally {
        setSelectingTeamId(null);
      }
    },
    [errors.teamSelectFailed],
  );

  const signOut = useCallback(async () => {
    setSigningOut(true);
    setLogoutError(null);
    try {
      const response = await fetch(`${API_URL}/auth/logout`, {
        method: "POST",
        credentials: "include",
        headers: { "X-CSRF-Token": cookieValue("rembly_csrf") ?? "" },
      });
      if (!response.ok) {
        setLogoutError(errors.signOutFailed);
        return;
      }
      window.location.replace(`/${locale}/sign-in`);
    } catch {
      setLogoutError(errors.signOutFailed);
    } finally {
      setSigningOut(false);
    }
  }, [errors.signOutFailed, locale]);

  return {
    state,
    user,
    organization,
    teams,
    isAdmin: user?.roles.includes("admin") ?? false,
    isReviewer:
      user?.roles.includes("admin") === true || user?.roles.includes("reviewer") === true,
    isEmployee: user?.roles.includes("employee") ?? false,
    signingOut,
    selectingTeamId,
    actionError,
    logoutError,
    selectTeam,
    signOut,
  };
}
