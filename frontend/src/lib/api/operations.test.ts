import { readFileSync } from "node:fs";
import { resolve } from "node:path";

import { API_OPERATIONS } from "./operations";

interface Spec {
  paths: Record<string, Record<string, { operationId: string }>>;
}

describe("OpenAPI contract", () => {
  const spec = JSON.parse(
    readFileSync(resolve(import.meta.dirname, "../../../../backend/openapi/openapi.json"), "utf-8"),
  ) as Spec;

  it("lists exactly the operations the client implements", () => {
    const documented: Record<string, string> = {};
    for (const [path, methods] of Object.entries(spec.paths)) {
      for (const operation of Object.values(methods)) documented[operation.operationId] = path;
    }
    expect(documented).toEqual(API_OPERATIONS);
  });
});
