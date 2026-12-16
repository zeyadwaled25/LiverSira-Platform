import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import "./fonts.css";
import App, { preloadPage } from "./App";
import { AuthProvider } from "./auth";
import { CaseDraftProvider } from "./caseDraft";
import { I18nProvider } from "./i18n";
import "./styles.css";

preloadPage(window.location.pathname);

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <I18nProvider>
      <BrowserRouter>
        <AuthProvider>
          <CaseDraftProvider>
            <App />
          </CaseDraftProvider>
        </AuthProvider>
      </BrowserRouter>
    </I18nProvider>
  </StrictMode>,
);
