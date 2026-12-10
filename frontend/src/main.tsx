import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import "@fontsource-variable/inter";
import App from "./App";
import { AuthProvider } from "./auth";
import { CaseDraftProvider } from "./caseDraft";
import "./styles.css";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <BrowserRouter>
      <AuthProvider>
        <CaseDraftProvider>
          <App />
        </CaseDraftProvider>
      </AuthProvider>
    </BrowserRouter>
  </StrictMode>,
);
