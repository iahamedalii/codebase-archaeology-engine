# ADR-0016: GitHub App connection and installation ownership

- **Status:** Accepted (design approved with the Phase 6 plan, 2026-12-22, D-058). Resolves P-013 and SI-12.
- **Phase:** 6

## Context
D-014 makes installation ownership validation mandatory. GitHub warns that the `installation_id` in the post-installation redirect can be forged. `GET /user/installations` lists every installation a person can reach, including an organisation's when they can reach one repository in it.

## Decision
1. The server never accepts an installation id from a browser. The Setup URL's `installation_id` is ignored.
2. Connecting is an OAuth authorisation of the App. The API stores only the hash of a random `state`, bound to the account, valid 10 minutes, spendable once; at most 10 open at a time.
3. With the returned code the server reads the person's GitHub id and their installations, and links **only** an installation whose account type is `User` and whose account id is their own. The user token is then discarded.
4. **Personal accounts only.** Organisation support would need a per-repository permission check on every access; not built.
5. One connection per account. Disconnect empties the GitHub identifiers and keeps the row (the API role has no DELETE).
6. Tokens are minted when needed: read-only Contents and Metadata, limited to one repository for copying. Never stored.
7. The worker uses the run owner's connection only when the repository's owner is that connected account; otherwise the repository is copied anonymously.
8. No webhooks. Uninstalling is noticed at the next use, which then fails safely.

## Alternatives
Trusting the redirect's id (forgeable). Listing installations without checking the account (exposes others' repositories). Storing user tokens to filter by permission (a long-lived secret we do not need).

## Consequences
Organisation repositories cannot be analysed. A person signed in with Google can still connect GitHub: the identity used here comes from this authorisation, not from sign-in.
