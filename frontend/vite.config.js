import react from '@vitejs/plugin-react';
import { defineConfig } from 'vitest/config';

export default defineConfig({
  // Enable JSX and React Fast Refresh, which updates components while editing.
  plugins: [react()],
  server: {
    // Keep the dev server local and fail if the documented port is already in use.
    host: '127.0.0.1',
    port: 5173,
    strictPort: true,
    proxy: {
      // Forward requests such as /api/health from Vite to the separate FastAPI process.
      '/api': 'http://127.0.0.1:8000',
    },
  },
  test: {
    // Provide a browser-like DOM so tests can render React and query elements by role.
    environment: 'jsdom',
  },
});
