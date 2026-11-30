import path from "node:path";
import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

// Built into ../app/static/console and served by FastAPI at / and /playground (assets under /static/console/).
export default defineConfig({
  base: "/static/console/",
  plugins: [react(), tailwindcss()],
  resolve: { alias: { "@": path.resolve(__dirname, "./src") } },
  build: { outDir: "../app/static/console", emptyOutDir: true, sourcemap: false },
  server: { proxy: { "/v1": "http://localhost:8080", "/health": "http://localhost:8080", "/docs": "http://localhost:8080" } },
  test: { environment: "node" },
});
