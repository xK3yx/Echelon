import { fileURLToPath } from "node:url";
import { defineConfig } from "vitest/config";

export default defineConfig({
  // tsconfig sets "jsx": "preserve" for Next; tests need esbuild to compile JSX itself.
  esbuild: { jsx: "automatic" },
  resolve: {
    // Matches tsconfig "paths": { "@/*": ["./src/*"] }.
    alias: { "@": fileURLToPath(new URL("./src", import.meta.url)) },
  },
  test: {
    environment: "jsdom",
    setupFiles: ["./src/test/setup.ts"],
    include: ["src/**/*.test.{ts,tsx}"],
    css: false,
  },
});
