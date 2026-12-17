import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig, loadEnv } from "vite";

const backend = "http://127.0.0.1:8501";

export default defineConfig(({ command, mode }) => {
  const pages = mode === "pages";
  const reader = mode === "reader";
  const origin = loadEnv(mode, ".", "VITE_").VITE_API_URL;
  if (pages && !/^https:\/\/[a-zA-Z0-9.-]+\/?$/.test(origin ?? "")) {
    throw new Error("Set VITE_API_URL to the HTTPS API origin for the Pages build.");
  }
  return {
    build: { outDir: reader ? "dist-reader" : pages ? "dist-pages" : "dist" },
    base: command === "build" && !pages && !reader ? "/workbench/" : "/",
    plugins: [
      react(),
      tailwindcss(),
      reader && {
        name: "public-reader",
        transformIndexHtml: {
          order: "pre",
          handler: (html) =>
            html
              .replace("/src/main.tsx", "/src/reader.tsx")
              .replace(
                "<title>Meditation Database</title>",
                "<title>Sutta Reader · Meditation Database</title>",
              ),
        },
      },
    ],
    server: {
      proxy: {
        "/v1": backend,
        "/docs": backend,
        "/openapi.json": backend,
        "/tools": { target: backend, ws: true },
      },
    },
  };
});
