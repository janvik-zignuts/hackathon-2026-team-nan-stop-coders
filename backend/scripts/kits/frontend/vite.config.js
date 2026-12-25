import react from '@vitejs/plugin-react';
import { defineConfig } from 'vitest/config';

export default defineConfig({
  plugins: [react()],
  server: {
    host: '0.0.0.0',
    port: 5173,
    strictPort: true,
    allowedHosts: true,
    // The page is opened through the https address of the sandbox
    hmr: { protocol: 'wss', clientPort: 443 },
  },
  test: { environment: 'jsdom', globals: true, setupFiles: './vitest.setup.js' },
});
