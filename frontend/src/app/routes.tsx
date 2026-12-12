import type { RouteObject } from "react-router-dom";

import { AccountPage } from "../features/auth/AccountPage";
import { AuthCallbackPage } from "../features/auth/AuthCallbackPage";
import { RequireAuth } from "../features/auth/RequireAuth";
import { SignInPage } from "../features/auth/SignInPage";
import { HomePage } from "../features/system/HomePage";
import { NotFoundPage } from "../features/system/NotFoundPage";
import { StatusPage } from "../features/system/StatusPage";
import { Shell } from "./Shell";

export const routes: RouteObject[] = [
  {
    element: <Shell />,
    children: [
      { index: true, element: <HomePage /> },
      { path: "status", element: <StatusPage /> },
      { path: "signin", element: <SignInPage /> },
      { path: "auth/callback", element: <AuthCallbackPage /> },
      {
        path: "account",
        element: (
          <RequireAuth>
            <AccountPage />
          </RequireAuth>
        ),
      },
      { path: "*", element: <NotFoundPage /> },
    ],
  },
];
