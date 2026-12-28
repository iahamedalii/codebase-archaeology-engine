import type { ComponentType } from "react";
import { Outlet, type RouteObject } from "react-router-dom";

import { AuthCallbackPage } from "../features/auth/AuthCallbackPage";
import { RequireAuth } from "../features/auth/RequireAuth";
import { SignInPage } from "../features/auth/SignInPage";
import { HomePage } from "../features/system/HomePage";
import { NotFoundPage } from "../features/system/NotFoundPage";
import { StatusPage } from "../features/system/StatusPage";
import { Loading } from "../features/ui/Panel";
import { LoadError } from "./LoadError";
import { Shell } from "./Shell";

/** A page whose code is fetched the first time it is opened. */
const page = (load: () => Promise<ComponentType>) => async () => ({ Component: await load() });

export const routes: RouteObject[] = [
  {
    element: <Shell />,
    hydrateFallbackElement: <Loading />,
    children: [
      {
        errorElement: <LoadError />,
        children: [
          { index: true, element: <HomePage /> },
          // Not split off: it must show at once while a sleeping API is still waking.
          { path: "status", element: <StatusPage /> },
          { path: "signin", element: <SignInPage /> },
          { path: "auth/callback", element: <AuthCallbackPage /> },
          {
            path: "privacy",
            lazy: page(async () => (await import("../features/privacy/PrivacyPage")).PrivacyPage),
          },
          {
            element: (
              <RequireAuth>
                <Outlet />
              </RequireAuth>
            ),
            children: [
              {
                path: "account",
                lazy: page(async () => (await import("../features/auth/AccountPage")).AccountPage),
              },
              {
                path: "repositories",
                lazy: page(
                  async () =>
                    (await import("../features/repositories/RepositoriesPage")).RepositoriesPage,
                ),
              },
              {
                path: "analyses/:analysisId",
                lazy: page(async () => (await import("../features/workspace/RunLayout")).RunLayout),
                children: [
                  {
                    index: true,
                    lazy: page(
                      async () => (await import("../features/workspace/OverviewView")).OverviewView,
                    ),
                  },
                  {
                    path: "files",
                    lazy: page(
                      async () => (await import("../features/workspace/FilesView")).FilesView,
                    ),
                  },
                  {
                    path: "coverage",
                    lazy: page(
                      async () => (await import("../features/workspace/CoverageView")).CoverageView,
                    ),
                  },
                ],
              },
              {
                path: "github/callback",
                lazy: page(
                  async () =>
                    (await import("../features/github/GitHubCallbackPage")).GitHubCallbackPage,
                ),
              },
              {
                path: "github/setup",
                lazy: page(
                  async () => (await import("../features/github/GitHubSetupPage")).GitHubSetupPage,
                ),
              },
            ],
          },
          { path: "*", element: <NotFoundPage /> },
        ],
      },
    ],
  },
];
