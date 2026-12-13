import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";
import path from "node:path";

const BACKEND_URL = process.env.BACKEND_URL || "http://127.0.0.1:8000";
const FRONTEND_NODE_MODULES = path.resolve(
  import.meta.dirname,
  "../frontend/node_modules",
);

export default defineConfig({
  root: import.meta.dirname,
  publicDir: path.resolve(import.meta.dirname, "../frontend/public"),
  plugins: [react(), tailwindcss()],
  resolve: {
    alias: {
      "@": path.resolve(import.meta.dirname, "./src"),
      "@studio-ui": path.resolve(
        import.meta.dirname,
        "../frontend/src/components/ui",
      ),
      "@/lib/utils": path.resolve(
        import.meta.dirname,
        "../frontend/src/lib/utils.ts",
      ),
      react: path.join(FRONTEND_NODE_MODULES, "react"),
      "react-dom": path.join(FRONTEND_NODE_MODULES, "react-dom"),
    },
  },
  server: {
    port: 5174,
    proxy: {
      "/api": {
        target: BACKEND_URL,
        changeOrigin: true,
      },
    },
  },
  build: {
    outDir: path.resolve(import.meta.dirname, "dist"),
    emptyOutDir: true,
  },
});
