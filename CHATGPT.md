# Set up Cut To Edit in ChatGPT

Use Cut To Edit inside the ChatGPT app, the same way you use it in Claude: say *"Edit my video with Cut To Edit"*,
answer a few quick questions, and get a finished vertical video back.

**Time:** about 10 minutes the first time (most of it is a one-time download). About 1 minute after that.

---

## Before you start

You need:

- **A paid ChatGPT plan:** Plus, Pro, Business, Enterprise or Edu. Free accounts can't add custom apps.
- **ChatGPT on the web** (chatgpt.com) for the setup steps. Developer mode is switched on from the website.
- **A Windows or Mac computer** with 8 GB of RAM and about 2 GB of free space.
- **A vertical video of you talking**, saved in your Downloads folder.

> **Business, Enterprise or Edu accounts:** your workspace admin may need to allow developer mode / custom apps first.

### Why there's an extra step compared with Claude

ChatGPT can only connect to tools that are reachable on the internet. Cut To Edit runs on **your own computer**
(that's where your video and the video renderer are). So the starter opens a private, temporary link from ChatGPT to
your computer. While you edit, keep that window open. Close it and Cut To Edit switches off.

Your video is still edited on your computer. ChatGPT only sees the transcript and a few small preview pictures.

---

## Step 1: Start Cut To Edit on your computer

### Mac

1. Open **Terminal** (press `Cmd + Space`, type *Terminal*, press Enter).
2. Paste this line and press Enter:

   ```bash
   curl -fsSL https://raw.githubusercontent.com/prashdev/Cut.To.Edit/main/install/chatgpt.sh | bash
   ```

### Windows

1. Open **PowerShell** (press the Windows key, type *PowerShell*, press Enter).
2. Paste this line and press Enter:

   ```powershell
   irm https://raw.githubusercontent.com/prashdev/Cut.To.Edit/main/install/chatgpt.ps1 | iex
   ```

### What happens next

The first time, it installs everything and downloads about 700 MB of models. This takes 5 to 30 minutes depending on
your internet. When it's ready you'll see a box like this:

```
==============================================================================
  CUT TO EDIT IS READY FOR CHATGPT

  Your connector address (keep it private - it works like a password):

     https://some-random-words.trycloudflare.com/AbC123...xyz/mcp
  ...
==============================================================================
```

**Copy that address** (the line ending in `/mcp`). Leave the window open.

It also puts a shortcut called **Cut To Edit for ChatGPT** on your Desktop for next time.

---

## Step 2: Turn on Developer mode in ChatGPT

1. Go to [chatgpt.com](https://chatgpt.com) and sign in.
2. Click your name (bottom left) › **Settings**.
3. Open **Security and login** and switch on **Developer mode**.
   On some accounts it's under **Apps › Advanced settings › Developer mode** instead.
4. Read the warning and confirm.

You only do this once.

---

## Step 3: Add Cut To Edit as an app

1. In **Settings › Apps**, click **Create** (or go to chatgpt.com/plugins › **+** › **Add custom MCP server**).
2. Fill it in:

   | Field | What to enter |
   |---|---|
   | Name | `Cut To Edit` |
   | Description | `AI video editor that edits my talking-head videos` |
   | URL / Connection | the address you copied in Step 1 (ending in `/mcp`) |
   | Authentication | **No authentication** |

3. Tick **I understand and want to continue**, then click **Create**.

ChatGPT connects and lists Cut To Edit's tools (start_project, storyboard, render and so on). If it does, you're set.

---

## Step 4: Edit your first video

1. Start a **new chat**.
2. Click **+** next to the message box and choose **Cut To Edit** (you may need to click *More* to see it).
3. Say:

   > **Edit my video with Cut To Edit**

4. Answer the questions one at a time: style, your clip's file name, storyboard, fonts, colours, footage, extras.
5. If ChatGPT asks you to confirm a tool call, click **Confirm**. These calls only touch your video project.

The finished video is saved next to your original clip, named `<your clip>_edited.mp4`. Rendering takes 10 to 30
minutes on a laptop. Keep the Cut To Edit window open until it's done.

---

## Every time after that

1. Double-click **Cut To Edit for ChatGPT** on your Desktop.
2. Copy the new address it prints.
3. **Check if it changed.** The free link gets a new address every time it starts (the secret part stays the same).
   If it changed, go to **ChatGPT › Settings › Apps › Cut To Edit**, paste the new address and save (or delete the
   app and create it again).
4. Start a new chat and edit.

> **Want an address that never changes?** If you have your own [ngrok](https://ngrok.com) or named Cloudflare
> tunnel pointing at `http://127.0.0.1:8787`, start Cut To Edit with
> `cuttoedit chatgpt --public-url https://your-fixed-address` and add that address in ChatGPT once.

---

## Keeping it safe

- **Treat the address like a password.** Anyone who has it can use Cut To Edit on your computer while the window is
  open. Don't post it or share screenshots of it.
- **It can only open files in** Downloads, Desktop, Movies, Videos, Documents and Pictures (plus Cut To Edit's own
  folder). It can't reach anything else on your computer.
- **It only works while the window is open.** Close it when you're done.
- **Think it leaked?** Run `cuttoedit chatgpt --new-secret`. The old address stops working straight away. Then update
  the address in ChatGPT.
- Need another folder? Set `CUTTOEDIT_ALLOW_DIRS` to the extra folder(s) before starting it.

---

## Troubleshooting

| Problem | Fix |
|---|---|
| I don't see Developer mode | It needs Plus, Pro, Business, Enterprise or Edu, on the web. On work accounts, ask your admin to allow it. |
| ChatGPT says it can't connect / "Unsafe URL" | Use the `https://...trycloudflare.com/.../mcp` address, not `127.0.0.1`. Make sure the Cut To Edit window is still open. |
| It worked yesterday, not today | The free address changed. Copy the new one from the window and update it in Settings › Apps. |
| "Not found" error | Copy the whole address, including the secret part and `/mcp` at the end. |
| "Couldn't open the Cloudflare tunnel" | Check your internet. Office or school networks sometimes block it, so try home Wi-Fi or a hotspot. |
| "cuttoedit: command not found" | Close the window, open a new Terminal / PowerShell and run the Step 1 line again. |
| "...is outside the folders Cut To Edit may use" | Move your clip into Downloads and tell ChatGPT its file name. |
| Cut To Edit isn't in the + menu | Start a new chat. Check the app is switched on in Settings › Apps. |
| Codex desktop app says "Cut To Edit couldn't connect" | Codex runs Cut To Edit directly, no tunnel needed. Run the Codex line in the README (Windows: `irm https://raw.githubusercontent.com/prashdev/Cut.To.Edit/main/install/codex.ps1 \| iex`), quit and reopen Codex, and switch off the *created by me* Cut To Edit app inside Codex. |
| The first edit is very slow | The first run downloads models once. After that it's much faster. |
| Update to the newest version | Mac: `curl -fsSL https://raw.githubusercontent.com/prashdev/Cut.To.Edit/main/install/chatgpt.sh \| CUTTOEDIT_UPDATE=1 bash`. Windows: run `$env:CUTTOEDIT_UPDATE="1"`, then the Step 1 line. |

---

## For developers

```bash
cuttoedit chatgpt                  # HTTP server on 127.0.0.1:8787 + Cloudflare quick tunnel + secret path
cuttoedit chatgpt --port 9000      # different local port
cuttoedit chatgpt --public-url URL # your own tunnel; only that host name is accepted
cuttoedit chatgpt --no-tunnel      # local only, e.g. for testing with an MCP client
cuttoedit chatgpt --new-secret     # rotate the secret in <CUTTOEDIT_HOME>/chatgpt_token
cuttoedit http --port 8787         # same as --no-tunnel
```

- Transport: MCP streamable HTTP (stateless) at `/<secret>/mcp`. Any other path returns 404.
- DNS-rebinding protection is on: allowed hosts are 127.0.0.1, localhost and the tunnel's host. Allowed origins are
  chatgpt.com, chat.openai.com and platform.openai.com.
- File sandbox: video, image and font paths, render output, music and every path or `file://` link inside a plan
  must sit under the allowed folders. Project ids are validated.
- `cloudflared` is used from PATH if present, otherwise downloaded once from Cloudflare's GitHub releases into
  `<CUTTOEDIT_HOME>/bin`.
- Long jobs (setup, render) already run in the background and are polled (`check_task`, `render_status`), so they
  don't hit ChatGPT's tool time limits.
