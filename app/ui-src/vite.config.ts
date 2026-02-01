import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

declare const process: { env: Record<string, string | undefined> };

export default defineConfig(({ mode }: { mode: string }) => ({
  plugins: [react()],
  build: {
    outDir: 'dist',
    emptyOutDir: true
  },
  base: '/',
  define: {
    __BUILD_MODE__: JSON.stringify(mode),
  __API_BASE__: JSON.stringify(process.env.VITE_API_BASE || '/api')
  }
}))
