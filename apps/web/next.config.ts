import type { NextConfig } from "next";

const privateSections = [
  "dashboard",
  "expenses",
  "reports",
  "budgets",
  "reimbursements",
  "settings",
];
const privatePages = ["en", "fr"].flatMap((locale) =>
  privateSections.map((section) => `/${locale}/${section}`),
);

const nextConfig: NextConfig = {
  output: "standalone",
  cacheComponents: true,
  partialPrefetching: true,
  async headers() {
    return privatePages.map((source) => ({
      source,
      headers: [{ key: "Cache-Control", value: "no-store, private" }],
    }));
  },
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
