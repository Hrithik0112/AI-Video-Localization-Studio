import type { NextConfig } from "next";

const config: NextConfig = {
  experimental: {
    // FastAPI accepts videos up to 100 MB. Leave room for multipart form data.
    proxyClientMaxBodySize: "110mb",
  },
  async redirects() {
    return [{
      source: "/",
      destination: "/studio",
      permanent: false,
      has: [{ type: "query", key: "project" }],
    }];
  },
  async rewrites() {
    return [{
      source: "/api/:path*",
      destination: `${process.env.STUDIO_API_URL ?? "http://127.0.0.1:8000"}/:path*`,
    }];
  },
};

export default config;
