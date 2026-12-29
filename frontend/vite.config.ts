import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

const servicePort = process.env.SERVICE_PORT || "8000";

export default defineConfig({
  plugins: [react()],
  server: {
    host: "127.0.0.1",
    port: 5173,
    // The browser only talks to this server, which passes /api on. So the service needs no CORS settings.
    proxy: {
      "/api": {
        target: `http://127.0.0.1:${servicePort}`,
        rewrite: (path) => path.replace(/^\/api/, ""),
      },
    },
  },
});
