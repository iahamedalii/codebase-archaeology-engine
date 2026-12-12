import { QueryClientProvider } from "@tanstack/react-query";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { RouterProvider, createBrowserRouter } from "react-router-dom";

import { createQueryClient } from "./app/queryClient";
import { routes } from "./app/routes";
import { AuthProvider } from "./features/auth/AuthProvider";
import { createSupabaseGateway, readAuthConfig } from "./lib/auth/supabase";
import "./styles/index.css";

const rootElement = document.getElementById("root");
if (rootElement === null) throw new Error("Missing #root element");

// Created once, outside React: it completes a returning sign-in as soon as the page loads.
const authConfig = readAuthConfig();
const auth = authConfig === null ? null : createSupabaseGateway(authConfig);

const router = createBrowserRouter(routes);
const queryClient = createQueryClient();

createRoot(rootElement).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <AuthProvider gateway={auth}>
        <RouterProvider router={router} />
      </AuthProvider>
    </QueryClientProvider>
  </StrictMode>,
);
