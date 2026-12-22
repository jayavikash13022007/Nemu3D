import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'
import editor from '@animatorkit/editor/vite';

// https://vite.dev/config/
export default defineConfig({
  plugins: [editor(), react()],
})
