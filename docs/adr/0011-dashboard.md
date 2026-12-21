# 0011 One desktop frontend

The only desktop server is Simulation-Xerxes/web/server.mjs on loopback port 3201. The dashboard and operator controls share an origin and runtime connection settings. The X and dashboard cards open /operator routes. Only the status cards read runtime metrics. Charts and map data are examples.

Keep both repositories side by side. Run pnpm --filter xerxes-studio build to compile controls into Simulation-Xerxes/web/operator. Run pnpm --filter xerxes-studio dev or npm start from Simulation-Xerxes/web to start the same server. Run only one. Set XERXES_RUNTIME_PORT before launch to choose the runtime.
