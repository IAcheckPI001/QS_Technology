import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// Build độc lập với Workspace. Không nạp biến VITE_* của máy phát triển.
export default defineConfig({
    plugins: [react()],
    envDir: false,
    envPrefix: 'QS_EMBED_PUBLIC_',
    publicDir: 'src/embed/public',
    define: { 'process.env.NODE_ENV': '"production"' },
    build: {
        outDir: 'dist/qs-chat',
        lib: {
            entry: 'src/embed/frame.jsx',
            formats: ['es'],
            fileName: () => 'frame.js',
            cssFileName: 'frame',
        },
        rollupOptions: { output: { inlineDynamicImports: true } },
    },
});
