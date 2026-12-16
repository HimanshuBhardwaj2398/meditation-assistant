import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

const backend = "http://127.0.0.1:8501";

export default defineConfig(({ command }) => ({
  base: command === "build" ? "/workbench/" : "/",
  plugins: [react(), tailwindcss()],
  server: {
    proxy: {
      "/v1": backend,
      "/docs": backend,
      "/openapi.json": backend,
      "/tools": { target: backend, ws: true },
    },
  },
}));
