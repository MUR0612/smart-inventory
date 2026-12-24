import react from "@vitejs/plugin-react";
import { createLogger, defineConfig } from "vite";

/** DCMS_BACKEND_PORT: another port of this computer, as DCMS_HOST_PORT in .env. */
const BACKEND = `http://127.0.0.1:${process.env.DCMS_BACKEND_PORT ?? "8080"}`;
const DEV_ORIGIN = "http://127.0.0.1:5173";

// A failed proxy request is reported with its address, which can hold the search text. The path is enough.
const logger = createLogger();
const report = logger.error.bind(logger);
logger.error = (message, options) => report(message.replace(/(\/api\/[^\s?]*)\?\S*/g, "$1"), options);

export default defineConfig({
  customLogger: logger,
  plugins: [react()],
  build: {
    // The Content-Security-Policy allows files of this origin only, so nothing may become a data: address.
    assetsInlineLimit: 0,
    sourcemap: false,
  },
  server: {
    host: "127.0.0.1",
    port: 5173,
    strictPort: true,
    proxy: {
      "/api": {
        target: BACKEND,
        // The backend accepts its own Host and Origin only (API_SPEC, Notes for the frontend).
        changeOrigin: true,
        configure: (proxy) => {
          proxy.on("proxyReq", (outgoing, incoming) => {
            // Only the origin of this server is translated. Any other one goes through as it is, and the backend refuses it.
            if (incoming.headers.origin === DEV_ORIGIN) outgoing.setHeader("Origin", BACKEND);
          });
        },
      },
    },
  },
});
