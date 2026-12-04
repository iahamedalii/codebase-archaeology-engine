import type { RouteObject } from "react-router-dom";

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
      { path: "*", element: <NotFoundPage /> },
    ],
  },
];
