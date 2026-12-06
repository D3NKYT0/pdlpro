import { defineConfig } from 'vitest/config'
import react from '@vitejs/plugin-react'
import { sentryVitePlugin } from '@sentry/vite-plugin'
import { quietBackendProxyPlugin } from './dev/quietProxyLogger.ts'
import { ensureFrontendLogDir } from './dev/logPaths.ts'
import { createViteFileLogger } from './dev/viteFileLogger.ts'

const sentrySourceMapsEnabled = Boolean(
  process.env.SENTRY_AUTH_TOKEN && process.env.SENTRY_ORG && process.env.SENTRY_PROJECT,
)

ensureFrontendLogDir()

export default defineConfig({
  envDir: process.env.DOCKER === 'true' ? '.' : '../',
  customLogger: createViteFileLogger(),
  plugins: [
    quietBackendProxyPlugin(),
    react(),
    ...(sentrySourceMapsEnabled ? [sentryVitePlugin({
      authToken: process.env.SENTRY_AUTH_TOKEN,
      org: process.env.SENTRY_ORG,
      project: process.env.SENTRY_PROJECT,
      release: process.env.VITE_SENTRY_RELEASE ? { name: process.env.VITE_SENTRY_RELEASE } : undefined,
      sourcemaps: { filesToDeleteAfterUpload: ['./dist/**/*.map'] },
    })] : []),
  ],
  define: {
    // Carimbo por build: versiona as folhas embutidas em /theme/ (public/, sem hash do Vite)
    // para que navegador e CDN não sirvam a versão anterior depois de um update.
    __PDL_BUILD_STAMP__: JSON.stringify(process.env.VITEST ? '' : Date.now().toString(36)),
  },
  build: {
    sourcemap: sentrySourceMapsEnabled ? 'hidden' : false,
  },
  test: {
    environment: 'node',
    setupFiles: ['src/test/setup.ts'],
    include: ['src/**/*.test.{ts,tsx}', 'dev/**/*.test.{ts,tsx,mjs}'],
    testTimeout: 15_000,
    coverage: {
      provider: 'v8',
      include: ['src/**/*.{ts,tsx}'],
      exclude: ['src/**/*.test.{ts,tsx}', 'src/**/*.d.ts', 'src/services/types/**', 'src/main.tsx'],
      reporter: ['text', 'json-summary', 'html', 'lcov'],
      thresholds: {
        lines: 69,
        statements: 66,
        functions: 57,
        branches: 53,
        'src/services/domain/**': { lines: 95, statements: 95, functions: 95, branches: 85 },
        'src/services/infra/http.ts': { lines: 95, statements: 95, functions: 100, branches: 85 },
      },
    },
  },
  server: {
    host: '0.0.0.0',
    port: 3000,
    watch: {
      ignored: ['**/public/item-icons/**', '**/public/skill-icons/**'],
    },
    proxy: {
      '/robots.txt': {
        target: process.env.PDL_API_TARGET || (process.env.DOCKER === 'true' ? 'http://backend:8000' : 'http://127.0.0.1:8000'),
        changeOrigin: true,
        rewrite: () => '/api/v1/public/server/robots/',
      },
      '/api': {
        target: process.env.PDL_API_TARGET || (process.env.DOCKER === 'true' ? 'http://backend:8000' : 'http://127.0.0.1:8000'),
        changeOrigin: true,
      },
      '/admin': {
        target: process.env.PDL_API_TARGET || (process.env.DOCKER === 'true' ? 'http://backend:8000' : 'http://127.0.0.1:8000'),
        changeOrigin: true,
      },
      '/media': {
        target: process.env.PDL_API_TARGET || (process.env.DOCKER === 'true' ? 'http://backend:8000' : 'http://127.0.0.1:8000'),
        changeOrigin: true,
      },
      '/ws': {
        target: process.env.PDL_API_TARGET || (process.env.DOCKER === 'true' ? 'http://backend:8000' : 'http://127.0.0.1:8000'),
        changeOrigin: true,
        ws: true,
      },
    },
  },
})
