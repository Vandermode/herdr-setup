# Herdr on a new Mac

Use this recipe to open an existing shared workspace from a Mac, work in local projects and restore the Reader-enhanced Files pane. Each section can be installed independently. The reference desktop on 2026-12-20 ran Herdr 0.1.21 and herdr-core 0.1.23.

For the complete preset on an Apple silicon Mac, clone this repository and run `./install-macos.sh` from its root. The script installs the desktop, controller, local CLIs, the Powr account menu, Mac browser integration and Reader. It activates the checked-in personal layout. The individual installation steps below are useful if only one component is wanted.

## Install Herdr

Check the chip in **Apple menu → About This Mac**. For Apple silicon, drag the official Herdr app into Applications, open it there, and finish Core setup. On an Intel Mac, the desktop app requires a source build. The Intel release of the Remote Control plugin alone does not provide the desktop app. [Herdr downloads](https://herdr.dev/download/)

In Terminal, check that the app and its CLI agree on the active layout. Add `~/.local/bin` to your login shell's PATH if necessary.

```sh
export PATH="$HOME/.local/bin:$PATH"
herdr-app --version
hc -V
herdr-app status
```

## Connect to an existing remote workspace

Only the native controller is required on a Mac that will use an existing relay share. The workstation owns its agent sessions and provider logins.

On a fresh **Apple silicon** installation, run the following in Terminal. This downloads the pinned controller, verifies the release digest before extraction and checks that Herdr can load the mod. It stops if a controller is already installed.

```sh
(
  set -eu
  mods="${HERDR_APP_HOME:-$HOME/.config/herdr-app}/mods"
  if [ -e "$mods/remote-control" ]; then
    echo "A controller is already installed. Check it before replacing it." >&2
    exit 1
  fi
  package=herdr-remote-control-macos-arm64.zip
  url=https://github.com/Vandermode/herdr-mobile-relay/releases/download/v0.28.0-powr-remote.1
  stage=$(mktemp -d)
  cd "$stage"
  curl -fL --retry 2 "$url/$package" -o "$package"
  printf '%s  %s\n' 0dfac566662a08a70140477f962b293a17101ba27bf71de3d04c1b1618a435ff "$package" | shasum -a 256 -c -
  unzip -q "$package"
  herdr-app check "$stage/remote-control"
  mkdir -p "$mods"
  mv "$stage/remote-control" "$mods/"
  herdr-app check "$mods/remote-control"
)
```

On the desktop managing the existing share, open **Powr Pack → Remote Control → Pair device → Copy pairing link**. Transfer the one-time invitation privately to the Mac. In the Mac Herdr command palette choose **Open Remote Workspace → Pair from Clipboard**. On subsequent launches choose **Connect**. The Mac stores its own device credential in Keychain. Verify that an existing shared session opens and that closing and reopening the Mac pane reconnects. [Controller release](https://github.com/Vandermode/herdr-mobile-relay/releases/tag/v0.28.0-powr-remote.1)

When the Mac has direct SSH access, Herdr also supports adding the workstation under **Settings → Machines**. The SSH workspace and the relay's shared-session pane provide different views. [Herdr guide](https://herdr.dev/guide/)

## Add Reader and Files for Mac projects

Open the Herdr layout in which you want the Files pane. Install Git, Python 3, Node.js 22 or newer and npm. Use the personal fork and its pinned revision. Run this block once in a fresh checkout location.

```sh
(
  set -eu
  mkdir -p "$HOME/Projects"
  cd "$HOME/Projects"
  git clone https://github.com/Vandermode/herdr-reader.git
  cd herdr-reader
  git checkout --detach c1d04b4cd5c49b7d78613de30702eab69ba89ce4
  ./scripts/install.sh --files
  herdr-app check "${HERDR_APP_HOME:-$HOME/.config/herdr-app}/mods/md-files"
)
```

Open a local project, click a Markdown file in **Files**, return with **← Files**, then try **Reveal in Finder** on a local file. If you later activate a different layout, rerun `./scripts/install.sh --files` from the existing pinned checkout with that layout active. [Reader fork](https://github.com/Vandermode/herdr-reader/tree/c1d04b4cd5c49b7d78613de30702eab69ba89ce4)

Reader renders display equations in Markdown automatically. Unchanged remote PDF pages, images on GNU stat hosts and originals opened with **Open locally** can be reused after a version check. **Reload** requests a fresh preview.

### Equations in Codex terminals

Use the [pinned desktop preview](https://github.com/Vandermode/herdr-app/commit/46a478fa549269d5ea978628d31c0eb45776ad80) with the Reader revision above. The prebuilt packages come from [the paired Windows and Mac build](https://github.com/Vandermode/herdr-app/actions/runs/53185869236). The installer checks their archive hashes and source revision. GitHub CLI must be signed in to download artifacts.

- On **Apple silicon**, run `./install-macos.sh --preview`. To reuse a saved ZIP, run `./install-macos.sh --preview-archive /path/to/macos-aarch64.zip`. You can also use `./install-macos.sh --build-preview` with Rust 1.95.0 and Zig 0.16.0 once the artifact expires. Quit Herdr and open **Herdr Preview**. Open the original **Herdr.app** to switch back.
- On **Windows x64** with an existing main-powr profile, first run `python scripts/update-workspace-windows.py PATH_TO_READER_CHECKOUT`. Then run `python scripts/desktop_preview.py --install-default`. The installer recognizes the pinned official 0.1.21 files or a previously installed preview. It preserves the original under **Herdr Official** and updates both **Herdr** and the normal `herdr-app.exe` path. To restore that path, run `python scripts/desktop_preview.py --restore`. Omit the install flag to add only **Herdr Preview**. Pass `--archive PATH_TO_ZIP` to use a saved copy of this exact build.

Both builds share a profile and Core. Fully quit any running Herdr process before opening the new build. On Windows, open **Herdr** after the default install. Windows may combine Start menu shortcuts that share a target. The older `--use-for-herdr` option only changes a shortcut and leaves direct EXE launches untouched. Use `--install-default` to migrate. The preview does not auto-update from the official feed.

Drag the divider between a terminal and the Reader preview. The preview follows the pointer while the terminal continues to show live output at its original width. Release the divider to fit the text to the new width. This also works with remote tmux sessions, including Codex and Antigravity.

Complete display equations between `\[ … \]` or `$$ … $$` render in their original rows in local and remote Codex panes, including labeled arrows such as `A \xrightarrow{\text{encode}} B`. **∑ Source** shows the TeX in all Codex panes. **∑ Render** turns typesetting back on. Selection and search reveal the original rows. Copying and `hc read` preserve the source. Partial, unsupported or oversized expressions stay as text.

Set `"terminal_math": false` in the desktop's `settings.json` to disable native math. The stock desktop provides **∑ Preview** for explicit Reader dock previews. No server changes are needed.

For work performed on the Mac itself, install the local agent CLIs you use and sign in on the Mac. To use GitHub from local projects, install GitHub CLI, check `gh auth status`, sign in with `gh auth login --hostname github.com --git-protocol https --web` if needed, and run `gh auth setup-git --hostname github.com`. Verify the selected identity with `gh api user --jq .login`. The Windows credential bridge, WSL distro setting and Wayland clipboard package apply only to the old machine. [GitHub CLI sign-in](https://cli.github.com/manual/gh_auth_login)

## Restore the rest of the desktop

The **+** menu shows **Grok** when the active workspace has the Grok CLI installed. The Mac installer supplies the official Grok Build executable on a fresh Mac. Complete its own sign-in on each machine where you use it.

The remote Switchr menu defaults to [persistent sessions](https://github.com/Vandermode/herdr-powrpack/blob/b9cb38dc54ef2022c3517db663b04bb2a962361e/README.md#persistent-sessions-on-a-remote-linux-machine). Update the desktop menu, Switchr sheet tabs, Powr panel, Switchr Agents list and remote Switchr. On the Linux machine, run `python3 -I scripts/herdr-safe.py install` from the pinned Powr Pack checkout. By default the helper uses the standard tmux server in an independent SSH login scope. If no server is running, create one from a separate SSH login with `tmux new -d -s anchor`. Confirm `~/.local/bin/herdr-safe list` succeeds.

For a dedicated server, choose a time when there are no active managed sessions. From a separate SSH login run `mkdir -p -m 700 "$HOME/.local/state/herdr-powrpack/private-tmux"` and `~/.local/bin/herdr-safe start-private`. The private directory selects a separate tmux socket. Existing sessions on the default socket stay there. After a reboot, repeat only the second command, then reopen **+**. The command keeps existing private sessions running.

When a Herdr terminal holder exits, compatible Core versions can reconnect kept tabs to their original tmux panes. The helper verifies terminal and process identities and skips shared or changed targets. If a tab stays at a shell prompt, use **+ → Resume on this machine** while the original process is still running. Losing the tmux server itself ends those processes. Only reopen saved conversations after verifying that their original processes have exited.

For a remote persistent **Terminal** or agent tab, **×**, right-click **Close** and the standard close shortcut (**Cmd+W** on macOS or **Ctrl+Shift+W** on Windows and Linux) offer a choice. When **End session** appears, press **Enter** or click it. **Esc** cancels. Ending closes the tmux pane and its shell or agent, which can interrupt running commands. Saved history remains. Separate background jobs may continue.

**Keep running** disconnects the tab and preserves the process and its conversation locks. Reconnect from **+ → Persistent sessions** before opening another copy of a thread. **Cancel** leaves everything open. Shared, split or unverified sessions cannot be ended from the dialog. For a persistent shell, the helper verifies the original launcher and foreground job again when you confirm. If the job changes, reopen the dialog. Connection loss and closing Herdr itself still preserve tmux.

For [new Codex threads on shared servers](https://github.com/Vandermode/herdr-powrpack/blob/b9cb38dc54ef2022c3517db663b04bb2a962361e/README.md#use-the-accounts-codex-app-server-by-default), update the Switchr menu, launcher and Linux helper. Create the private `~/.config/herdr-switchr/codex-launch.json` on each Linux host and WSL distribution with `{"version": 1, "mode": "shared"}`. Use mode `0700` for the directory and `0600` for the file. New numbered launches use the selected account’s managed server. Pair each computer or phone through `/rc` → **Add device** under the matching ChatGPT account and workspace. Existing terminals keep their original connections.

**Alt+Shift+A** opens [Resume Codex](https://github.com/Vandermode/herdr-powrpack/blob/b9cb38dc54ef2022c3517db663b04bb2a962361e/README.md#resume-codex-from-herdr) in the personal layout. Install the `switchr-resume` mod with the menu installer and keep `switchr_history.py` beside `switchr.py` on Linux and WSL. The list combines active desktop and CLI conversations from the signed-in `main` and `secondary` profiles on that machine. Search by title or ID, choose a row with **↑/↓**, press **Tab** to change the login or **Shift+Tab** to toggle folders, then **Enter** to resume. The overlay uses the installed Codex API and works without a custom CLI build. **Locked by main** identifies a writer even when the agent is idle. Join on main or close the conversation on its connected clients, select secondary, and press **Enter** once the lock clears. The picker checks visible locks every 2.5 seconds and verifies the selection on open. Keep any optional native picker binary, account map and `codex-resume.json` pin private.

To [share a saved Codex thread with desktop and Remote](https://github.com/Vandermode/herdr-powrpack/blob/b9cb38dc54ef2022c3517db663b04bb2a962361e/README.md#share-one-codex-thread-with-desktop-and-remote), configure the private thread and folder on the Linux host. When the saved space folder is stale, include the local space ID. Open **+ → Codex · shared** or press **Ctrl+Shift+A**, then **S**. If the thread is in use, finish its background jobs and quit the standalone Codex client first. Reopen the menu and press **Enter** on the preview when ready. The shortcut uses the existing `main` app server independently of the default for new threads. Keep individual thread and space IDs out of this repository.

In a remote space, open **+** and press the agent digit or **0** for a persistent shell. Detach with **Ctrl+B**, then **D**. Select a detached task directly in **+** or press **R** for the most recently active one. **T** shows all managed sessions. **T → M** starts or reconnects the optional pressure monitor. Press **Ctrl+C** inside the monitor to stop it. Installation leaves monitoring off.

**Resume on this machine** appears as soon as tmux replies, while the agent and account lists continue loading. After updating the desktop menu and the Linux helper, use **×** beside a detached session in **+** or **T** to end it without reconnecting. Check the program and machine, then press **Enter** or click **End session**. **Esc** cancels. The menu stays open after each confirmed exit. The helper rechecks the launcher, pane and foreground job before closing. Attached, shared, split or unverified sessions have no **×** in these lists. Separate background jobs may keep running.

For Linux Bash logins that source `~/.bashrc`, run `python3 -I scripts/fast-resume.py install` from the pinned Powr Pack checkout to skip repeated shell startup during reconnects and handle consecutive holder failures. If many ordinary shells initialize Conda during recovery, use `python3 -I scripts/fast-resume.py install --conda-prefix "$HOME/anaconda3"` with your actual prefix. The installer verifies the standard base activation and saves a backup under `~/.local/state/herdr-powrpack/`. Fresh agents and ordinary SSH logins keep the usual profile. Run `python3 -I scripts/fast-resume.py remove` to undo both Bash changes without discarding unrelated edits.

New persistent sessions hide their own tmux bar, use the available terminal size and pass through truecolor where supported. Reconnecting preserves the existing CLI and its original environment. Switchr **Start** uses the same remote persistent launcher. Login and local tabs stay direct.

Persistent **Gemini (Antigravity)** sessions use tmux history. With the dedicated Herdr server and standard wheel bindings, each scroll report moves one line, starting with the first upward movement. This applies to single-pane Antigravity sessions. Codex and Claude Code keep their own mouse handling. The default server and custom bindings stay unchanged. After updating the helper, run `~/.local/bin/herdr-safe start-private` over a separate SSH connection to apply this to open private sessions without restarting them. New Antigravity launches on that server apply it automatically.

Scroll back to the bottom or press **q** in copy mode to return to live output. Hold **Shift** while dragging to select text in Herdr.

Persistent Codex takes the Herdr foreground and background at launch. The mouse wheel scrolls its history. Use **Shift** while dragging for Herdr selection. On the Linux host, run `python3 -I scripts/herdr-safe.py install-theme` from the pinned Powr Pack checkout to add the optional Herdr Paper theme. With a white background, new managed Codex sessions use the theme for status and code colors. No Codex login or configuration file changes are needed. The desktop preset sets `minimum_contrast` to 4.5 for terminal text across Herdr. Set it to 1.0 to keep all original terminal colors.

For managed single-pane agents, `herdr-status` relays reported status and progress to attached Herdr clients. A parked Claude front end can display an active background job. The relay uses that job's state when it finds a unique matching pane and verified worker. **Connected** indicates a live CLI with no reliable state. Completion alerts depend on receiving a turn while attached.

An optional reply suggestion after a completed turn can leave Claude marked as blocked. The relay checks the result and the worker before showing **Idle**. Once a request clears, a busy worker and an active job show **Working** even if the summary still says blocked or shows the previous turn as done. A fresh completion time ends the turn. Explicit permission requests, questions and sign-in prompts still show **Needs you**.

Run `~/.local/bin/herdr-status repair` once after an upgrade to recover older Claude sessions with verified session records and no pipe. Existing relays keep running their original version. New launches use the updated helpers. Selecting a different account from the agent's context menu opens a separate persistent tab and leaves the original running.

For one ordinary launch, press **N** before the agent digit. Reopening **+** restores the remote tmux default. Local workspaces and the standard **Ctrl+Shift+T** terminal shortcut keep their original behavior.

The reference machine used **main-powr**, with Browsr, Spacr and Switchr enabled, **Priority** ordering in Agents and Reader attached to Files. Its zoom was 120%. Frieren Journey and Frieren Pixel were installed as optional layouts.

In **Agents**, hover over a truncated title to read it in full. Custom pane and single-agent tab names take priority. Switchr shows live Codex and Claude titles beside the folder and keeps the account badge on the right. Remote Antigravity titles require the foreground CLI's open conversation lock and local title index. Without a reliable match the row uses the app name.

Keep each managed tmux session to one window and one pane. Use Herdr's split controls for additional agents. Windows alerts for managed tmux agents check the session, pane and inner process instance at delivery and again on activation. Alerts from before this update may no longer open a tmux target. Detaching every client stops live alerts. Multiple shared clients can each receive the same completion.

To involve another agent, right-click the agent you want to reach in **Agents** and choose **Copy Collaboration Prompt**. Paste into the coordinating agent and add your instructions after `[My request]`. For example, “Have the selected agent write a new HTML report. Use the existing report as reference only. Check the new file and give me its path.” You can also ask for a read-only review, divide the work between the agents or just relay a message. Copying the prompt sends nothing.

The Mac installer updates the desktop. For remote sessions, also update [Switchr on the Linux host](https://github.com/Vandermode/herdr-powrpack#switchr) to the Powr Pack revision in [versions.json](versions.json). When you run `codex resume <thread-uuid>` in a plain Linux shell, Switchr checks the live thread lock and the Codex server's control socket before showing the account badge, live title and available subagents. If the account cannot be verified, the badge stays blank. A recovered badge does not enable account switching.

The Powr Pack installer sets up Linux browser integration and a systemd user service. This repository uses the revision in `versions.json` with a Mac-specific browser launcher. Browsr gets its own Chrome for Testing profile. Switchr creates a pending `secondary` Codex alias on first setup. Sign in to each local account in the Powr panel. The Linux Claude session-name service and optional Windows Frieren layouts are outside this profile.

For the right-hand document viewer and native link highlighting, see [the preview installation instructions](README.md#right-side-file-previews). The standalone Files command above only connects the Files pane.

### Workspace tools and continuous previews

The full profile installs Reader's continuous PDF view, code and log previews and **Jobs**, **Transfers** and **Dictate** below Agents. Cmd-click a source citation such as `train.py:12-17` and check its selection in the same dock used for PDFs. The file handler comes before the download fallback. No separate Viewr installation is needed.

**Jobs** checks the local machine and connected Herdr Core machines for Slurm. If the cluster is behind a workstation, set up the route once on each desktop.

1. Run `hc machine ls` on the Mac and check that the workstation is connected. The route's `on` field must match the machine name on this Mac. Confirm that the workstation can already log in to the cluster without prompts.
2. Store [Reader's route file](https://github.com/Vandermode/herdr-reader#code-and-workspace-tools) at `~/.config/herdr-app/data/workspace-tools/routes.json` on the Mac. With a custom profile, use `$HERDR_APP_HOME/data/workspace-tools/routes.json`. If you already use the same gateway from Windows, you can privately transfer just that file from `%USERPROFILE%\.config\herdr-app\data\workspace-tools\routes.json`. Merge entries if the Mac already has routes.
3. Give each cluster a unique name. The optional `key` path belongs to the workstation. To try the local Core's SSH configuration first, add `"preferLocalSSH": true` to that route. Keep this private file and all keys out of Git. Select **Refresh** to reload the routes.

With a single cluster, look for **ORIX Jobs** or your cluster's name below **Agents**. With multiple clusters, select a tab such as **ORIX** or **IBEX**. Each tab has its own count, queue, recent completions and resource details. Click the selected tab to collapse it. Herdr remembers the tab and keeps the height you set by dragging the panel edge. **Expand** opens the selected queue, and **Refresh** checks that cluster. All clusters refresh every minute and when the connection changes.

Each job shows its GPU count and model when available, CPUs and system RAM. **Req.** identifies pending requests. Hover over a row for the full device name. With the sidebar hidden, open **Search or run** (Cmd-Shift-P on macOS, Ctrl-Shift-P on Windows), type `slurm`, and select **Slurm Jobs**.

**Transfers → +** browses a machine and prompts for a local destination. A paused transfer can resume if its source is unchanged. Keep the partial directory beside the destination until completion.

For optional offline dictation, run `bash ~/.config/herdr-app/mods/workspace-tools/setup-voice.sh` on this Mac with Homebrew installed. The model download is about 574 MB. Cmd-Shift-M opens the draft when that shortcut was available on installation. Click Record to begin. Copy the reviewed text into the intended agent.

To update an existing Windows main-powr profile with the Reader renderer already installed, run `python scripts/update-workspace-windows.py PATH_TO_READER_CHECKOUT` from this repository. The full Reader checkout must contain the pinned commit and its previous version. This command verifies and backs up the affected files. It preserves unrelated layout and shortcut changes. Ctrl-Shift-M opens Dictate if available. Run the voice setup script from Ubuntu WSL using the mounted Windows path to the mod. The Mac and Windows installs keep their own host configuration and transfer state.

The Mac preset installs the Powr Pack notification listener as a per-user LaunchAgent. It listens for local and connected remote Core sessions reporting `blocked` or a finished turn. Notification Center shows the agent, machine and workspace. Click to return to Herdr and select the original session when Core can identify it. Allow **terminal-notifier** on the first notification. For banners over other applications, choose **Banners** or **Alerts** in **System Settings → Notifications → terminal-notifier** and allow notifications in the current Focus mode. [Notification listener and uninstall instructions](https://github.com/Vandermode/herdr-powrpack#macos-agent-notifications)

### Windows SSH for a WSL-backed desktop

When the Windows desktop selects an Ubuntu WSL backend, check `hc machine ls` inside that
distribution. The native Windows CLI has its own machine list. A `needs_login` line can
mean the Windows SSH client has a working identity while Linux SSH has none.

On a fresh setup, replace `lab` with a trusted, simple SSH alias from the Windows
OpenSSH configuration. In WSL, first check the hostname with batch login and strict
host-key verification. The workstation must already run the intended Herdr Core.

```sh
via='/mnt/c/Windows/System32/OpenSSH/ssh.exe -x -T -a -o BatchMode=yes -o StrictHostKeyChecking=yes -o ClearAllForwardings=yes -o ConnectTimeout=10 -o ServerAliveInterval=15 -o ServerAliveCountMax=3 lab'
/bin/sh -c "$via hostname"
hc machine add --via "$via" --name lab
hc machine ls
hc exec --on lab -- hostname
```

Use only a fixed trusted command for `--via`. Core stores the command and reuses it
on reconnect. Windows keeps the private key. No change to Linux SSH defaults or
the workstation's authorized keys is needed. This route requires network access
to the host. It does not provide an internet relay.

For an existing disconnected entry, preserve its name, remote session and Core ID.
Back up the local Core machine registry privately. Probe the new route in an isolated
Core session and check that its ID matches before replacing the disconnected entry.
The desktop matches workspaces to the original machine name. Check both
`hc machine ls` and `hc ls` after the switch. Leave remote terminals running.
Never commit the registry, host configuration or key material.

**Transfer check.** The app launches commands through `hc exec`, whose child processes
end with the command. The pinned worker uses `hc run --bg --rm` for downloads. Run
`python3 -I tests/transfer-core.py` in the pinned Reader checkout to verify this path
between isolated Core sessions without accessing the workstation.

## Keep this reproducible

Keep this file as `RECIPE.md` in the `herdr-setup` repository. Track the plugin revisions, release digests, preferred layouts and intentional shortcut overrides there. Keep plugin code in its existing forks. Record the app and Core versions that pass the Mac checks whenever updating a pin. Recreate local project paths on each computer and pair each device independently. Keep OAuth tokens, SSH keys, pairing invitations, conversation history and the app's live data directories out of version control.
