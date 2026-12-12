import { ApiError } from "../../lib/api";

export function ErrorLine({ error }: { error: unknown }) {
  const apiError = error instanceof ApiError ? error : null;
  return (
    <p role="alert" className="text-secondary text-status-error">
      {apiError?.message ?? "Something went wrong."}
      {apiError?.correlationId != null && (
        <>
          {" "}
          Reference: <span className="font-mono">{apiError.correlationId}</span>
        </>
      )}
    </p>
  );
}
