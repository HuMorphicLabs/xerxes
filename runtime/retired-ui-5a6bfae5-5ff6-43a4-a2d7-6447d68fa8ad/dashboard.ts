import path from "node:path";
import type { Plugin } from "vite";
// @ts-ignore Shared ESM module provided by the simulation checkout.
import { dashboard, packageDashboard } from "../../../Simulation-Xerxes/web/dashboard.mjs";

export function sharedDashboard(): Plugin {
  const source = path.resolve(__dirname, "../../../Simulation-Xerxes/web");
  let output = path.resolve(__dirname, "dist");
  return {
    name: "xerxes-dashboard",
    configResolved(config) {
      output = path.resolve(config.root, config.build.outDir);
    },
    configureServer(server) {
      server.middlewares.use(dashboard(source));
    },
    configurePreviewServer(server) {
      server.middlewares.use(dashboard(output, true));
    },
    async writeBundle() {
      await packageDashboard(source, output);
    },
  };
}
