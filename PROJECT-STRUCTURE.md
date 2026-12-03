# Gunfishing Project Structure

## Overview

Gunfishing uses a Blender → Python → GLB pipeline for 3D assets, with Three.js previews where useful. Files are organised by **production stage**, not by file type alone, so each asset version keeps its editable source, runtime export, textures, review evidence, and delivery files together. Standalone web demos live in the top-level `demos/` directory.

The current accepted character is `angler-v4`. Locomotion is versioned separately as `angler-locomotion`. Earlier character iterations are preserved under `archive/` rather than mixed into the active asset directories.

New assets use `assets/characters/<asset-id>/`, `assets/props/<asset-id>/`, or `assets/environment/<asset-id>/` as appropriate. Start with a README or brief for asset-specific requirements, and add only the stage directories needed. Keep [shared art direction](ART-STYLE.md) at the project root and per-asset art and technical notes with the asset.

## Design goals

- Keep one obvious source of truth for each asset.
- Separate editable source from generated runtime files.
- Keep visual review evidence beside the asset it evaluates.
- Preserve earlier iterations without cluttering active work.
- Make scripts and validation commands deterministic.
- Record hashes and counts so exports can be verified.
- Support future modular characters, wardrobe variants, and additional animation sets.

## Directory map

```text
gunfishing/
├── AGENTS.md
├── PROJECT-STRUCTURE.md
├── ART-STYLE.md
├── index.html
├── opencode.jsonc
├── package.json
├── package-lock.json
├── vite.config.js
├── demos/
│   ├── README.md
│   ├── angler-v4/
│   │   └── technique-demo.html
│   └── angler-locomotion/
│       └── movement-demo.html
├── tools/
└── assets/
    └── characters/
        ├── reference/
        │   └── angler-concept.jpg
        ├── archive/
        │   ├── angler-v1/
        │   │   ├── source/
        │   │   └── review/
        │   ├── angler-v2/
        │   │   ├── source/
        │   │   ├── export/
        │   │   └── review/
        │   └── angler-v3/
        │       ├── source/
        │       ├── export/
        │       └── review/
        ├── angler-v4/
        │   ├── source/
        │   ├── export/
        │   ├── textures/
        │   ├── review/
        │   ├── delivery/
        │   ├── README.md
        │   ├── checksums.sha256
        │   └── manifest.json
        └── angler-locomotion/
            ├── source/
            ├── export/
            ├── preview/
            ├── review/
            └── manifest.json
```

## Directory rationale

### `reference/`

Contains the original concept and authoritative visual references.

References are kept outside individual model versions because they guide every iteration. Scripts should read from here rather than copying the concept into each version folder.

### `archive/`

Contains superseded character iterations:

- `angler-v1`: initial source and preview
- `angler-v2`: early source, export, and review renders
- `angler-v3`: refined source, export, and review renders

Archived versions remain available for comparison, rollback, and pipeline rebuilding. They are not active runtime assets.

### `source/`

Contains editable Blender files.

This is the authoritative modelling and rigging state. A `.blend` file may contain the packed atlas, materials, armatures, shape keys, and equipment rigs. Source files are never treated as generated output.

### `export/`

Contains engine-ready files such as GLB.

Exports are derived from the source and validators. They are kept separate so runtime assets can be found, copied, or deployed without opening Blender.

### `textures/`

Contains standalone texture assets extracted or generated from the source.

For V4, `angler-v4-atlas.png` is an exact copy of the packed image inside the Blender file. Keeping it externally makes the texture easier to inspect, edit, version, or reuse.

### `review/`

Contains evidence used to accept or reject an iteration:

- Review notes and scores
- Matched concept/model comparisons
- Orthographic turnarounds
- Portrait and profile studies
- Equipment views
- Demo screenshots

Binary `.blend` files cannot be visually diffed in Git, so review images and notes are part of the checkpoint.

### `preview/`

Contains lightweight animation presentation files:

- MP4 playback clips
- Animated WebP previews
- Pose sheets

Preview files communicate motion without requiring the recipient to open the Blender source.

### Top-level `demos/`

Contains standalone Three.js demos, kept separate from versioned character assets.

Every demo must be a Vite HTML entry and use Three.js. To add one, create an HTML file under `demos/<demo-name>/` and import `three` from its module script. `vite.config.js` discovers `demos/**/*.html` automatically alongside `index.html`. Reference assets loaded from JavaScript with `new URL(relativePath, import.meta.url)` using a literal relative path so Vite can include them in the build.

The [V4 technique demo](demos/angler-v4/technique-demo.html) loads its GLB from `../../assets/characters/angler-v4/export/angler-v4.glb` and exposes the baked atlas, unlit display, toon ramp, rim light, outlines, equipment, auto-rotate, and light controls.

### `delivery/`

Contains packaged handoff files.

The existing delivery ZIP is preserved as shipped. Its internal layout is historical and is not automatically rewritten when the working directory is reorganised.

### `manifest.json` and `checksums.sha256`

`manifest.json` records:

- Asset name and semantic version
- Blender version
- Source/export/texture/review paths
- Important triangle and bone counts
- Every file's relative path, byte size, and SHA-256

`checksums.sha256` provides a standard `sha256sum -c` verification file for V4.

Regenerate both with:

```bash
python3 tools/write_asset_manifests.py
```

## Asset lifecycle

```text
Concept and references → user approval
    ↓
Unstyled Blender blockout → user approval
    ↓
Rough motion or interaction, where relevant → user approval
    ↓
Model, materials, and animation polish as needed
    ↓
GLB export, matched final renders, and validation
    ↓
Final candidate → user approval and coordinator signoff
    ↓
Three.js demo / delivery
```

A new iteration should follow the applicable [human approval checkpoints](AGENTS.md#human-approval-checkpoints) without overwriting the last accepted version.

## Version control practice

- Git tracks scripts, documentation, configuration, and review notes.
- Git LFS tracks `.blend`, `.glb`, textures, videos, image previews, and delivery archives.
- Accepted milestones are tagged, such as `angler-v4-baseline` and `locomotion-complete`.
- Risky experiments belong on a branch.
- Generated files are committed with the source and evidence that produced them.
- Temporary renders, caches, dependencies, logs, and Blender autosaves are ignored.

## Adding a new character or major iteration

1. Copy the previous accepted version to a new version directory or branch.
2. Keep the same `source/export/textures/review` stage structure.
3. Update the relevant build script paths.
4. Render the standard review views.
5. Run export and articulation checks.
6. Add or update the manifest and checksums.
7. Commit the source, export, evidence, and metadata together.
8. Tag the version only after final signoff.

## Validation commands

```bash
# Validate the V4 GLB, weights, morphs, and articulation
blender -b assets/characters/angler-v4/source/angler-v4.blend \
  --python tools/check_angler_export.py

# Validate locomotion, foot drift, and animation loops
blender -b assets/characters/angler-locomotion/source/angler-locomotion.blend \
  --python tools/check_angler_walk.py

# Regenerate manifests and V4 checksums
python3 tools/write_asset_manifests.py

# Verify V4 checksums
(cd assets/characters/angler-v4 && sha256sum -c checksums.sha256)

# Verify Git LFS objects
git lfs fsck

# Run the development demo
npm run dev -- --port 5173

# Build the root page and all demos
npm run build

# Verify the production build
npm run preview
```

## Current packaging note

Deploy the full `dist/` directory. It contains the demo launcher, each demo's HTML at its own URL path, and Vite-generated JavaScript and runtime assets.
