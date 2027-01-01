import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  base: "/dashboard/",
  server: {
    port: 5173,
    host: true,
    proxy: {
      "/ingest": "http://localhost:8000",
      "/analytics": "http://localhost:8000",
      "/optimize": "http://localhost:8000",
      "/auth": "http://localhost:8000",
    },
  },
  build: {
    outDir: "dist",
  },
});
