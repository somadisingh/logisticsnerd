import { defineConfig, loadEnv } from 'vite';
import { resolve } from 'node:path';
import { shippingMiddleware } from './server/middleware.mjs';
import { procurementMiddleware } from './server/procurement-middleware.mjs';
import { workflowDemoMiddleware } from './server/workflow-demo.mjs';
import { createEstimateRunner } from './server/procurement.mjs';
import { createRedisCache } from './server/redis-cache.mjs';
import { compareQuotes } from './src/domain/compare.ts';
import { validateComparisonInput } from './src/domain/validate.ts';
import { suppliers } from './src/data.ts';
import { createWorkspaceProxies } from './server/workspace-proxy.mjs';
import { localGuideMiddleware } from './server/local-guide.mjs';

export default defineConfig(({ mode }) => {
  const getEnv = () => loadEnv(mode, process.cwd(), '');
  const estimatesFactory = (catalog) => {
    const cache = createRedisCache({ getEnv });
    return {
      run: createEstimateRunner({ env: getEnv, rules: { compareQuotes, validateComparisonInput }, catalog, pricing: 'unit', persistentCache: cache }),
      close: () => cache.close(),
    };
  };
  return {
    server: { proxy: createWorkspaceProxies(getEnv) },
    preview: { proxy: createWorkspaceProxies(getEnv) },
    plugins: [{
      name: 'local-shipping-comparison',
      configureServer(server) {
        server.middlewares.use(localGuideMiddleware(getEnv));
        const workflow = workflowDemoMiddleware({ estimatesFactory });
        server.middlewares.use(workflow);
        server.httpServer?.once('close', () => workflow.close());
        server.middlewares.use(shippingMiddleware(getEnv));
        const procurement = procurementMiddleware(getEnv, { compareQuotes, validateComparisonInput }, suppliers);
        server.middlewares.use(procurement);
        server.httpServer?.once('close', () => { void procurement.close(); });
      },
      configurePreviewServer(server) {
        server.middlewares.use(localGuideMiddleware(getEnv));
        const workflow = workflowDemoMiddleware({ estimatesFactory });
        server.middlewares.use(workflow);
        server.httpServer?.once('close', () => workflow.close());
        server.middlewares.use(shippingMiddleware(getEnv));
        const procurement = procurementMiddleware(getEnv, { compareQuotes, validateComparisonInput }, suppliers);
        server.middlewares.use(procurement);
        server.httpServer?.once('close', () => { void procurement.close(); });
      },
    }],
    build: { rollupOptions: { input: { main: resolve(import.meta.dirname, 'index.html'), comparison: resolve(import.meta.dirname, 'supplier-comparison.html'), shipping: resolve(import.meta.dirname, 'shipping-lab.html'), purchasing: resolve(import.meta.dirname, 'purchasing.html'), business: resolve(import.meta.dirname, 'business.html'), shipments: resolve(import.meta.dirname, 'shipments.html') } } },
  };
});
