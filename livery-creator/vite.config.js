import {defineConfig} from 'vite';
export default defineConfig({assetsInclude:['**/*.glb'],base:'./',build:{assetsInlineLimit:10000000,rollupOptions:{output:{inlineDynamicImports:true}}}});
