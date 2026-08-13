import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import App from "./App";
import { SuccessorProvider } from "./store";
import "./styles.css";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <SuccessorProvider>
      <App />
    </SuccessorProvider>
  </StrictMode>,
);
