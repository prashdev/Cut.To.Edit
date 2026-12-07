# Community styles

Styles made by Cut To Edit users and shared with everyone. Each folder holds a `template.json` (the style recipe)
and a `preview.jpg`. `index.json` lists them; Cut To Edit reads it when a user says *"community styles"*.

## How a style gets here

1. In Cut To Edit, the user says *"share my style"*. It packs the style into `CutToEdit-style-<name>.zip` in their
   Downloads (recipe + preview picture only) and gives them a link to the
   [Share a style](https://github.com/prashdev/Cut.To.Edit/issues/new?template=share-style.yml) form.
2. They drag the zip into the form and submit. That opens an issue labelled `community-style`.
3. The maintainer reviews it (try it on a clip with `use_community_style` from a local copy if needed) and adds the
   label **`approved-style`**.
4. The *Publish community style* GitHub Action downloads the zip, validates it again (no code, links, file paths or
   unknown fonts; the preview is re-encoded), adds it here, updates `index.json`, comments on the issue and closes it.

To add one by hand: `python scripts/community_add.py --zip CutToEdit-style-x.zip --author "Name"` then commit.
To remove one: delete its folder and its entry in `index.json`.
