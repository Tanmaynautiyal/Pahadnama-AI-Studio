import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";
import path from "node:path";

const BACKEND_URL = process.env.BACKEND_URL || "http://127.0.0.1:8000";

export default defineConfig({
  root: path.resolve(import.meta.dirname, "../website"),
  publicDir: path.resolve(import.meta.dirname, "./public"),
  plugins: [react(), tailwindcss()],
  resolve: {
    alias: [
      {
        find: "@/lib/utils",
        replacement: path.resolve(import.meta.dirname, "./src/lib/utils.ts"),
      },
      {
        find: "@",
        replacement: path.resolve(import.meta.dirname, "../website/src"),
      },
      {
        find: "@studio-ui",
        replacement: path.resolve(import.meta.dirname, "./src/components/ui"),
      },
      {
        find: "react",
        replacement: path.resolve(import.meta.dirname, "./node_modules/react"),
      },
      {
        find: "react-dom",
        replacement: path.resolve(import.meta.dirname, "./node_modules/react-dom"),
      },
      {
        find: "react-router-dom",
        replacement: path.resolve(
          import.meta.dirname,
          "./node_modules/react-router-dom",
        ),
      },
      {
        find: "lucide-react",
        replacement: path.resolve(
          import.meta.dirname,
          "./node_modules/lucide-react",
        ),
      },
      {
        find: "clsx",
        replacement: path.resolve(import.meta.dirname, "./node_modules/clsx"),
      },
      {
        find: "tailwind-merge",
        replacement: path.resolve(
          import.meta.dirname,
          "./node_modules/tailwind-merge",
        ),
      },
      {
        find: "class-variance-authority",
        replacement: path.resolve(
          import.meta.dirname,
          "./node_modules/class-variance-authority",
        ),
      },
    ],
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
    outDir: path.resolve(import.meta.dirname, "../website/dist"),
    emptyOutDir: true,
  },
});
