import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Keep the OpenAI SDK on the Node runtime for the Inngest worker.
  serverExternalPackages: ["openai"],
};

export default nextConfig;
