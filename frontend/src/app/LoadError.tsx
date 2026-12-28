import { buttonClass } from "../features/repositories/shared";

/**
 * Shown when a page fails to load or render. After a deploy, a tab opened earlier asks for page
 * files that no longer exist; reloading fetches the current ones.
 */
export function LoadError() {
  return (
    <div role="alert" className="space-y-3">
      <h1 className="text-title font-semibold">This page could not be shown</h1>
      <p className="max-w-prose text-secondary">
        The site may have been updated since you opened it. Reloading usually fixes this.
      </p>
      <button
        type="button"
        className={buttonClass}
        onClick={() => {
          window.location.reload();
        }}
      >
        Reload
      </button>
    </div>
  );
}
