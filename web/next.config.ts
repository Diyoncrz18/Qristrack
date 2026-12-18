import type { NextConfig } from "next";

const config: NextConfig = {
  skipTrailingSlashRedirect: true,
  poweredByHeader: false,
  output: "standalone",
};

export default config;
