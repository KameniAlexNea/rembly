import type { NextConfig } from "next";

const privatePages = [
  "/en/dashboard",
  "/fr/dashboard",
  "/en/settings",
  "/fr/settings",
];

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
