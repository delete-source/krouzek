import { defineConfig } from "vite";
import { svelte } from "@sveltejs/vite-plugin-svelte";

// Vývoj: Vite na :5173, API běží v `python3 server/app.py --dev --port 8765`.
// Server pouští POST jen ze známého Origin, proto ho proxy přepíše na adresu serveru.
const API = "http://localhost:8765";

export default defineConfig({
  plugins: [svelte()],
  build: { license: { fileName: "license.md" } },
  server: {
    proxy: { "/api": { target: API, headers: { origin: API } } },
  },
});
