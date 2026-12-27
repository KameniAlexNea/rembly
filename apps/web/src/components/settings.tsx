"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { FormEvent, useEffect, useState } from "react";

import { AppShell } from "@/components/app-shell";
import { Modal } from "@/components/modal";
import { useSessionGuard } from "@/hooks/use-session-guard";
import { apiFetch } from "@/utils/api";
import {
  CURRENCIES,
  type Category,
  type ExpensePolicy,
  type LlmTestResult,
  type MileageRate,
} from "@/utils/types";

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
const MEMBER_PAGE_SIZE = 20;

type SessionUser = {
  id: string;
  email: string;
  roles: string[];
  orgId: string;
  teamIds: string[];
  active: boolean;
};

type AdminUser = {
  id: string;
  email: string;
  roles: string[];
  active: boolean;
  spendingLimit: string | null;
  spendingPeriodDays: number | null;
  allowedCategoryIds: string[] | null;
  allowForeignCurrency: boolean | null;
  allowInternationalExpenses: boolean | null;
};

type Team = {
  id: string;
  name: string;
  memberIds: string[];
  managerIds: string[];
  active: boolean;
};

type TeamOption = {
  id: string;
  name: string;
  selected: boolean;
};

type SettingsMessages = {
  dashboard: string;
  sidebarDashboard: string;
  sidebarExpenses: string;
  sidebarReports: string;
  sidebarBudgets: string;
  sidebarTeams: string;
  sidebarReimbursements: string;
  sidebarWorkspace: string;
  sidebarSettings: string;
  breadcrumbRoot: string;
  statusSelfHosted: string;
  signOut: string;
  signOutFailed: string;
  teamSelectorLabel: string;
  loadingDashboard: string;
  sessionExpired: string;
  signIn: string;
  settingsSubtitle: string;
  settingsBack: string;
  pendingApprovalsTitle: string;
  pendingApprovalLabel: string;
  approve: string;
  approving: string;
  approveFailed: string;
  teamsAndDepartments: string;
  createTeam: string;
  add: string;
  addTeamPlaceholder: string;
  membersLabel: string;
  managersLabel: string;
  mainTeam: string;
  approvalFlowActive: string;
  noTeams: string;
  cancel: string;
  addFailed: string;
  teamSelectFailed: string;
  expenseCategories: string;
  addCategory: string;
  categoryNamePlaceholder: string;
  categoryDescription: string;
  categoryDescriptionPlaceholder: string;
  categoryDescriptionHint: string;
  categoryUpdateFailed: string;
  edit: string;
  save: string;
  saving: string;
  roleAdmin: string;
  roleEmployee: string;
  roleReviewer: string;
  membersTitle: string;
  reviewerUpdateFailed: string;
  expensePolicy: string;
  defaultCurrency: string;
  companyCountry: string;
  countryPlaceholder: string;
  allowForeignCurrency: string;
  allowForeignCurrencyHint: string;
  allowInternationalExpenses: string;
  allowInternationalExpensesHint: string;
  policySaved: string;
  policySaveFailed: string;
  llmTitle: string;
  llmHint: string;
  llmModel: string;
  llmModelPlaceholder: string;
  llmApiKey: string;
  llmApiKeyPlaceholder: string;
  llmApiKeyHint: string;
  llmApiBase: string;
  llmApiBasePlaceholder: string;
  llmSave: string;
  llmSaved: string;
  llmSaveFailed: string;
  llmTest: string;
  llmTesting: string;
  llmTestOk: string;
  llmTestFailed: string;
  llmClearKey: string;
  memberPolicy: string;
  spendingLimit: string;
  spendingPeriodDays: string;
  allowedCategories: string;
  allowedCategoriesHint: string;
  foreignCurrencyMode: string;
  internationalMode: string;
  modeInherit: string;
  modeAllow: string;
  modeBlock: string;
  memberPolicySaved: string;
  memberPolicySaveFailed: string;
  periodMaxAmount: string;
  periodDays: string;
  mileageRatesTitle: string;
  mileageRateNamePlaceholder: string;
  mileageRatePerKm: string;
  mileageRateAddFailed: string;
  noMileageRates: string;
  roleMemberColumn: string;
  memberSingular: string;
  memberPlural: string;
  memberSearchPlaceholder: string;
  memberRoleFilter: string;
  memberRoleFilterAll: string;
  memberEmpty: string;
  previousPage: string;
  nextPage: string;
  daysShort: string;
  roleMatrixHint: string;
  roleAdminHint: string;
  roleReviewerHint: string;
  roleEmployeeHint: string;
  roleRequired: string;
  actions: string;
  close: string;
  requiresReceipt: string;
  maxAmount: string;
  noCategories: string;
  categoryAddFailed: string;
  categoryToggleFailed: string;
  deactivate: string;
  activate: string;
  activeLabel: string;
  inactiveLabel: string;
};

function cookieValue(name: string) {
  return document.cookie
    .split("; ")
    .find((entry) => entry.startsWith(`${name}=`))
    ?.slice(name.length + 1);
}

function roleLabel(role: string, messages: SettingsMessages) {
  switch (role) {
    case "admin":
      return messages.roleAdmin;
    case "employee":
      return messages.roleEmployee;
    case "reviewer":
      return messages.roleReviewer;
    default:
      return role.charAt(0).toUpperCase() + role.slice(1);
  }
}

function initials(email: string) {
  const local = email.split("@")[0] ?? email;
  const parts = local.split(/[._-]/).filter(Boolean);
  return ((parts[0]?.[0] ?? local[0] ?? "?") + (parts[1]?.[0] ?? "")).toUpperCase();
}

export function Settings({
  locale,
  messages,
}: {
  locale: "en" | "fr";
  messages: SettingsMessages;
}) {
  const [state, setState] = useState<"loading" | "ready" | "expired" | "redirecting">("loading");
  const [user, setUser] = useState<SessionUser | null>(null);
  const [users, setUsers] = useState<AdminUser[]>([]);
  const [teams, setTeams] = useState<Team[]>([]);
  const [availableTeams, setAvailableTeams] = useState<TeamOption[]>([]);
  const [signingOut, setSigningOut] = useState(false);
  const [logoutError, setLogoutError] = useState<string | null>(null);
  const [approvingId, setApprovingId] = useState<string | null>(null);
  const [selectingTeamId, setSelectingTeamId] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [showAddTeam, setShowAddTeam] = useState(false);
  const [teamName, setTeamName] = useState("");
  const [addTeamBusy, setAddTeamBusy] = useState(false);
  const [categories, setCategories] = useState<Category[]>([]);
  const [showAddCategory, setShowAddCategory] = useState(false);
  const [categoryName, setCategoryName] = useState("");
  const [categoryDescription, setCategoryDescription] = useState("");
  const [categoryMax, setCategoryMax] = useState("");
  const [categoryRequiresReceipt, setCategoryRequiresReceipt] = useState(true);
  const [addCategoryBusy, setAddCategoryBusy] = useState(false);
  const [togglingCategoryId, setTogglingCategoryId] = useState<string | null>(null);
  const [editingCategoryId, setEditingCategoryId] = useState<string | null>(null);
  const [editCategoryName, setEditCategoryName] = useState("");
  const [editCategoryDescription, setEditCategoryDescription] = useState("");
  const [editCategoryMax, setEditCategoryMax] = useState("");
  const [editCategoryRequiresReceipt, setEditCategoryRequiresReceipt] = useState(true);
  const [savingCategory, setSavingCategory] = useState(false);
  const [roleBusyId, setRoleBusyId] = useState<string | null>(null);
  const [policyCurrency, setPolicyCurrency] = useState("EUR");
  const [policyCountry, setPolicyCountry] = useState("FR");
  const [policyForeignCurrency, setPolicyForeignCurrency] = useState(true);
  const [policyInternational, setPolicyInternational] = useState(true);
  const [policySaving, setPolicySaving] = useState(false);
  const [policySaved, setPolicySaved] = useState(false);
  const [llmModel, setLlmModel] = useState("");
  const [llmApiKey, setLlmApiKey] = useState("");
  const [llmApiKeyHint, setLlmApiKeyHint] = useState<string | null>(null);
  const [llmApiBase, setLlmApiBase] = useState("");
  const [llmBusy, setLlmBusy] = useState(false);
  const [llmTesting, setLlmTesting] = useState(false);
  const [llmSaved, setLlmSaved] = useState(false);
  const [llmTestResult, setLlmTestResult] = useState<LlmTestResult | null>(null);
  const [categoryPeriodMax, setCategoryPeriodMax] = useState("");
  const [categoryPeriodDays, setCategoryPeriodDays] = useState("");
  const [editCategoryPeriodMax, setEditCategoryPeriodMax] = useState("");
  const [editCategoryPeriodDays, setEditCategoryPeriodDays] = useState("");
  const [mileageRates, setMileageRates] = useState<MileageRate[]>([]);
  const [showAddRate, setShowAddRate] = useState(false);
  const [rateName, setRateName] = useState("");
  const [ratePerKm, setRatePerKm] = useState("");
  const [addRateBusy, setAddRateBusy] = useState(false);
  const [editingRateId, setEditingRateId] = useState<string | null>(null);
  const [editRateName, setEditRateName] = useState("");
  const [editRatePerKm, setEditRatePerKm] = useState("");
  const [rateBusyId, setRateBusyId] = useState<string | null>(null);
  const [memberSearch, setMemberSearch] = useState("");
  const [memberRoleFilter, setMemberRoleFilter] = useState("all");
  const [memberPage, setMemberPage] = useState(1);
  const [policyMemberId, setPolicyMemberId] = useState<string | null>(null);
  const [policyLimit, setPolicyLimit] = useState("");
  const [policyPeriodDays, setPolicyPeriodDays] = useState("");
  const [policyCategories, setPolicyCategories] = useState<string[]>([]);
  const [memberPolicyForeign, setMemberPolicyForeign] = useState<
    "inherit" | "allow" | "block"
  >("inherit");
  const [memberPolicyInternational, setMemberPolicyInternational] = useState<
    "inherit" | "allow" | "block"
  >("inherit");
  const [memberPolicyBusy, setMemberPolicyBusy] = useState(false);
  const [policyFeedbackId, setPolicyFeedbackId] = useState<string | null>(null);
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
        if (!session.user.roles.includes("admin")) {
          setState("redirecting");
          router.replace(`/${locale}/dashboard`);
          return;
        }
        setUser(session.user);

        const teamsResponse = await fetch(`${API_URL}/auth/teams`, {
          credentials: "include",
        });
        if (teamsResponse.ok && active) {
          setAvailableTeams((await teamsResponse.json()) as TeamOption[]);
        }

        const [
          usersResponse,
          adminTeamsResponse,
          categoriesResponse,
          policyResponse,
          ratesResponse,
        ] = await Promise.all([
          fetch(`${API_URL}/admin/users`, { credentials: "include" }),
          fetch(`${API_URL}/admin/teams`, { credentials: "include" }),
          fetch(`${API_URL}/categories`, { credentials: "include" }),
          fetch(`${API_URL}/admin/settings`, { credentials: "include" }),
          fetch(`${API_URL}/mileage-rates`, { credentials: "include" }),
        ]);
        if (!active) return;
        if (usersResponse.ok) {
          setUsers((await usersResponse.json()) as AdminUser[]);
        }
        if (adminTeamsResponse.ok) {
          setTeams((await adminTeamsResponse.json()) as Team[]);
        }
        if (categoriesResponse.ok) {
          setCategories((await categoriesResponse.json()) as Category[]);
        }
        if (ratesResponse.ok) {
          setMileageRates((await ratesResponse.json()) as MileageRate[]);
        }
        if (policyResponse.ok) {
          const policy = (await policyResponse.json()) as ExpensePolicy;
          setPolicyCurrency(policy.defaultCurrency);
          setPolicyCountry(policy.country);
          setPolicyForeignCurrency(policy.allowForeignCurrency);
          setPolicyInternational(policy.allowInternationalExpenses);
          setLlmModel(policy.llmModel);
          setLlmApiKeyHint(policy.llmApiKeyHint);
          setLlmApiBase(policy.llmApiBase ?? "");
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

  async function approveUser(userId: string) {
    setApprovingId(userId);
    setActionError(null);
    try {
      const response = await fetch(`${API_URL}/admin/users/${userId}/approve`, {
        method: "POST",
        credentials: "include",
        headers: { "X-CSRF-Token": cookieValue("rembly_csrf") ?? "" },
      });
      if (!response.ok) {
        setActionError(messages.approveFailed);
        return;
      }
      const approved = (await response.json()) as AdminUser;
      setUsers((current) =>
        current.map((member) => (member.id === approved.id ? approved : member)),
      );
    } catch {
      setActionError(messages.approveFailed);
    } finally {
      setApprovingId(null);
    }
  }

  async function savePolicy(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setPolicySaving(true);
    setPolicySaved(false);
    setActionError(null);
    try {
      const updated = await apiFetch<ExpensePolicy>("/admin/settings", {
        method: "PATCH",
        body: {
          defaultCurrency: policyCurrency,
          country: policyCountry.trim().toUpperCase(),
          allowForeignCurrency: policyForeignCurrency,
          allowInternationalExpenses: policyInternational,
        },
      });
      setPolicyCurrency(updated.defaultCurrency);
      setPolicyCountry(updated.country);
      setPolicyForeignCurrency(updated.allowForeignCurrency);
      setPolicyInternational(updated.allowInternationalExpenses);
      setPolicySaved(true);
    } catch {
      setActionError(messages.policySaveFailed);
    } finally {
      setPolicySaving(false);
    }
  }

  function applyLlmPolicy(updated: ExpensePolicy) {
    setLlmModel(updated.llmModel);
    setLlmApiKeyHint(updated.llmApiKeyHint);
    setLlmApiBase(updated.llmApiBase ?? "");
    setLlmApiKey("");
  }

  async function saveLlm(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setLlmBusy(true);
    setLlmSaved(false);
    setLlmTestResult(null);
    setActionError(null);
    try {
      const body: Record<string, string> = {
        llmModel: llmModel.trim(),
        llmApiBase: llmApiBase.trim(),
      };
      if (llmApiKey.trim().length > 0) {
        body.llmApiKey = llmApiKey.trim();
      }
      applyLlmPolicy(
        await apiFetch<ExpensePolicy>("/admin/settings", { method: "PATCH", body }),
      );
      setLlmSaved(true);
    } catch {
      setActionError(messages.llmSaveFailed);
    } finally {
      setLlmBusy(false);
    }
  }

  async function clearLlmKey() {
    setLlmBusy(true);
    setLlmSaved(false);
    setActionError(null);
    try {
      applyLlmPolicy(
        await apiFetch<ExpensePolicy>("/admin/settings", {
          method: "PATCH",
          body: { llmApiKey: "" },
        }),
      );
    } catch {
      setActionError(messages.llmSaveFailed);
    } finally {
      setLlmBusy(false);
    }
  }

  async function testLlm() {
    setLlmTesting(true);
    setLlmTestResult(null);
    setActionError(null);
    try {
      setLlmTestResult(
        await apiFetch<LlmTestResult>("/admin/settings/llm-test", { method: "POST" }),
      );
    } catch {
      setActionError(messages.llmTestFailed);
    } finally {
      setLlmTesting(false);
    }
  }

  async function toggleRole(member: AdminUser, role: "employee" | "reviewer") {
    const hasRole = member.roles.includes(role);
    const nextRoles = hasRole
      ? member.roles.filter((item) => item !== role)
      : [...member.roles, role];
    if (nextRoles.length === 0) {
      return;
    }
    setRoleBusyId(member.id);
    setActionError(null);
    try {
      const updated = await apiFetch<AdminUser>(`/admin/users/${member.id}/roles`, {
        method: "PATCH",
        body: { roles: nextRoles },
      });
      setUsers((current) =>
        current.map((item) => (item.id === updated.id ? updated : item)),
      );
    } catch {
      setActionError(messages.reviewerUpdateFailed);
    } finally {
      setRoleBusyId(null);
    }
  }

  async function addTeam(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setAddTeamBusy(true);
    setActionError(null);
    try {
      const response = await fetch(`${API_URL}/admin/teams`, {
        method: "POST",
        credentials: "include",
        headers: {
          "Content-Type": "application/json",
          "X-CSRF-Token": cookieValue("rembly_csrf") ?? "",
        },
        body: JSON.stringify({ name: teamName, memberIds: [], managerIds: [] }),
      });
      if (!response.ok) {
        setActionError(messages.addFailed);
        return;
      }
      const created = (await response.json()) as Team;
      setTeams((current) => [...current, created]);
      setAvailableTeams((current) =>
        [...current, { id: created.id, name: created.name, selected: false }].sort((a, b) =>
          a.name.localeCompare(b.name),
        ),
      );
      setTeamName("");
      setShowAddTeam(false);
    } catch {
      setActionError(messages.addFailed);
    } finally {
      setAddTeamBusy(false);
    }
  }

  async function addCategory(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setAddCategoryBusy(true);
    setActionError(null);
    try {
      const created = await apiFetch<Category>("/admin/categories", {
        method: "POST",
        body: {
          name: categoryName,
          description: categoryDescription,
          requiresReceipt: categoryRequiresReceipt,
          maxAmount: categoryMax.trim() || null,
          periodMaxAmount: categoryPeriodMax.trim() || null,
          periodDays: categoryPeriodDays.trim() ? Number(categoryPeriodDays) : null,
        },
      });
      setCategories((current) =>
        [...current, created].sort((a, b) => a.name.localeCompare(b.name)),
      );
      setCategoryName("");
      setCategoryDescription("");
      setCategoryMax("");
      setCategoryPeriodMax("");
      setCategoryPeriodDays("");
      setCategoryRequiresReceipt(true);
      setShowAddCategory(false);
    } catch {
      setActionError(messages.categoryAddFailed);
    } finally {
      setAddCategoryBusy(false);
    }
  }

  async function toggleCategory(category: Category) {
    setTogglingCategoryId(category.id);
    setActionError(null);
    try {
      const updated = await apiFetch<Category>(`/admin/categories/${category.id}`, {
        method: "PATCH",
        body: { active: !category.active },
      });
      setCategories((current) =>
        current.map((item) => (item.id === updated.id ? updated : item)),
      );
    } catch {
      setActionError(messages.categoryToggleFailed);
    } finally {
      setTogglingCategoryId(null);
    }
  }

  function startEditCategory(category: Category) {
    setActionError(null);
    setEditingCategoryId(category.id);
    setEditCategoryName(category.name);
    setEditCategoryDescription(category.description);
    setEditCategoryMax(category.maxAmount ?? "");
    setEditCategoryPeriodMax(category.periodMaxAmount ?? "");
    setEditCategoryPeriodDays(category.periodDays ? String(category.periodDays) : "");
    setEditCategoryRequiresReceipt(category.requiresReceipt);
  }

  async function saveCategory(event: FormEvent<HTMLFormElement>, categoryId: string) {
    event.preventDefault();
    setSavingCategory(true);
    setActionError(null);
    try {
      const updated = await apiFetch<Category>(`/admin/categories/${categoryId}`, {
        method: "PATCH",
        body: {
          name: editCategoryName,
          description: editCategoryDescription,
          requiresReceipt: editCategoryRequiresReceipt,
          maxAmount: editCategoryMax.trim() || null,
          periodMaxAmount: editCategoryPeriodMax.trim() || null,
          periodDays: editCategoryPeriodDays.trim() ? Number(editCategoryPeriodDays) : null,
        },
      });
      setCategories((current) =>
        current
          .map((item) => (item.id === updated.id ? updated : item))
          .sort((a, b) => a.name.localeCompare(b.name)),
      );
      setEditingCategoryId(null);
    } catch {
      setActionError(messages.categoryUpdateFailed);
    } finally {
      setSavingCategory(false);
    }
  }

  async function addRate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setAddRateBusy(true);
    setActionError(null);
    try {
      const created = await apiFetch<MileageRate>("/admin/mileage-rates", {
        method: "POST",
        body: { name: rateName, ratePerKm: ratePerKm.trim() },
      });
      setMileageRates((current) =>
        [...current, created].sort((a, b) => a.name.localeCompare(b.name)),
      );
      setRateName("");
      setRatePerKm("");
      setShowAddRate(false);
    } catch {
      setActionError(messages.mileageRateAddFailed);
    } finally {
      setAddRateBusy(false);
    }
  }

  function startEditRate(rate: MileageRate) {
    setActionError(null);
    setEditingRateId(rate.id);
    setEditRateName(rate.name);
    setEditRatePerKm(rate.ratePerKm);
  }

  async function saveRate(event: FormEvent<HTMLFormElement>, rateId: string) {
    event.preventDefault();
    setRateBusyId(rateId);
    setActionError(null);
    try {
      const updated = await apiFetch<MileageRate>(`/admin/mileage-rates/${rateId}`, {
        method: "PATCH",
        body: { name: editRateName, ratePerKm: editRatePerKm.trim() },
      });
      setMileageRates((current) =>
        current
          .map((item) => (item.id === updated.id ? updated : item))
          .sort((a, b) => a.name.localeCompare(b.name)),
      );
      setEditingRateId(null);
    } catch {
      setActionError(messages.mileageRateAddFailed);
    } finally {
      setRateBusyId(null);
    }
  }

  async function toggleRate(rate: MileageRate) {
    setRateBusyId(rate.id);
    setActionError(null);
    try {
      await apiFetch<MileageRate>(`/admin/mileage-rates/${rate.id}`, {
        method: "PATCH",
        body: { active: !rate.active },
      });
      setMileageRates((current) => current.filter((item) => item.id !== rate.id));
    } catch {
      setActionError(messages.mileageRateAddFailed);
    } finally {
      setRateBusyId(null);
    }
  }

  function modeToValue(mode: "inherit" | "allow" | "block"): boolean | null {
    if (mode === "allow") {
      return true;
    }
    if (mode === "block") {
      return false;
    }
    return null;
  }

  function valueToMode(value: boolean | null): "inherit" | "allow" | "block" {
    if (value === true) {
      return "allow";
    }
    if (value === false) {
      return "block";
    }
    return "inherit";
  }

  function startEditPolicy(member: AdminUser) {
    setActionError(null);
    setPolicyFeedbackId(null);
    setPolicyMemberId(member.id);
    setPolicyLimit(member.spendingLimit ?? "");
    setPolicyPeriodDays(
      member.spendingPeriodDays ? String(member.spendingPeriodDays) : "",
    );
    setPolicyCategories(member.allowedCategoryIds ?? []);
    setMemberPolicyForeign(valueToMode(member.allowForeignCurrency));
    setMemberPolicyInternational(valueToMode(member.allowInternationalExpenses));
  }

  async function saveMemberPolicy(event: FormEvent<HTMLFormElement>, memberId: string) {
    event.preventDefault();
    setMemberPolicyBusy(true);
    setActionError(null);
    try {
      const updated = await apiFetch<AdminUser>(`/admin/users/${memberId}/policy`, {
        method: "PATCH",
        body: {
          spendingLimit: policyLimit.trim() || null,
          spendingPeriodDays: policyPeriodDays.trim() ? Number(policyPeriodDays) : null,
          allowedCategoryIds: policyCategories.length > 0 ? policyCategories : null,
          allowForeignCurrency: modeToValue(memberPolicyForeign),
          allowInternationalExpenses: modeToValue(memberPolicyInternational),
        },
      });
      setUsers((current) =>
        current.map((item) => (item.id === updated.id ? updated : item)),
      );
      setPolicyMemberId(null);
      setPolicyFeedbackId(memberId);
    } catch {
      setActionError(messages.memberPolicySaveFailed);
    } finally {
      setMemberPolicyBusy(false);
    }
  }

  async function selectTeam(teamId: string) {
    if (!teamId) {
      return;
    }
    setSelectingTeamId(teamId);
    setActionError(null);
    try {
      const response = await fetch(`${API_URL}/auth/team`, {
        method: "POST",
        credentials: "include",
        headers: {
          "Content-Type": "application/json",
          "X-CSRF-Token": cookieValue("rembly_csrf") ?? "",
        },
        body: JSON.stringify({ teamId }),
      });
      if (!response.ok) {
        setActionError(messages.teamSelectFailed);
        return;
      }
      const result = (await response.json()) as { teamId: string };
      setAvailableTeams((current) =>
        current.map((option) => ({ ...option, selected: option.id === result.teamId })),
      );
      setUser((current) =>
        current ? { ...current, teamIds: [result.teamId] } : current,
      );
      if (user) {
        setTeams((current) =>
          current.map((team) => {
            const members = team.memberIds.filter((id) => id !== user.id);
            return team.id === result.teamId
              ? { ...team, memberIds: [...members, user.id] }
              : { ...team, memberIds: members };
          }),
        );
      }
    } catch {
      setActionError(messages.teamSelectFailed);
    } finally {
      setSelectingTeamId(null);
    }
  }

  async function signOut() {
    setSigningOut(true);
    setLogoutError(null);
    try {
      const response = await fetch(`${API_URL}/auth/logout`, {
        method: "POST",
        credentials: "include",
        headers: { "X-CSRF-Token": cookieValue("rembly_csrf") ?? "" },
      });
      if (!response.ok) {
        setLogoutError(messages.signOutFailed);
        return;
      }
      window.location.replace(`/${locale}/sign-in`);
    } catch {
      setLogoutError(messages.signOutFailed);
    } finally {
      setSigningOut(false);
    }
  }

  const pendingUsers = users.filter((member) => !member.active);
  const activeUsers = users.filter((member) => member.active);
  const memberQuery = memberSearch.trim().toLocaleLowerCase();
  const filteredMembers = activeUsers.filter((member) => {
    const matchesSearch =
      memberQuery.length === 0 || member.email.toLocaleLowerCase().includes(memberQuery);
    const matchesRole =
      memberRoleFilter === "all" || member.roles.includes(memberRoleFilter);
    return matchesSearch && matchesRole;
  });
  const memberPageCount = Math.max(1, Math.ceil(filteredMembers.length / MEMBER_PAGE_SIZE));
  const currentMemberPage = Math.min(memberPage, memberPageCount);
  const memberRangeStart =
    filteredMembers.length === 0 ? 0 : (currentMemberPage - 1) * MEMBER_PAGE_SIZE + 1;
  const memberRangeEnd = Math.min(
    currentMemberPage * MEMBER_PAGE_SIZE,
    filteredMembers.length,
  );
  const pagedMembers = filteredMembers.slice(
    (currentMemberPage - 1) * MEMBER_PAGE_SIZE,
    currentMemberPage * MEMBER_PAGE_SIZE,
  );
  const policyMember = activeUsers.find((member) => member.id === policyMemberId) ?? null;
  const roleToggleClass = (active: boolean, locked: boolean) =>
    `h-7 w-9 rounded-lg border text-xs font-bold transition disabled:cursor-not-allowed disabled:opacity-50 ${
      active
        ? "border-[var(--primary)] bg-[var(--primary)] text-white"
        : `border-slate-200 bg-white text-slate-400 ${
            locked ? "" : "hover:border-[var(--primary)] hover:text-[var(--primary)]"
          }`
    }`;
  const roleBadgeClass =
    "rounded-full bg-[var(--primary)]/10 px-2.5 py-1 text-[10px] font-bold uppercase tracking-wide text-[var(--primary)]";

  return (
    <AppShell
      activeNav="settings"
      breadcrumb={messages.sidebarSettings}
      locale={locale}
      messages={messages}
      onSelectTeam={selectTeam}
      onSignOut={signOut}
      selectingTeamId={selectingTeamId}
      signingOut={signingOut}
      teams={availableTeams}
      user={user}
    >
      {state === "loading" ? (
        <p className="text-sm text-slate-500">{messages.loadingDashboard}</p>
      ) : null}

      {state === "expired" ? (
        <div className="space-y-4 rounded-2xl bg-white p-8 shadow-sm">
          <p>{messages.sessionExpired}</p>
          <Link
            className="inline-block rounded-xl bg-[var(--primary)] px-5 py-3 font-semibold text-white"
            href={`/${locale}/sign-in`}
          >
            {messages.signIn}
          </Link>
        </div>
      ) : null}

      {state === "ready" && user ? (
        <>
          <div className="flex flex-wrap items-end justify-between gap-3">
            <div>
              <h1 className="text-2xl font-bold tracking-[-0.02em] text-slate-900">
                {messages.sidebarSettings}
              </h1>
              <p className="mt-1 text-sm text-slate-500">{messages.settingsSubtitle}</p>
            </div>
            <Link
              className="rounded-lg border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-slate-600 transition hover:border-[var(--primary)] hover:text-[var(--primary)]"
              href={`/${locale}/dashboard`}
            >
              ← {messages.settingsBack}
            </Link>
          </div>

          {pendingUsers.length > 0 ? (
            <section className="rounded-2xl border border-amber-200 bg-white p-6 shadow-sm">
              <h2 className="text-base font-bold text-slate-900">
                {messages.pendingApprovalsTitle} ({pendingUsers.length})
              </h2>
              <ul className="mt-4 divide-y divide-slate-100">
                {pendingUsers.map((member) => (
                  <li className="flex items-center justify-between gap-3 py-3" key={member.id}>
                    <div className="flex items-center gap-3">
                      <span className="grid h-8 w-8 shrink-0 place-items-center rounded-full bg-amber-100 text-[10px] font-bold text-amber-700">
                        {initials(member.email)}
                      </span>
                      <div className="min-w-0">
                        <p className="truncate text-sm font-semibold text-slate-800">
                          {member.email}
                        </p>
                        <div className="mt-1 flex flex-wrap gap-1.5">
                          {member.roles.map((role) => (
                            <span className={roleBadgeClass} key={role}>
                              {roleLabel(role, messages)}
                            </span>
                          ))}
                        </div>
                      </div>
                    </div>
                    <button
                      className="rounded-lg bg-[var(--primary)] px-3 py-1.5 text-[11px] font-bold text-white disabled:opacity-60"
                      disabled={approvingId === member.id}
                      onClick={() => approveUser(member.id)}
                      type="button"
                    >
                      {approvingId === member.id ? messages.approving : messages.approve}
                    </button>
                  </li>
                ))}
              </ul>
            </section>
          ) : null}

          <section className="rounded-2xl border border-slate-200/70 bg-white p-6 shadow-sm">
            <div className="flex flex-wrap items-end justify-between gap-3">
              <div>
                <h2 className="text-base font-bold text-slate-900">
                  {messages.membersTitle}
                </h2>
                <p className="mt-1 text-xs text-slate-500">
                  {activeUsers.length}{" "}
                  {activeUsers.length === 1 ? messages.memberSingular : messages.memberPlural}
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <input
                  aria-label={messages.memberSearchPlaceholder}
                  className="w-56 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                  onChange={(event) => {
                    setMemberSearch(event.target.value);
                    setMemberPage(1);
                  }}
                  placeholder={messages.memberSearchPlaceholder}
                  type="search"
                  value={memberSearch}
                />
                <select
                  aria-label={messages.memberRoleFilter}
                  className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                  onChange={(event) => {
                    setMemberRoleFilter(event.target.value);
                    setMemberPage(1);
                  }}
                  value={memberRoleFilter}
                >
                  <option value="all">{messages.memberRoleFilterAll}</option>
                  <option value="admin">{messages.roleAdmin}</option>
                  <option value="reviewer">{messages.roleReviewer}</option>
                  <option value="employee">{messages.roleEmployee}</option>
                </select>
              </div>
            </div>
            <p className="mt-3 text-xs text-slate-500">{messages.roleMatrixHint}</p>
            {policyFeedbackId ? (
              <p aria-live="polite" className="mt-2 text-xs font-semibold text-[var(--primary)]">
                {messages.memberPolicySaved}
              </p>
            ) : null}
            {filteredMembers.length === 0 ? (
              <p className="mt-6 text-sm text-slate-500">{messages.memberEmpty}</p>
            ) : (
              <div className="mt-3 overflow-x-auto">
                <table className="w-full min-w-[760px] text-left text-sm">
                  <thead className="border-b border-slate-200 align-top">
                    <tr>
                      <th className="px-3 py-2 text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                        {messages.roleMemberColumn}
                      </th>
                      {[
                        [messages.roleAdmin, messages.roleAdminHint],
                        [messages.roleReviewer, messages.roleReviewerHint],
                        [messages.roleEmployee, messages.roleEmployeeHint],
                      ].map(([label, hint]) => (
                        <th className="w-40 px-3 py-2 text-center" key={label}>
                          <span className="block text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                            {label}
                          </span>
                          <span className="mt-0.5 block text-[10px] font-normal leading-snug text-slate-400">
                            {hint}
                          </span>
                        </th>
                      ))}
                      <th className="w-28 px-3 py-2 text-right text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                        {messages.actions}
                      </th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 text-slate-600">
                    {pagedMembers.map((member) => {
                      const isAdminMember = member.roles.includes("admin");
                      const policySummary: string[] = [];
                      if (member.spendingLimit && member.spendingPeriodDays) {
                        policySummary.push(
                          `${member.spendingLimit} / ${member.spendingPeriodDays} ${messages.daysShort}`,
                        );
                      }
                      if (member.allowedCategoryIds && member.allowedCategoryIds.length > 0) {
                        policySummary.push(
                          `${messages.allowedCategories} : ${member.allowedCategoryIds.length}`,
                        );
                      }
                      return (
                        <tr key={member.id}>
                          <td className="px-3 py-2">
                            <p className="truncate font-medium text-slate-700">
                              {member.email}
                            </p>
                            {policySummary.length > 0 ? (
                              <p className="mt-0.5 text-[11px] text-slate-400">
                                {policySummary.join(" · ")}
                              </p>
                            ) : null}
                          </td>
                          <td className="px-3 py-2 text-center">
                            <span
                              className={`inline-grid h-7 w-9 place-items-center rounded-lg border text-xs font-bold ${
                                isAdminMember
                                  ? "border-[var(--primary)] bg-[var(--primary)] text-white"
                                  : "border-slate-200 bg-white text-slate-300"
                              }`}
                            >
                              {isAdminMember ? "✓" : "—"}
                            </span>
                          </td>
                          {(["reviewer", "employee"] as const).map((role) => {
                            const hasRole = member.roles.includes(role);
                            const otherRole = role === "reviewer" ? "employee" : "reviewer";
                            const keepsLastRole =
                              hasRole &&
                              !member.roles.includes(otherRole) &&
                              !isAdminMember;
                            return (
                              <td className="px-3 py-2 text-center" key={role}>
                                <button
                                  aria-label={`${member.email} · ${roleLabel(role, messages)}`}
                                  aria-pressed={hasRole}
                                  className={roleToggleClass(
                                    hasRole,
                                    isAdminMember || keepsLastRole,
                                  )}
                                  disabled={
                                    isAdminMember ||
                                    keepsLastRole ||
                                    roleBusyId === member.id
                                  }
                                  onClick={() => toggleRole(member, role)}
                                  title={keepsLastRole ? messages.roleRequired : undefined}
                                  type="button"
                                >
                                  {hasRole ? "✓" : "—"}
                                </button>
                              </td>
                            );
                          })}
                          <td className="px-3 py-2 text-right">
                            {isAdminMember ? (
                              <span className="text-slate-300">—</span>
                            ) : (
                              <button
                                className="rounded-lg border border-slate-200 px-2.5 py-1.5 text-[11px] font-semibold text-slate-600 transition hover:border-[var(--primary)] hover:text-[var(--primary)]"
                                onClick={() => startEditPolicy(member)}
                                type="button"
                              >
                                {messages.memberPolicy}
                              </button>
                            )}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
            {filteredMembers.length > MEMBER_PAGE_SIZE ? (
              <div className="mt-4 flex items-center justify-between gap-3 text-xs text-slate-500">
                <span>
                  {memberRangeStart}–{memberRangeEnd} / {filteredMembers.length}
                </span>
                <div className="flex items-center gap-2">
                  <button
                    className="rounded-lg border border-slate-200 px-2.5 py-1.5 font-semibold text-slate-600 transition hover:border-[var(--primary)] hover:text-[var(--primary)] disabled:opacity-50"
                    disabled={currentMemberPage <= 1}
                    onClick={() => setMemberPage(currentMemberPage - 1)}
                    type="button"
                  >
                    {messages.previousPage}
                  </button>
                  <button
                    className="rounded-lg border border-slate-200 px-2.5 py-1.5 font-semibold text-slate-600 transition hover:border-[var(--primary)] hover:text-[var(--primary)] disabled:opacity-50"
                    disabled={currentMemberPage >= memberPageCount}
                    onClick={() => setMemberPage(currentMemberPage + 1)}
                    type="button"
                  >
                    {messages.nextPage}
                  </button>
                </div>
              </div>
            ) : null}
          </section>

          <section className="rounded-2xl border border-slate-200/70 bg-white p-6 shadow-sm">
              <div className="flex items-center justify-between gap-3">
                <h2 className="text-base font-bold text-slate-900">{messages.teamsAndDepartments}</h2>
                <button
                  className="rounded-lg border border-slate-200 px-3 py-1.5 text-[11px] font-semibold text-slate-600 transition hover:border-[var(--primary)] hover:text-[var(--primary)]"
                  onClick={() => setShowAddTeam((value) => !value)}
                  type="button"
                >
                  + {messages.createTeam}
                </button>
              </div>

              {showAddTeam ? (
                <form className="mt-4 flex flex-wrap gap-2 rounded-xl bg-slate-50 p-3" onSubmit={addTeam}>
                  <input
                    className="min-w-0 flex-1 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                    onChange={(event) => setTeamName(event.target.value)}
                    placeholder={messages.addTeamPlaceholder}
                    required
                    value={teamName}
                  />
                  <button
                    className="rounded-lg bg-[var(--primary)] px-3 py-2 text-xs font-bold text-white disabled:opacity-60"
                    disabled={addTeamBusy}
                    type="submit"
                  >
                    {messages.add}
                  </button>
                  <button
                    className="rounded-lg border border-slate-300 px-3 py-2 text-xs font-semibold text-slate-600"
                    onClick={() => setShowAddTeam(false)}
                    type="button"
                  >
                    {messages.cancel}
                  </button>
                </form>
              ) : null}

              {teams.length === 0 ? (
                <p className="mt-4 text-sm text-slate-400">{messages.noTeams}</p>
              ) : (
                <ul className="mt-4 space-y-3">
                  {teams.map((team, index) => (
                    <li
                      className="flex items-center justify-between gap-3 rounded-xl border border-slate-100 p-3"
                      key={team.id}
                    >
                      <div>
                        <p className="text-sm font-semibold text-slate-800">{team.name}</p>
                        <p className="mt-1 text-[11px] text-slate-400">
                          {messages.membersLabel} : {team.memberIds.length}
                          {" • "}
                          {messages.managersLabel} : {team.managerIds.length}
                        </p>
                      </div>
                      {index === 0 ? (
                        <span className="rounded-full bg-[#e8f6ee] px-2.5 py-1 text-[10px] font-semibold text-[var(--primary)]">
                          {messages.mainTeam}
                        </span>
                      ) : null}
                    </li>
                  ))}
                </ul>
              )}
              <p className="mt-4 flex items-center gap-1.5 border-t border-slate-100 pt-3 text-[11px] text-slate-500">
                <span className="text-[var(--primary)]">✓</span>
                {messages.approvalFlowActive}
              </p>
            </section>

          <section className="rounded-2xl border border-slate-200/70 bg-white p-6 shadow-sm">
            <h2 className="text-base font-bold text-slate-900">{messages.expensePolicy}</h2>
            <form className="mt-4 space-y-4" onSubmit={savePolicy}>
              <div className="grid gap-4 sm:grid-cols-2">
                <label className="block text-xs font-semibold text-slate-600">
                  {messages.defaultCurrency}
                  <select
                    className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-normal text-slate-800"
                    onChange={(event) => setPolicyCurrency(event.target.value)}
                    value={policyCurrency}
                  >
                    {CURRENCIES.map((currency) => (
                      <option key={currency} value={currency}>
                        {currency}
                      </option>
                    ))}
                  </select>
                </label>
                <label className="block text-xs font-semibold text-slate-600">
                  {messages.companyCountry}
                  <input
                    className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-normal uppercase text-slate-800"
                    maxLength={2}
                    onChange={(event) => setPolicyCountry(event.target.value.toUpperCase())}
                    placeholder={messages.countryPlaceholder}
                    required
                    value={policyCountry}
                  />
                </label>
              </div>
              <label className="flex items-start gap-3 rounded-xl border border-slate-100 p-3">
                <input
                  checked={policyForeignCurrency}
                  className="mt-0.5 h-4 w-4"
                  onChange={(event) => setPolicyForeignCurrency(event.target.checked)}
                  type="checkbox"
                />
                <span>
                  <span className="block text-xs font-semibold text-slate-700">
                    {messages.allowForeignCurrency}
                  </span>
                  <span className="mt-0.5 block text-[11px] text-slate-500">
                    {messages.allowForeignCurrencyHint}
                  </span>
                </span>
              </label>
              <label className="flex items-start gap-3 rounded-xl border border-slate-100 p-3">
                <input
                  checked={policyInternational}
                  className="mt-0.5 h-4 w-4"
                  onChange={(event) => setPolicyInternational(event.target.checked)}
                  type="checkbox"
                />
                <span>
                  <span className="block text-xs font-semibold text-slate-700">
                    {messages.allowInternationalExpenses}
                  </span>
                  <span className="mt-0.5 block text-[11px] text-slate-500">
                    {messages.allowInternationalExpensesHint}
                  </span>
                </span>
              </label>
              <div className="flex items-center justify-end gap-3">
                {policySaved ? (
                  <span className="text-xs font-semibold text-[var(--primary)]">
                    {messages.policySaved}
                  </span>
                ) : null}
                <button
                  className="rounded-lg bg-[var(--primary)] px-4 py-2 text-xs font-bold text-white disabled:opacity-60"
                  disabled={policySaving}
                  type="submit"
                >
                  {policySaving ? messages.saving : messages.save}
                </button>
              </div>
            </form>
          </section>

          <section className="rounded-2xl border border-slate-200/70 bg-white p-6 shadow-sm">
            <h2 className="text-base font-bold text-slate-900">{messages.llmTitle}</h2>
            <p className="mt-1 text-xs text-slate-500">{messages.llmHint}</p>
            <form className="mt-4 space-y-4" onSubmit={saveLlm}>
              <label className="block text-xs font-semibold text-slate-600">
                {messages.llmModel}
                <input
                  className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-normal text-slate-800"
                  maxLength={120}
                  onChange={(event) => setLlmModel(event.target.value)}
                  placeholder={messages.llmModelPlaceholder}
                  value={llmModel}
                />
              </label>
              <div className="grid gap-4 sm:grid-cols-2">
                <label className="block text-xs font-semibold text-slate-600">
                  {messages.llmApiKey}
                  <input
                    autoComplete="off"
                    className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-normal text-slate-800"
                    maxLength={400}
                    onChange={(event) => setLlmApiKey(event.target.value)}
                    placeholder={llmApiKeyHint ?? messages.llmApiKeyPlaceholder}
                    type="password"
                    value={llmApiKey}
                  />
                  {llmApiKeyHint ? (
                    <span className="mt-1 block text-[11px] font-normal text-slate-400">
                      {messages.llmApiKeyHint}
                    </span>
                  ) : null}
                </label>
                <label className="block text-xs font-semibold text-slate-600">
                  {messages.llmApiBase}
                  <input
                    className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-normal text-slate-800"
                    maxLength={400}
                    onChange={(event) => setLlmApiBase(event.target.value)}
                    placeholder={messages.llmApiBasePlaceholder}
                    value={llmApiBase}
                  />
                </label>
              </div>
              {llmTestResult ? (
                <p
                  aria-live="polite"
                  className={`rounded-lg border px-3 py-2 text-xs ${
                    llmTestResult.ok
                      ? "border-emerald-200 bg-emerald-50 text-emerald-800"
                      : "border-red-200 bg-red-50 text-red-700"
                  }`}
                >
                  <span className="font-semibold">
                    {llmTestResult.ok ? messages.llmTestOk : messages.llmTestFailed}
                  </span>
                  {llmTestResult.model ? ` · ${llmTestResult.model}` : ""} — {llmTestResult.detail}
                </p>
              ) : null}
              <div className="flex flex-wrap items-center justify-end gap-3">
                {llmSaved ? (
                  <span className="text-xs font-semibold text-[var(--primary)]">
                    {messages.llmSaved}
                  </span>
                ) : null}
                {llmApiKeyHint ? (
                  <button
                    className="rounded-lg border border-slate-200 px-3 py-2 text-xs font-semibold text-slate-600 transition hover:border-red-300 hover:text-red-600 disabled:opacity-60"
                    disabled={llmBusy}
                    onClick={clearLlmKey}
                    type="button"
                  >
                    {messages.llmClearKey}
                  </button>
                ) : null}
                <button
                  className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-700 disabled:opacity-60"
                  disabled={llmTesting || llmModel.trim().length === 0}
                  onClick={testLlm}
                  type="button"
                >
                  {llmTesting ? messages.llmTesting : messages.llmTest}
                </button>
                <button
                  className="rounded-lg bg-[var(--primary)] px-4 py-2 text-xs font-bold text-white disabled:opacity-60"
                  disabled={llmBusy}
                  type="submit"
                >
                  {llmBusy ? messages.saving : messages.llmSave}
                </button>
              </div>
            </form>
          </section>

          <section className="rounded-2xl border border-slate-200/70 bg-white p-6 shadow-sm">
            <div className="flex items-center justify-between gap-3">
              <h2 className="text-base font-bold text-slate-900">{messages.expenseCategories}</h2>
              <button
                className="rounded-lg border border-slate-200 px-3 py-1.5 text-[11px] font-semibold text-slate-600 transition hover:border-[var(--primary)] hover:text-[var(--primary)]"
                onClick={() => setShowAddCategory((value) => !value)}
                type="button"
              >
                + {messages.addCategory}
              </button>
            </div>

            {showAddCategory ? (
              <form className="mt-4 space-y-3 rounded-xl bg-slate-50 p-3" onSubmit={addCategory}>
                <div className="flex flex-wrap gap-2">
                  <input
                    className="min-w-0 flex-1 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                    maxLength={80}
                    onChange={(event) => setCategoryName(event.target.value)}
                    placeholder={messages.categoryNamePlaceholder}
                    required
                    value={categoryName}
                  />
                  <input
                    className="w-40 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                    inputMode="decimal"
                    onChange={(event) => setCategoryMax(event.target.value)}
                    placeholder={messages.maxAmount}
                    value={categoryMax}
                  />
                </div>
                <label className="block text-xs font-semibold text-slate-600">
                  {messages.categoryDescription}
                  <textarea
                    className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-normal text-slate-800"
                    maxLength={2000}
                    onChange={(event) => setCategoryDescription(event.target.value)}
                    placeholder={messages.categoryDescriptionPlaceholder}
                    rows={3}
                    value={categoryDescription}
                  />
                </label>
                <p className="text-[11px] text-slate-400">{messages.categoryDescriptionHint}</p>
                <div className="grid gap-2 sm:grid-cols-2">
                  <label className="block text-xs font-semibold text-slate-600">
                    {messages.periodMaxAmount}
                    <input
                      className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-normal"
                      inputMode="decimal"
                      onChange={(event) => setCategoryPeriodMax(event.target.value)}
                      placeholder="0.00"
                      value={categoryPeriodMax}
                    />
                  </label>
                  <label className="block text-xs font-semibold text-slate-600">
                    {messages.periodDays}
                    <input
                      className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-normal"
                      max={366}
                      min={1}
                      onChange={(event) => setCategoryPeriodDays(event.target.value)}
                      type="number"
                      value={categoryPeriodDays}
                    />
                  </label>
                </div>
                <label className="flex items-center gap-2 text-xs font-semibold text-slate-600">
                  <input
                    checked={categoryRequiresReceipt}
                    className="h-4 w-4"
                    onChange={(event) => setCategoryRequiresReceipt(event.target.checked)}
                    type="checkbox"
                  />
                  {messages.requiresReceipt}
                </label>
                <div className="flex justify-end gap-2">
                  <button
                    className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-600"
                    onClick={() => setShowAddCategory(false)}
                    type="button"
                  >
                    {messages.cancel}
                  </button>
                  <button
                    className="rounded-lg bg-[var(--primary)] px-3 py-2 text-xs font-bold text-white disabled:opacity-60"
                    disabled={addCategoryBusy}
                    type="submit"
                  >
                    {messages.add}
                  </button>
                </div>
              </form>
            ) : null}

            {categories.length === 0 ? (
              <p className="mt-4 text-sm text-slate-400">{messages.noCategories}</p>
            ) : (
              <ul className="mt-4 divide-y divide-slate-100">
                {categories.map((category) =>
                  editingCategoryId === category.id ? (
                    <li key={category.id}>
                      <form
                        className="my-3 space-y-3 rounded-xl bg-slate-50 p-3"
                        onSubmit={(event) => saveCategory(event, category.id)}
                      >
                        <div className="flex flex-wrap gap-2">
                          <input
                            className="min-w-0 flex-1 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                            maxLength={80}
                            onChange={(event) => setEditCategoryName(event.target.value)}
                            placeholder={messages.categoryNamePlaceholder}
                            required
                            value={editCategoryName}
                          />
                          <input
                            className="w-40 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                            inputMode="decimal"
                            onChange={(event) => setEditCategoryMax(event.target.value)}
                            placeholder={messages.maxAmount}
                            value={editCategoryMax}
                          />
                        </div>
                        <label className="block text-xs font-semibold text-slate-600">
                          {messages.categoryDescription}
                          <textarea
                            className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-normal text-slate-800"
                            maxLength={2000}
                            onChange={(event) =>
                              setEditCategoryDescription(event.target.value)
                            }
                            placeholder={messages.categoryDescriptionPlaceholder}
                            rows={3}
                            value={editCategoryDescription}
                          />
                        </label>
                        <p className="text-[11px] text-slate-400">
                          {messages.categoryDescriptionHint}
                        </p>
                        <div className="grid gap-2 sm:grid-cols-2">
                          <label className="block text-xs font-semibold text-slate-600">
                            {messages.periodMaxAmount}
                            <input
                              className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-normal"
                              inputMode="decimal"
                              onChange={(event) => setEditCategoryPeriodMax(event.target.value)}
                              placeholder="0.00"
                              value={editCategoryPeriodMax}
                            />
                          </label>
                          <label className="block text-xs font-semibold text-slate-600">
                            {messages.periodDays}
                            <input
                              className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-normal"
                              max={366}
                              min={1}
                              onChange={(event) => setEditCategoryPeriodDays(event.target.value)}
                              type="number"
                              value={editCategoryPeriodDays}
                            />
                          </label>
                        </div>
                        <label className="flex items-center gap-2 text-xs font-semibold text-slate-600">
                          <input
                            checked={editCategoryRequiresReceipt}
                            className="h-4 w-4"
                            onChange={(event) =>
                              setEditCategoryRequiresReceipt(event.target.checked)
                            }
                            type="checkbox"
                          />
                          {messages.requiresReceipt}
                        </label>
                        <div className="flex justify-end gap-2">
                          <button
                            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-600"
                            onClick={() => setEditingCategoryId(null)}
                            type="button"
                          >
                            {messages.cancel}
                          </button>
                          <button
                            className="rounded-lg bg-[var(--primary)] px-3 py-2 text-xs font-bold text-white disabled:opacity-60"
                            disabled={savingCategory}
                            type="submit"
                          >
                            {savingCategory ? messages.saving : messages.save}
                          </button>
                        </div>
                      </form>
                    </li>
                  ) : (
                    <li className="flex items-center justify-between gap-3 py-3" key={category.id}>
                      <div className="min-w-0">
                        <p className="text-sm font-semibold text-slate-800">{category.name}</p>
                        {category.description ? (
                          <p className="mt-0.5 line-clamp-2 whitespace-pre-line text-[11px] text-slate-500">
                            {category.description}
                          </p>
                        ) : null}
                        <p className="mt-0.5 text-[11px] text-slate-400">
                          {category.requiresReceipt ? messages.requiresReceipt : "—"}
                          {category.maxAmount
                            ? ` · ${messages.maxAmount} : ${category.maxAmount}`
                            : ""}
                        </p>
                      </div>
                      <div className="flex shrink-0 items-center gap-2">
                        <span
                          className={`rounded-full px-2.5 py-1 text-[10px] font-semibold ${
                            category.active
                              ? "bg-[#e8f6ee] text-[var(--primary)]"
                              : "bg-slate-100 text-slate-500"
                          }`}
                        >
                          {category.active ? messages.activeLabel : messages.inactiveLabel}
                        </span>
                        <button
                          className="rounded-lg border border-slate-200 px-2.5 py-1.5 text-[11px] font-semibold text-slate-600 transition hover:border-[var(--primary)] hover:text-[var(--primary)]"
                          onClick={() => startEditCategory(category)}
                          type="button"
                        >
                          {messages.edit}
                        </button>
                        <button
                          className="rounded-lg border border-slate-200 px-2.5 py-1.5 text-[11px] font-semibold text-slate-600 transition hover:border-[var(--primary)] hover:text-[var(--primary)] disabled:opacity-60"
                          disabled={togglingCategoryId === category.id}
                          onClick={() => toggleCategory(category)}
                          type="button"
                        >
                          {category.active ? messages.deactivate : messages.activate}
                        </button>
                      </div>
                    </li>
                  ),
                )}
              </ul>
            )}
          </section>

          <section className="rounded-2xl border border-slate-200/70 bg-white p-6 shadow-sm">
            <div className="flex items-center justify-between gap-3">
              <h2 className="text-base font-bold text-slate-900">{messages.mileageRatesTitle}</h2>
              <button
                className="rounded-lg border border-slate-200 px-3 py-1.5 text-[11px] font-semibold text-slate-600 transition hover:border-[var(--primary)] hover:text-[var(--primary)]"
                onClick={() => setShowAddRate((value) => !value)}
                type="button"
              >
                + {messages.add}
              </button>
            </div>
            {showAddRate ? (
              <form className="mt-4 flex flex-wrap gap-2 rounded-xl bg-slate-50 p-3" onSubmit={addRate}>
                <input
                  className="min-w-0 flex-1 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                  maxLength={80}
                  onChange={(event) => setRateName(event.target.value)}
                  placeholder={messages.mileageRateNamePlaceholder}
                  required
                  value={rateName}
                />
                <input
                  className="w-36 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                  inputMode="decimal"
                  onChange={(event) => setRatePerKm(event.target.value)}
                  placeholder={messages.mileageRatePerKm}
                  required
                  value={ratePerKm}
                />
                <button
                  className="rounded-lg bg-[var(--primary)] px-3 py-2 text-xs font-bold text-white disabled:opacity-60"
                  disabled={addRateBusy}
                  type="submit"
                >
                  {messages.add}
                </button>
                <button
                  className="rounded-lg border border-slate-300 px-3 py-2 text-xs font-semibold text-slate-600"
                  onClick={() => setShowAddRate(false)}
                  type="button"
                >
                  {messages.cancel}
                </button>
              </form>
            ) : null}
            {mileageRates.length === 0 ? (
              <p className="mt-4 text-sm text-slate-400">{messages.noMileageRates}</p>
            ) : (
              <ul className="mt-4 divide-y divide-slate-100">
                {mileageRates.map((rate) =>
                  editingRateId === rate.id ? (
                    <li key={rate.id}>
                      <form
                        className="my-3 flex flex-wrap gap-2 rounded-xl bg-slate-50 p-3"
                        onSubmit={(event) => saveRate(event, rate.id)}
                      >
                        <input
                          className="min-w-0 flex-1 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                          maxLength={80}
                          onChange={(event) => setEditRateName(event.target.value)}
                          required
                          value={editRateName}
                        />
                        <input
                          className="w-36 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                          inputMode="decimal"
                          onChange={(event) => setEditRatePerKm(event.target.value)}
                          required
                          value={editRatePerKm}
                        />
                        <button
                          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-600"
                          onClick={() => setEditingRateId(null)}
                          type="button"
                        >
                          {messages.cancel}
                        </button>
                        <button
                          className="rounded-lg bg-[var(--primary)] px-3 py-2 text-xs font-bold text-white disabled:opacity-60"
                          disabled={rateBusyId === rate.id}
                          type="submit"
                        >
                          {messages.save}
                        </button>
                      </form>
                    </li>
                  ) : (
                    <li className="flex items-center justify-between gap-3 py-3" key={rate.id}>
                      <div>
                        <p className="text-sm font-semibold text-slate-800">{rate.name}</p>
                        <p className="mt-0.5 text-[11px] text-slate-500">
                          {rate.ratePerKm} / km
                        </p>
                      </div>
                      <div className="flex items-center gap-2">
                        <button
                          className="rounded-lg border border-slate-200 px-2.5 py-1.5 text-[11px] font-semibold text-slate-600 transition hover:border-[var(--primary)] hover:text-[var(--primary)]"
                          onClick={() => startEditRate(rate)}
                          type="button"
                        >
                          {messages.edit}
                        </button>
                        <button
                          className="rounded-lg border border-slate-200 px-2.5 py-1.5 text-[11px] font-semibold text-slate-600 transition hover:border-[var(--primary)] hover:text-[var(--primary)] disabled:opacity-60"
                          disabled={rateBusyId === rate.id}
                          onClick={() => toggleRate(rate)}
                          type="button"
                        >
                          {messages.deactivate}
                        </button>
                      </div>
                    </li>
                  ),
                )}
              </ul>
            )}
          </section>

          {policyMember ? (
            <Modal
              closeLabel={messages.close}
              onClose={() => setPolicyMemberId(null)}
              size="lg"
              title={`${messages.memberPolicy} · ${policyMember.email}`}
            >
              <form
                className="space-y-3"
                onSubmit={(event) => saveMemberPolicy(event, policyMember.id)}
              >
                <div className="grid gap-3 sm:grid-cols-2">
                  <label className="block text-xs font-semibold text-slate-600">
                    {messages.spendingLimit}
                    <input
                      className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-normal"
                      inputMode="decimal"
                      onChange={(event) => setPolicyLimit(event.target.value)}
                      placeholder="0.00"
                      value={policyLimit}
                    />
                  </label>
                  <label className="block text-xs font-semibold text-slate-600">
                    {messages.spendingPeriodDays}
                    <input
                      className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-normal"
                      max={366}
                      min={1}
                      onChange={(event) => setPolicyPeriodDays(event.target.value)}
                      type="number"
                      value={policyPeriodDays}
                    />
                  </label>
                </div>
                <div>
                  <p className="text-xs font-semibold text-slate-600">
                    {messages.allowedCategories}
                  </p>
                  <p className="text-[11px] text-slate-400">
                    {messages.allowedCategoriesHint}
                  </p>
                  <div className="mt-2 flex flex-wrap gap-2">
                    {categories.map((category) => {
                      const selected = policyCategories.includes(category.id);
                      return (
                        <button
                          className={`rounded-full border px-2.5 py-1 text-[11px] font-semibold transition ${
                            selected
                              ? "border-[var(--primary)] bg-[var(--primary)] text-white"
                              : "border-slate-200 bg-white text-slate-600"
                          }`}
                          key={category.id}
                          onClick={() =>
                            setPolicyCategories((current) =>
                              selected
                                ? current.filter((id) => id !== category.id)
                                : [...current, category.id],
                            )
                          }
                          type="button"
                        >
                          {category.name}
                        </button>
                      );
                    })}
                  </div>
                </div>
                <div className="grid gap-3 sm:grid-cols-2">
                  <label className="block text-xs font-semibold text-slate-600">
                    {messages.foreignCurrencyMode}
                    <select
                      className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-normal"
                      onChange={(event) =>
                        setMemberPolicyForeign(
                          event.target.value as "inherit" | "allow" | "block",
                        )
                      }
                      value={memberPolicyForeign}
                    >
                      <option value="inherit">{messages.modeInherit}</option>
                      <option value="allow">{messages.modeAllow}</option>
                      <option value="block">{messages.modeBlock}</option>
                    </select>
                  </label>
                  <label className="block text-xs font-semibold text-slate-600">
                    {messages.internationalMode}
                    <select
                      className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-normal"
                      onChange={(event) =>
                        setMemberPolicyInternational(
                          event.target.value as "inherit" | "allow" | "block",
                        )
                      }
                      value={memberPolicyInternational}
                    >
                      <option value="inherit">{messages.modeInherit}</option>
                      <option value="allow">{messages.modeAllow}</option>
                      <option value="block">{messages.modeBlock}</option>
                    </select>
                  </label>
                </div>
                <div className="flex justify-end gap-2">
                  <button
                    className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-600"
                    onClick={() => setPolicyMemberId(null)}
                    type="button"
                  >
                    {messages.cancel}
                  </button>
                  <button
                    className="rounded-lg bg-[var(--primary)] px-3 py-2 text-xs font-bold text-white disabled:opacity-60"
                    disabled={memberPolicyBusy}
                    type="submit"
                  >
                    {memberPolicyBusy ? messages.saving : messages.save}
                  </button>
                </div>
              </form>
            </Modal>
          ) : null}

          {actionError ? (
            <p aria-live="polite" className="text-sm font-semibold text-red-700">
              {actionError}
            </p>
          ) : null}

          {logoutError ? (
            <p aria-live="polite" className="text-sm font-semibold text-red-700">
              {logoutError}
            </p>
          ) : null}
        </>
      ) : null}
    </AppShell>
  );
}
