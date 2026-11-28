import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// In development the Flask API runs separately (see backend/.flaskenv);
// proxying keeps the app single-origin, the same as in production.
export default defineConfig({
  plugins: [react()],
  // MapLibre's worker is an ES module (see PlaceMap.tsx).
  worker: { format: 'es' },
  build: {
    // MapLibre alone is ~1 MB minified; it's split into its own lazy chunk
    // (see App.tsx), so the warning about it isn't actionable.
    chunkSizeWarningLimit: 1200,
  },
  server: {
    port: 5180,
    strictPort: true,
    proxy: {
      '/api': 'http://127.0.0.1:5001',
    },
  },
})
