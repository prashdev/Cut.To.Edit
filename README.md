<p align="center"><img src="bundle/icon.png" width="120" alt="Cut To Edit"></p>

<h1 align="center">Cut To Edit</h1>

<p align="center"><b>Your editor takes two days. Cut To Edit takes one sentence.</b><br>
Turn a raw talking-to-camera clip into a finished short, inside the Claude or ChatGPT you already use.</p>

<p align="center">
  <a href="https://cuttoedit.netlify.app/download/CutToEdit.mcpb"><b>Download for Claude</b></a> ·
  <a href="https://cuttoedit.netlify.app/">Website</a> ·
  <a href="#install">Install</a> ·
  <a href="CHATGPT.md">ChatGPT setup</a> ·
  <a href="#how-it-works">How it works</a> ·
  <a href="LICENSE">Licence</a>
</p>

---

Cut To Edit is an AI video editor that runs as an extension for **Claude Desktop**, **Claude Code**, the
**ChatGPT app** (developer mode) and **Codex**. You give it a clip. It gives you back a vertical 1080×1920 MP4 for Reels, Shorts and
TikTok, with:

- pauses and retakes cut out, and several takes joined in script order
- word-timed captions in the style you choose
- motion graphics designed from what you actually say: counters, comparisons, checklists, app walkthroughs, logo
  reveals and more
- an original, copyright-free soundtrack and sound effects timed to every graphic
- colour grade, punch-ins, transitions and a person cut-out, so words can sit behind your head

It's free, needs no API keys and no new subscription, and **your footage never leaves your computer**.

## How it works

Say one line:

> **Edit my video with Cut To Edit**

You can also pick **Edit my video with Cut To Edit** from Claude's **+** menu. Cut To Edit then asks a short
questionnaire, one question at a time, each with a recommended default so you can reply with a number:

| # | Step | What you do |
|---|------|-------------|
| 1 | **Style** | Pick one of 6 styles from a picture menu. You can also say *"help me choose"* and it recommends one from your script and clips, or paste an Instagram reel link you love and it copies the look ([how](#clone-a-reel)). |
| 2 | **Clips and script** | Put your clip(s) in Downloads and say the names. Several takes are joined in order. It checks every line against your script. |
| 3 | **Storyboard** | Before anything renders, you see a numbered frame for every key moment (about 1 minute). Ask for changes: *"#3 bigger"*, *"faster"*. |
| 4 | **Fonts** | Keep the style's font or drop your own `.ttf` / `.otf` in Downloads. |
| 5 | **Brand colours** | Keep the style's colours, send hex codes, or give it your logo and it picks the colours. |
| 6 | **Your footage** | Only if your script shows real things (a place, a product, a surgery, a historical event) it asks for your stock clips or photos and suggests which lines they fit. Otherwise it draws illustrations. |
| 7 | **Extras** | Your own music, a logo watermark, more photos, or nothing. |
| 8 | **Your video** | A final storyboard if anything changed, then the finished MP4 is saved next to your original clip (10 to 30 minutes on a laptop). |

The order is built into the extension, not just suggested to the AI: the render tool refuses until every step is done
and the storyboard has been approved.

## Updating

When a new version is out, Cut To Edit tells you in the chat, with a one-line summary of what's new. Say **"update Cut To Edit"**:

- **Claude Desktop (from 1.7.2):** it downloads the new version itself. Quit Claude Desktop completely and open it
  again. If a rare update needs brand-new parts, it tells you to download the file once instead. (Still on 1.7.1 or
  older? Install the newest file from the website one last time; after that updates are automatic.)
- **ChatGPT, Codex, Claude Code:** it updates itself. Restart the app, or for ChatGPT, close the Cut To Edit window and
  double-click *Cut To Edit for ChatGPT* again.

Your saved styles and projects are kept.

## Community styles

Styles made and shared by other Cut To Edit editors, ideal if you're new and not sure what to ask for.

- **Use one:** say *"show me community styles"*. You get a picture menu with each style's name and who made it. Pick a
  number and it's added to your styles.
- **Share yours:** made or cloned a style you love? Say *"share my style"*. Cut To Edit puts a small file in your
  Downloads (the style recipe and a preview picture only: never your video, voice, script or files) and gives you a
  link to the [Share a style](https://github.com/prashdev/Cut.To.Edit/issues/new?template=share-style.yml) form. Sign
  in to GitHub (free), drag the file in, submit. Once it's reviewed it appears in everyone's menu with your name.

How the library works, and how to review submissions: [community/README.md](community/README.md).

## Clone a reel

Love how another creator edits? Paste the link:

> **Clone this reel for my video: https://www.instagram.com/reel/…**

TikTok and YouTube Shorts links work too, and so does a video file. Cut To Edit then:

1. **Fetches the reel to your computer** (nothing goes through our servers).
2. **Studies it:** every cut and what kind of transition it is (hard cut, punch-in, whip, zoom, flash, fade), camera
   moves, how much of it is the speaker vs b-roll, split screens, where the captions sit, how big they are, their
   colours and how many words they show, talking speed, music tempo and whether cuts land on the beat, sound
   effects, and the colour grade.
3. **Tells you in five plain lines** what makes that style, then saves it as a new style of your own ("Cloned: …"),
   with a picture in the style menu so you can reuse it.
4. **Shows a side-by-side:** the reel on top, your clip in that style underneath. Say what to change, or "looks good".
5. **Deletes the downloaded reel.** Only the style is kept.

It copies the **style**, never the content: not the creator's footage, music, logo or words.

**If Instagram asks for a login:** Instagram often only shows reels to logged-in visitors. Cut To Edit tries without a
login first. If that fails, it asks you before using the Instagram login from your web browser (Chrome, Edge, Firefox
or Safari; Firefox works most reliably), and only for that one download. You can always say no and download the reel
yourself instead: in the Instagram app tap **Share › Download**, put it in Downloads and say the file name. Private
accounts only work that way. Automated downloading isn't something Instagram's terms allow, so use it for the
occasional reference reel, not in bulk.

## Install

### Claude Desktop (Windows / macOS)

1. Download **[CutToEdit.mcpb](https://cuttoedit.netlify.app/download/CutToEdit.mcpb)**.
   On a Mac, use **[CutToEdit-Installer.zip](https://cuttoedit.netlify.app/download/CutToEdit-Installer.zip)**
   (macOS unzips `.mcpb` files when double-clicked).
2. **Windows:** double-click the file. **Mac:** unzip, then right-click `CutToEdit.mcpb` and choose
   **Open With › Claude**. If nothing opens, use Claude Desktop's menu instead: **Settings › Desktop app ›
   Manage** (next to Extensions) **› Advanced settings › Install Extension…** and pick the file. (Older Claude
   Desktop versions: **Settings › Extensions**.)
3. Click **Install** and make sure the switch is on. **Updating?** Remove the old Cut To Edit on that same
   Extensions page first, then install the new file.
4. Start a new chat and say *"Edit my video with Cut To Edit"*. Choose **Allow always** when asked. The first run
   downloads about 700 MB of models, once.

### Claude Code

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh          # Windows: powershell -c "irm https://astral.sh/uv/install.ps1 | iex"
claude mcp add cut-to-edit -s user -- uvx --python 3.12 --from git+https://github.com/prashdev/Cut.To.Edit cuttoedit
```

### ChatGPT

> **Full step-by-step guide with safety tips and troubleshooting: [CHATGPT.md](CHATGPT.md)**

Works in the ChatGPT app on the web with a Plus, Pro, Business, Enterprise or Edu plan, through developer mode.
ChatGPT can only reach tools on a public https address, so Cut To Edit starts on your computer and opens a private,
temporary tunnel to it. Your video still never leaves your computer.

1. Start it (the first run installs everything and downloads about 700 MB of models):

   ```bash
   # Mac / Linux
   curl -fsSL https://raw.githubusercontent.com/prashdev/Cut.To.Edit/main/install/chatgpt.sh | bash
   ```

   ```powershell
   # Windows (PowerShell)
   irm https://raw.githubusercontent.com/prashdev/Cut.To.Edit/main/install/chatgpt.ps1 | iex
   ```

   It prints an address like `https://some-words.trycloudflare.com/<secret>/mcp`. Keep the window open.
2. In ChatGPT: **Settings › Security and login › Developer mode** (on some accounts **Settings › Apps › Advanced
   settings**), switch it on.
3. **Settings › Apps › Create** (or chatgpt.com/plugins › **+** › *Add custom MCP server*). Name it *Cut To Edit*,
   paste the address, choose **No authentication**, tick *I understand*, then **Create**.
4. Start a new chat, pick **Cut To Edit** from the **+** menu and say *"Edit my video with Cut To Edit"*.

Next time, double-click **Cut To Edit for ChatGPT** on your Desktop. The free tunnel address changes every start, so
paste the new one into the app's settings in ChatGPT (or use `cuttoedit chatgpt --public-url https://your-tunnel` with
your own fixed ngrok or Cloudflare tunnel).

What keeps it safe: the address carries a long random secret (any other path gets 404), only the tunnel's host name is
accepted, it can only open files in Downloads, Desktop, Movies, Videos, Documents and Pictures, and it switches off when
you close the window. `cuttoedit chatgpt --new-secret` makes a new address if you ever shared the old one.

### Codex

Works in the Codex desktop app, the Codex CLI and the IDE extension (they share one settings file). Run this once, then
quit Codex completely and open it again:

```powershell
# Windows (PowerShell)
irm https://raw.githubusercontent.com/prashdev/Cut.To.Edit/main/install/codex.ps1 | iex
```

```bash
# Mac / Linux
curl -fsSL https://raw.githubusercontent.com/prashdev/Cut.To.Edit/main/install/codex.sh | bash
```

It installs (or updates) Cut To Edit and adds it to `~/.codex/config.toml` using the program's full path, so Codex
starts it straight from your computer with no tunnel or web address. It keeps the rest of your settings and saves a
backup first. To do it by hand, add this (use your own path) and restart Codex:

```toml
[mcp_servers.cut-to-edit]
command = 'C:\Users\you\.local\bin\cuttoedit.exe'   # Mac: '/Users/you/.local/bin/cuttoedit'
args = []
startup_timeout_sec = 180
tool_timeout_sec = 600
```

**"Cut To Edit couldn't connect" in the Codex desktop app?** Run the line above for your computer, then quit and reopen
Codex. If Codex also lists a *Cut To Edit* app marked **created by me**, that's the ChatGPT tunnel version synced from
your ChatGPT account. It only works while the ChatGPT window is open, so switch it off in Codex (keep it on in ChatGPT
on the web). Then put your clip in Downloads and say *"Edit my video with Cut To Edit, my clip is myclip.mp4"*. You
don't need to attach the clip to the chat.

## Styles

| Style | Looks like | Best for |
|---|---|---|
| Infotainment | Real footage with you cut out in the corner, big cream headlines with a yellow or coral italic word, deep-teal fact boards | Explainers with a presenter: places, local stories, science, facts and figures |
| Premium Launch | App windows, checklists, logo reveal, chat-app walkthrough, comment call to action | Product launches, founders, AI tools |
| Split Screen | You on the bottom half; b-roll, app windows, terminals and big text on the top half | Tech news, screen recordings, walkthroughs |
| Notebook Explainer | You in a photo card on paper, highlighter, hand-drawn circles and arrows | Calm teaching, podcast clips |
| Lime Spotlight | Huge lime keyword between small white words, red warning pop-ups, a glowing ring, a red strike-through, an amber spotlight | Opinions, myth-busting, creator tips |
| Paper & Gold | Airy natural light, one gold italic word per line, printed paper cards, a sticker of you on green felt, film-wrap sweeps | Lifestyle, study, calm storytelling |

Want a different look? Paste an Instagram reel link and Cut To Edit clones its style, or pick one from
[Community styles](#community-styles).

You can also add your own: send a reference video and Cut To Edit saves its pacing, captions, graphics and sound as a
new style.

## Requirements

- Windows 10/11, macOS 12+ or Linux, 8 GB RAM, about 2 GB free disk
- Claude Desktop, Claude Code, ChatGPT (Plus or higher, developer mode) or Codex
- A vertical clip of you talking (MP4/MOV, 15 to 90 seconds works best)

## Privacy

Cutting, transcription (NVIDIA Parakeet), the person cut-out (MediaPipe) and rendering (Chromium + FFmpeg) all run
locally. The AI model only sees the transcript and the preview frames you see in the chat, under your normal plan's
terms. Nothing is sent to us.

## Repository

```
cuttoedit/            the MCP server and editing engine (Python)
  server.py           tools: questionnaire, storyboard, render, styles, media, fonts
  playbook.md         the guided questionnaire and plan format the AI follows
  engine/             cut, transcribe, compose, music, sfx + HTML/JS graphics (templates/*.js)
  templates/          the 6 styles (template.json, example plan, preview)
bundle/               Claude Desktop extension manifest + build script (→ CutToEdit.mcpb)
docs/                 the website (GitHub Pages)
install/              one-line installers for Claude Code / Codex, and the ChatGPT starter
```

Build the extension yourself: `cd bundle && ./build.sh` (needs `uv` and `npm i -g @anthropic-ai/mcpb`).

## Licence

**Copyright © 2026 Prasheek Kamble. All rights reserved.**

Cut To Edit is **free to use, for personal and commercial videos**, under the
[Cut To Edit Source-Available License](LICENSE). The videos you make are yours.

The code is public so you can see exactly what runs on your computer. That is not permission to copy it: copying its
code into other projects, publishing modified versions or forks, reselling it, offering it as a service, or building a
competing product from it is not allowed without written permission. Infringing copies will be reported for takedown.

Third-party models, fonts and libraries keep their own licences: see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

Made by [Prasheek Kamble](https://github.com/prashdev). Questions and
bug reports go in [Issues](https://github.com/prashdev/Cut.To.Edit/issues).
