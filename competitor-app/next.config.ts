import type { NextConfig } from "next";

// Every page shows live local data, so nothing is cached.
const nextConfig: NextConfig = {
  devIndicators: false, // it covers form fields on small screens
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
