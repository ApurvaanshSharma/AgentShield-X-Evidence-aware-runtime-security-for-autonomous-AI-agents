import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  reactStrictMode: true,
  poweredByHeader: false,
  output: process.env.ASX_CONTAINER_BUILD === "1" ? "standalone" : undefined,
};

export default nextConfig;
