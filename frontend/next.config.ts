import type { NextConfig } from "next";
import { R2_IMAGE_HOST } from "./src/lib/images";

const nextConfig: NextConfig = {
  /* config options here */
  experimental: {
    agentFeedback: true,
  },
  cacheComponents: true,
  images: {
    // Event pictures in the R2 bucket are resized and cached like the site's own.
    remotePatterns: [{ protocol: "https", hostname: R2_IMAGE_HOST, port: "", pathname: "/**", search: "" }],
  },
  partialPrefetching: true,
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
