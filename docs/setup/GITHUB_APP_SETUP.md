# Creating the GitHub App (repository access)

This is **not** the GitHub OAuth App you use for sign-in; leave that one alone. Make a **development** App now. A production App is optional in Phase 6 (the live site cannot submit yet) and lets you try connecting there.

Never paste the client secret or private key into chat, Git or a screenshot.

## 1. Create it
GitHub, your avatar, **Settings**, **Developer settings**, **GitHub Apps**, **New GitHub App**. Field names may differ slightly.

| Field | Development App | Production App (optional) |
|---|---|---|
| GitHub App name (globally unique) | e.g. `codeatlas-dev-<yourname>` | e.g. `codeatlas-<yourname>` |
| Homepage URL | `http://127.0.0.1:5173` | `https://codeatlas.ahamedali.workers.dev` |
| Callback URL | `http://127.0.0.1:5173/github/callback` | `https://codeatlas.ahamedali.workers.dev/github/callback` |
| Expire user authorization tokens | checked | checked |
| Request user authorization (OAuth) during installation | **unchecked** | **unchecked** |
| Device flow | unchecked | unchecked |
| Setup URL | `http://127.0.0.1:5173/github/setup` | `https://codeatlas.ahamedali.workers.dev/github/setup` |
| Redirect on update | checked | checked |
| Webhook, Active | **unchecked** | **unchecked** |
| Repository permissions | **Contents: Read-only** and **Metadata: Read-only**; nothing else | same |
| Organization and account permissions | none | none |
| Where can it be installed | Only on this account | Only on this account (change when others are to connect) |

## 2. Collect five values
1. **Client ID** (top of the App's page).
2. **Generate a new client secret**; copy it once into your password manager.
3. **Generate a private key**; a `.pem` file downloads.
4. **Slug:** the last part of the App's public address, `https://github.com/apps/<slug>`.
5. The callback URL from the table.

Encode the key onto one line (PowerShell; it goes to the clipboard, not the screen):

```powershell
[Convert]::ToBase64String([IO.File]::ReadAllBytes("$HOME\Downloads\<file>.private-key.pem")) | Set-Clipboard
```

Store the `.pem` in your password manager and delete it from Downloads.

## 3. Configure
**Local** (`.env` in the project root, never committed):

```
CAE_GITHUB_APP_CLIENT_ID=...
CAE_GITHUB_APP_CLIENT_SECRET=...
CAE_GITHUB_APP_PRIVATE_KEY_BASE64=...
CAE_GITHUB_APP_SLUG=...
CAE_GITHUB_APP_CALLBACK_URL=http://127.0.0.1:5173/github/callback
```

**Production (optional):** Render, `cae-api`, **Environment**: the same five names with the production App's values. All five or none, or the API refuses to start.

## 4. Verify
Restart the API, open **Repositories**, choose **Connect GitHub**, authorise, then **Install the App** and select only your test repositories; finish with **Continue with GitHub**. The page shows "Connected to the GitHub account <you>".

## Revoke or rotate
Uninstall: GitHub, Settings, Applications, Installed GitHub Apps, Configure, Uninstall. Leaked secret or key: generate a new one on the App's page, update the value, delete the old one.

## Common problems
| Symptom | Cause |
|---|---|
| "Connecting GitHub is not set up" | A value is missing or the API was not restarted |
| GitHub says the redirect_uri is not associated | `CAE_GITHUB_APP_CALLBACK_URL` differs from the App's Callback URL (`localhost` is not `127.0.0.1`) |
| "Not installed on your account yet" after installing | Installed on an organisation, or authorised with a different GitHub user |
| `connection could not be completed` | The page was reloaded or is over 10 minutes old; start again |
