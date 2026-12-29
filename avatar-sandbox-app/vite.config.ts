import { defineConfig } from 'vite'
import { classroomApiPlugin } from './server/classroomApiPlugin'

export default defineConfig({
  plugins: [classroomApiPlugin()],
  server: {
    port: 5179,
    strictPort: true,
    host: true,
  },
  build: {
    target: 'es2022',
  },
})
