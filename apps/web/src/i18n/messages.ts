export const locales = ["en", "fr"] as const;
export type Locale = (typeof locales)[number];

export function isLocale(value: string | undefined): value is Locale {
  return locales.includes(value as Locale);
}

const messages = {
  en: {
    language: "Language",
    eyebrow: "Configure. Upload. Confirm.",
    heading: "Expenses that stay human.",
    description:
      "Rembly gives each company its own process while keeping employees, managers, and finance in control of every decision.",
    foundation: "Foundation ready",
    flow: [
      "Upload a receipt",
      "Review model suggestions",
      "Approve with company rules",
      "Pay and export",
    ],
    privacy: "Self-hosted. Tenant-isolated. Open source.",
    api: "API reference",
    offlineHeading: "You are offline",
    offlineDescription:
      "Reconnect to continue. Receipts and financial data are not cached on this device.",
    signIn: "Sign in",
    signInEyebrow: "Company workspace",
    signInHeading: "Welcome back.",
    signInDescription: "Use the organization slug and account provided by your administrator.",
    organization: "Organization slug",
    email: "Email address",
    password: "Password",
    signingIn: "Signing in…",
    loginFailed: "The organization, email, or password is incorrect.",
    rateLimited: "Too many sign-in attempts. Wait before trying again.",
    account: "Account",
    signedInAs: "Signed in as",
    roles: "Roles",
    organizationLabel: "Organization",
    signOut: "Sign out",
    signOutFailed: "Sign-out failed. Try again.",
    loadingAccount: "Loading your account…",
    sessionExpired: "Your session has expired. Sign in again.",
  },
  fr: {
    language: "Langue",
    eyebrow: "Configurez. Déposez. Confirmez.",
    heading: "Des frais qui restent humains.",
    description:
      "Rembly adapte le parcours à chaque entreprise tout en laissant les employés, managers et finances maîtres de chaque décision.",
    foundation: "Socle prêt",
    flow: [
      "Déposez un justificatif",
      "Vérifiez les suggestions du modèle",
      "Validez selon les règles internes",
      "Payez et exportez",
    ],
    privacy: "Auto-hébergé. Isolé par entreprise. Open source.",
    api: "Référence API",
    offlineHeading: "Vous êtes hors ligne",
    offlineDescription:
      "Reconnectez-vous pour continuer. Les justificatifs et données financières ne sont pas mis en cache.",
    signIn: "Se connecter",
    signInEyebrow: "Espace entreprise",
    signInHeading: "Bon retour.",
    signInDescription:
      "Utilisez le slug de l’entreprise et le compte fournis par votre administrateur.",
    organization: "Slug de l’entreprise",
    email: "Adresse e-mail",
    password: "Mot de passe",
    signingIn: "Connexion…",
    loginFailed: "L’entreprise, l’e-mail ou le mot de passe est incorrect.",
    rateLimited: "Trop de tentatives. Patientez avant de recommencer.",
    account: "Compte",
    signedInAs: "Connecté en tant que",
    roles: "Rôles",
    organizationLabel: "Entreprise",
    signOut: "Se déconnecter",
    signOutFailed: "La déconnexion a échoué. Réessayez.",
    loadingAccount: "Chargement de votre compte…",
    sessionExpired: "Votre session a expiré. Reconnectez-vous.",
  },
} as const;

export function getMessages(locale: Locale) {
  return messages[locale];
}
