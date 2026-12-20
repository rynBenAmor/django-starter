// npm run build
import { resolve } from 'path';

export default {
  base: './',
  build: {
    outDir: 'static/',
    emptyOutDir: true,
    rollupOptions: {
      input: {
        main: resolve(__dirname, 'assets/js/main.js'),
        style: resolve(__dirname, 'assets/scss/main.scss'),
      },
      output: {
        entryFileNames: '[name].js', // disables hashed names as Django ManifestStaticFilesStorage handles versioning
        assetFileNames: (assetInfo) => {
          const names = assetInfo.names || [];
          const fileName = names[0] || assetInfo.name || '';
          if (fileName.endsWith('.css')) {
            return '[name][extname]';
          }
          return 'webfonts/[name][extname]';
        },
      },
    },
  },
};
