import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import tailwindcss from '@tailwindcss/vite';



// https://vitejs.dev/config/
export default defineConfig({
  plugins: [react(), tailwindcss()],
  // Vite clears an interactive terminal on rebuild; redirected log files cannot
  // be cleared like a terminal, so launcher output remains available for diagnosis.
  clearScreen: true,

  server: {
    host: true,
    port: 5173,
    allowedHosts: true,

    proxy: {
      "/api": {
        target: "http://127.0.0.1:5000",
        changeOrigin: true,
        secure: false,
      },

      "/socket.io": {
        target: "http://127.0.0.1:5000",
        ws: true,
        changeOrigin: true,
        secure: false,
      },
    },
  },
});

