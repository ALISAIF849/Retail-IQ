import path from "node:path";
import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Pins the workspace root to this directory — without it, Turbopack was
  // inferring the root from an unrelated lockfile elsewhere on the host
  // machine (C:\Users\HP\package-lock.json), which has nothing to do with
  // this project.
  turbopack: {
    root: path.resolve(__dirname),
  },
};

export default nextConfig;
