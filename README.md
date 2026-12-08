# Herdr setup for Mac

Install the reference desktop on Apple silicon from a native Terminal. Git and Apple's Command Line Tools are required for cloning. If macOS asks to install the developer tools, finish that step and rerun.

```sh
git clone https://github.com/Vandermode/herdr-setup.git
cd herdr-setup
./install-macos.sh
```

Use your authenticated GitHub CLI (`gh repo clone Vandermode/herdr-setup`) or SSH to clone the private repository if preferred. Run the script again to resume an interrupted setup. It installs missing binaries under your user account, opens Herdr, and activates the pinned `main-powr` layout with Switchr, Browsr, Spacr, Reader/Files and the native Remote Control client. It also installs missing local Codex, Claude Code, Antigravity, Grok Build and GitHub CLI executables. Existing programs on PATH take precedence. Add `export PATH="$HOME/.local/bin:$PATH"` to your login shell if you want these commands in Terminal.

Open **Powr Pack → Switchr** to sign in to your Mac-local accounts. Open **Open Remote Workspace → Pair from Clipboard** to enroll this Mac with an existing share. Server accounts remain on their host. Windows-only Frieren layouts and session importers are outside this active Mac profile.

The installer also enables native Mac notifications when local or connected remote agents need input or finish. Allow **terminal-notifier** when macOS first asks. Click the banner to return to Herdr. On an existing Mac, run `git pull --ff-only` followed by `./install-macos.sh` from this checkout.

The [recipe](RECIPE.md) documents the components, manual installation and device pairing. [versions.json](versions.json) pins the sources and download digests. Keep sign-in tokens, private keys, workspace data and device invitations on their respective machines.
