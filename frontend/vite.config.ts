import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

// The browser talks only to this server, which passes /api on to the backend
const proxy = { "/api": process.env.API_URL ?? "http://127.0.0.1:8000" };

export default defineConfig({
  plugins: [react()],
  server: { port: 5173, proxy },
  preview: { proxy },
  // Lets styles.test.ts read the real styles
  test: { css: true },
});
