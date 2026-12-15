import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import App from "@/App";
import "@/styles/index.css";
import "@/styles/fleet.css";
import "@/styles/console.css";
import "@/styles/glass.css";
import "@/styles/responsive.css";
import "@/styles/interactions.css";

const rootEl = document.getElementById("root");
if (!rootEl) {
  throw new Error("Root element #root not found");
}

createRoot(rootEl).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
