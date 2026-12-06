# Changelog

## 1.2.0 (2026-12-07): works in ChatGPT
- **ChatGPT app support.** `cuttoedit chatgpt` (or the one-line ChatGPT starter in `install/`) serves the same tools
  over streamable HTTP, opens a free Cloudflare quick tunnel and prints a private https address to add in ChatGPT
  (developer mode > Apps > Create). The editing still runs on your computer.
- Safety in ChatGPT mode: a long random secret in the address (other paths get 404), only the tunnel's host name and
  ChatGPT's origins are accepted, file access limited to Downloads, Desktop, Movies, Videos, Documents, Pictures and
  Cut To Edit's own folder (paths inside plans are checked too), and project ids are validated.
- `cuttoedit http --port N` for a plain local HTTP server; `--public-url` to use your own tunnel (ngrok, named
  Cloudflare tunnel); `--new-secret` to change the address.
- Installers leave a "Cut To Edit for ChatGPT" launcher on the Desktop.

## 1.1.0 (2026-12-07): four new styles
- **Talking Head + Motion**: captions drawn behind the speaker when they stay readable (each line is checked against
  the person cut-out; otherwise it moves or comes in front), never on the face (new face detection) or on a pop-up;
  a camera that never sits still (wide/tight switches, drift, handheld sway, whip zooms); new pop-ups: head ring,
  chat bubble, warning pill, viewfinder, glass pill, red strike-through; blinds wipe.
- **Split Screen**: speaker on the bottom half, kept centred on the face; b-roll, screenshots, app windows (terminal,
  table, list, image), flowcharts, counters and headlines on the top half; captions on the seam; hook-then-split.
- **Creative Podcast**: cuts and transitions snapped to the music beat (new beat detection), whip / zoom / spin
  transitions, 2-up and 3-up split panels, freeze frames, b-roll speed ramps, name tag, thin captions with a bold
  word coloured from the speaker's clothes, full-screen type slams, chunky headlines over b-roll.
- **Vox Explainer**: voiceover-led paper collage - pinned polaroids, red string, torn halftone clippings, cut-out
  stickers, title plates, a magnifier, a retro TV, red circles, ink-blot exits, serif captions.
- Fix: music no longer fails for plans without full-screen cards.

## 1.0.0 (2026-12-04): public launch as Cut To Edit
- Renamed from EditAgent to **Cut To Edit**. The data folder moves from `~/.editagent` to `~/.cuttoedit`
  automatically, keeping downloaded models.
- The guided questionnaire is enforced in code, in this order: style, clips and script, storyboard, fonts, brand
  colours, footage (only when the script needs it), extras, final storyboard, render. `save_choices` tracks the
  answers. `render` refuses until every step is done, and asks for the storyboard again if anything changed after it.
- The storyboard is always shown before the full video.
- New `how_to_use` tool (install, connect, use) and an "Edit my video with Cut To Edit" starter prompt.
- New `watermark` overlay for a logo. Extras step for your own music, logo or photos.
- Pause removal adapts to each room's background noise. Soft word starts are kept.
- 9 styles, including Gen Z Chaos and Premium Launch. New `stack` caption style (editorial word-by-word build).
- Readable source in the extension bundle. Source-available licence. Third-party notices, including OFL font licences.

## 0.1 – 0.6 (December 2026): private betas as EditAgent
- Template library, reference-style cloning, storyboard, b-roll, brand colours, multi-take joining.
