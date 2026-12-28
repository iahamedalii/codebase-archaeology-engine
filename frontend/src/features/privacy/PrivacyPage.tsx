import type { ReactNode } from "react";

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="space-y-2">
      <h2 className="text-heading font-semibold">{title}</h2>
      <ul className="max-w-prose list-disc space-y-1 pl-5 text-secondary">{children}</ul>
    </section>
  );
}

/** ADR-0006 requires this before private repositories. Change it when what is kept changes. */
export function PrivacyPage() {
  return (
    <div className="space-y-6">
      <h1 className="text-title font-semibold">What is stored</h1>
      <p className="max-w-prose text-secondary">
        This is a learning and portfolio project run by one person, not a commercial service. Do not
        connect repositories that hold anything you could not accept losing or exposing.
      </p>
      <Section title="Kept">
        <li>Your account: the name and email your sign-in provider gives, and which provider.</li>
        <li>
          If you connect GitHub: the installation number and your GitHub account number and name. No
          GitHub token is stored.
        </li>
        <li>
          For each run: the repository name and whether it is public or private, the revision and
          commit, and for every file its path, size, language, and why it was left out or how
          parsing went.
        </li>
        <li>
          From your code: the names and signatures of declarations, what each import names, and
          short excerpts of source (by default at most 40 lines or 4 KB for a declaration, 2 MB for
          a run and 20 MB for an account).
        </li>
        <li>
          From configuration, build and documentation files: their text, up to 8 KB of each. A short
          file is kept whole.
        </li>
        <li>
          Where a dependency graph is built: identifiers, kinds and import counts only, never names
          or code.
        </li>
        <li>A record of runs used against your allowance.</li>
      </Section>
      <Section title="Not kept">
        <li>
          A copy of your repository. The temporary copy is deleted when the run ends. A short source
          file can still fit entirely inside an excerpt.
        </li>
        <li>
          Anything from files that look like they hold secrets by name; they are never opened.
        </li>
        <li>
          Text recognised as a secret is redacted before it is stored. Recognition works by pattern
          and can miss a secret, so do not rely on it.
        </li>
        <li>Source code or tokens in logs.</li>
      </Section>
      <Section title="Who else is involved">
        <li>GitHub provides the repositories.</li>
        <li>
          Supabase holds the database and sign-in, Render runs the API, Cloudflare serves this site.
        </li>
        <li>No AI provider receives anything. This page will change before one does.</li>
      </Section>
      <Section title="Your control">
        <li>
          Delete a result on its overview. It is hidden at once and its data removed afterwards.
        </li>
        <li>
          Disconnect GitHub at any time, or uninstall the App on GitHub. Saved results remain until
          you delete them.
        </li>
        <li>
          Deleting your account is not available in the application yet. Ask the owner of this
          deployment.
        </li>
      </Section>
    </div>
  );
}
