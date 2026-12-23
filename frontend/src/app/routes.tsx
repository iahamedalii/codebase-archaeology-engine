import type { RouteObject } from "react-router-dom";

import { AccountPage } from "../features/auth/AccountPage";
import { AuthCallbackPage } from "../features/auth/AuthCallbackPage";
import { RequireAuth } from "../features/auth/RequireAuth";
import { SignInPage } from "../features/auth/SignInPage";
import { GitHubCallbackPage } from "../features/github/GitHubCallbackPage";
import { GitHubSetupPage } from "../features/github/GitHubSetupPage";
import { PrivacyPage } from "../features/privacy/PrivacyPage";
import { AnalysisPage } from "../features/repositories/AnalysisPage";
import { RepositoriesPage } from "../features/repositories/RepositoriesPage";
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
      { path: "privacy", element: <PrivacyPage /> },
      ...(
        [
          ["repositories", <RepositoriesPage key="repositories" />],
          ["analyses/:analysisId", <AnalysisPage key="analysis" />],
          ["github/callback", <GitHubCallbackPage key="callback" />],
          ["github/setup", <GitHubSetupPage key="setup" />],
        ] as const
      ).map(([path, page]) => ({ path, element: <RequireAuth>{page}</RequireAuth> })),
      { path: "*", element: <NotFoundPage /> },
    ],
  },
];
