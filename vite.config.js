import { defineConfig } from 'vite';

// Relative base: the build works under /211-5000-Tokai/ on Pages and from any other path.
export default defineConfig({
  base: './',
  publicDir: 'assets/web',
  build: { outDir: 'dist', chunkSizeWarningLimit: 1200 },
});
