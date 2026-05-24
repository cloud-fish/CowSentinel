import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import { resolve } from 'path'

// https://vite.dev/config/
export default defineConfig({
  base: '/app/cowsentinel/',
  plugins: [vue()],
  build: {
    outDir: 'dist',
    emptyOutDir: true,
  },
  resolve: {
    alias: {
      '@': resolve(__dirname, 'src'),
    },
  },
  server: {
    host: '0.0.0.0',
    port: 6005,
    allowedHosts: ['www.cowai.cloud', 'cowai.cloud', 'localhost', '127.0.0.1'],
    proxy: {
      //测试环境
      '/api/monitor': {
        target: 'http://100.65.148.30:6005',
        changeOrigin: true,
      },
      '/api/hikvision': {
        target: 'http://100.65.148.30:6005',
        changeOrigin: true,
      },

      // 
      '/api/detection/images/upload': {
        target: 'http://100.113.187.68:6000',
        changeOrigin: true
      },
      '/api/detection/images/detect': {
        target: 'http://100.113.187.68:6000',
        changeOrigin: true
      },
      '/api/identifi/images/upload': {
        target: 'http://100.113.187.68:6001',
        changeOrigin: true
      },
      '/api/identifi/detect': {
        target: 'http://100.113.187.68:6001',
        changeOrigin: true
      },
      '/api/behavior/video/upload': {
        target: 'http://100.113.187.68:6002',
        changeOrigin: true
      },
      '/api/behavior/detect': {
        target: 'http://100.113.187.68:6002',
        changeOrigin: true
      },
      '/api/cows': {
        target: 'http://100.113.187.68:6003',
        changeOrigin: true
      },
      '/api/agent': {
        target: 'http://100.113.187.68:6004',
        changeOrigin: true
      },
    }
  }
})



