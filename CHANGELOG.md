# Changelog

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
