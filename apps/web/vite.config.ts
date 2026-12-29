import { defineConfig, loadEnv } from 'vite'
import react from '@vitejs/plugin-react'
import path from 'path'
import fs from 'fs'

interface ProxyConfigEntry {
  context: string
  target: string
  secure?: boolean
  changeOrigin?: boolean
  logLevel?: string
  pathRewrite?: Record<string, string>
}

function loadProxyConfig(): Record<string, import('vite').ProxyOptions> {
  const configPath = path.resolve(__dirname, 'proxy.config.json')
  const entries: ProxyConfigEntry[] = JSON.parse(fs.readFileSync(configPath, 'utf-8'))

  return entries.reduce<Record<string, import('vite').ProxyOptions>>((proxy, entry) => {
    const rewriteRules = Object.entries(entry.pathRewrite ?? {})

    proxy[entry.context] = {
      target: entry.target,
      changeOrigin: entry.changeOrigin ?? true,
      secure: entry.secure ?? true,
      rewrite: rewriteRules.length
        ? (path) =>
          rewriteRules.reduce((result, [pattern, replacement]) => result.replace(new RegExp(pattern), replacement), path)
        : undefined,
    }
    return proxy
  }, {})
}

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, path.resolve(__dirname, 'env'), '')

  return {
    plugins: [react()],
    resolve: {
      alias: {
        '@': path.resolve(__dirname, './src'),
      },
    },
    css: {
      preprocessorOptions: {
        scss: {
          api: 'modern-compiler',
        },
      },
    },
    server: {
      port: Number(env.PORT) || 3000,
      cors: true,
      proxy: loadProxyConfig(),
    },
    preview: {
      host: true,
      port: 4173,
      allowedHosts: true,
    },
    build: {
      outDir: 'build',
      sourcemap: false,
      chunkSizeWarningLimit: 244,
      rollupOptions: {
        output: {
          entryFileNames: '[name].[hash].js',
          chunkFileNames: '[name].[hash].js',
          assetFileNames: (info) =>
            info.name?.endsWith('.css') ? 'css/[name].[hash][extname]' : 'assets/[name].[hash][extname]',
          manualChunks: {
            'vendor-react': ['react', 'react-dom', 'react-router-dom'],
            'vendor-radix': [
              '@radix-ui/react-dialog',
              '@radix-ui/react-dropdown-menu',
              '@radix-ui/react-popover',
              '@radix-ui/react-select',
              '@radix-ui/react-tabs',
              '@radix-ui/react-tooltip',
            ],
            'vendor-table': ['@tanstack/react-table'],
            'vendor-charts': ['echarts', 'recharts'],
            'vendor-map': ['mapbox-gl'],
            'vendor-form': ['react-hook-form', 'zod', '@hookform/resolvers'],
            'vendor-state': ['zustand', 'immer'],
          },
        },
      },
    },
    envDir: 'env',
    define: {
      'process.env.NODE_ENV': JSON.stringify(mode === 'production' || mode === 'staging' ? 'production' : 'development'),
    },
  }
})
