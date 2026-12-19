# Herdr setup for Mac

Install the reference desktop on Apple silicon from a native Terminal. Git and Apple's Command Line Tools are required for cloning. If macOS asks to install the developer tools, finish that step and rerun.

```sh
git clone https://github.com/Vandermode/herdr-setup.git
cd herdr-setup
./install-macos.sh
```

You can use the GitHub CLI (`gh repo clone Vandermode/herdr-setup`) or SSH to clone the repository if preferred. Run the script again to resume an interrupted setup. It installs missing binaries under your user account, opens Herdr, and activates the pinned `main-powr` layout with Switchr, Browsr, Spacr, Reader/Files and the native Remote Control client. It also installs missing local Codex, Claude Code, Antigravity, Grok Build and GitHub CLI executables. Existing programs on PATH take precedence. Add `export PATH="$HOME/.local/bin:$PATH"` to your login shell if you want these commands in Terminal.

Open **Powr Pack → Switchr** to sign in to your Mac-local accounts. Open **Open Remote Workspace → Pair from Clipboard** to enroll this Mac with an existing share. Server accounts remain on their host. Windows-only Frieren layouts and session importers are outside this active Mac profile.

The installer also enables native Mac notifications when local or connected remote agents need input or finish. Allow **terminal-notifier** when macOS first asks. Click the banner to return to Herdr. On an existing Mac, run `git pull --ff-only` followed by `./install-macos.sh` from this checkout.

The [recipe](RECIPE.md) documents the components, manual installation and device pairing. [versions.json](versions.json) pins the sources and download digests. Keep sign-in tokens, private keys, workspace data and device invitations on their respective machines.

## Slurm Jobs

In Herdr, press **Cmd-Shift-P**, type `orix` or `slurm`, and select **Slurm Jobs**. You can also open **Jobs** below **Agents**. A single configured cluster appears by name, for example **ORIX Jobs**.

For a queue reached through a workstation, follow the [gateway setup](RECIPE.md#workspace-tools-and-continuous-previews). Store the route in the Mac's local Herdr profile. It stays separate from the public installation files.

## Right-side file previews

The Apple silicon installer includes the Reader preview mods and compiles the local PDF renderer with Swift. A normal click stays in Codex. **Command-click** a supported terminal file link to open it directly in Reader. To transfer a file from the Codex sidebar, click **Preview** in the pane header. Only that explicit action uses the English file-panel prompts in Codex CLI 0.177.1 to request the path and hide the sidebar.

**Open locally** opens local originals or independent copies of remote files (up to 100 MiB) with the default Mac application. Local edits to copies do not sync back. Remote PDF previews require Python 3 and Poppler (pdfinfo and pdftoppm) on the host. See [Reader](https://github.com/Vandermode/herdr-reader) for supported formats.

## Native terminal math and link highlighting

With **Herdr Preview**, Codex display equations appear in place between the surrounding paragraphs. Use **∑ Source** to see the original TeX or **∑ Render** to show the equations again. [Preview setup and rollback](RECIPE.md#equations-in-codex-terminals) covers Windows and macOS.

On Windows x64 with the pinned 0.1.21 installation, run `python scripts/desktop_preview.py --install-default`. This updates the normal `herdr-app.exe` path and saves the original as **Herdr Official**. Fully quit Herdr and open **Herdr**. If the header still says **∑ Preview**, the stock process is active. Both builds report version 0.1.21.

On Apple silicon, run `./install-macos.sh --preview` to use the pinned GitHub Actions build. This requires a signed-in GitHub CLI and an unexpired artifact. The installer verifies its SHA-256 and source revision. To build locally after the artifact expires, install Rust 1.95.0 and Zig 0.16.0 and run the following in this checkout.

```sh
./install-macos.sh --build-preview
```

Quit Herdr and open **Herdr Preview** from the user Applications folder. The [pinned desktop fork](https://github.com/Vandermode/herdr-app/commit/31a141573f264c7d2b8c22e18cec43e38f301c94) shares your existing core and configuration. It is locally signed and does not install official desktop updates. The original Herdr.app stays available. Without a preview option, the profile uses the existing desktop or installs official 0.1.21 on a fresh Mac. Upgrade older desktops to at least 0.1.21 before using terminal link handlers.

The [100 MiB upload fork](https://github.com/Vandermode/herdr-core/tree/feature/stream-100mib) is maintained separately. This installer preserves an existing hc installation and uses the official package when hc is absent.
