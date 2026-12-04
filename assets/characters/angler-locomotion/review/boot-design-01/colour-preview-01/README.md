# Angler boots — colour preview 01

**Review the colour grouping only.** The fitted boot geometry is unchanged. The user accepted the noticeable fastening defect for this preview, not for motion or production. The shaft retains its bare opening; no cuff, heel loop, floating panel, or collar substitute was added.

[Matched close views and study swatches](colour-sheet.png) · [Character context](character-context.png) · [Preview blend](angler-boot-colour-preview-01.blend) · [Validation](validation.json) · [Checksums](SHA256SUMS)

## Look

- Brown leather shaft and heel, navy over the existing instep faces, and a darker, warm leather strap. The gold accents stay on the fitted hoops. The cap is brighter and more golden than the muted ochre rubber sole; this separates toe from sidewall without painted edge highlights. Palette direction follows the archived concept’s hero and material guide; the sheet lists the study’s own unshaded sRGB midtones, not sampled reference pixels.
- The navy uses 49 existing quads per upper. The leather continues uninterrupted around the opening. In a preliminary colour render the widest top navy face row left a blue point above the strap on the far boot; three of those faces per side were left leather in the final assignment. No geometry or fit variant was built.
- The bind front and front three-quarter cameras and the Walk f18 Riverside-distance approximation match [the fitted neutral review](../fastening-fit-01/neutral-context.png). The fitted neutral sheet had no true side; this sheet reuses the neutral blockout’s side direction at the same scale as the fitted close views and renders both halves from that camera. The larger full-character portrait is Idle f1, not gameplay scale.
- At Walk f18, the brown leather and ochre sole read as the dominant groups. The camera looks from behind, so it shows only glimpses of the navy and cap; it does not establish that the strap and brass hoop are legible at gameplay distance. The front and three-quarter panels show those separations at close scale.
- The saved file has six isolated preview materials, appended only to the ten visible boot meshes. Colour preview shading uses three bands evaluated from the surface normal and a fixed world-space key in Blender, not baked lighting or a production metal response. Solid Material colour can show the flat boot midtones; use Blender Material Preview or Eevee to see the node shading and the original body materials. Review poses, cameras, neutral clay, compositing background and omission of the source rod/net are render-session only. Saved source visibility is retained.

## Validation and limits

- Started from [`fastening-fit-01/angler-boot-fastening-fit-01.blend`](../fastening-fit-01/angler-boot-fastening-fit-01.blend), SHA-256 `fb0d9f9ba4b51d6e3d4b106b3191f91a23aa4d818bbcc8b173a6e2ffe807f649`.
- Preview blend SHA-256: `4a9c7930c81204f4e2f324bce8fb5a17e600ec821ef01b557ee3b90e8eb72b4d`.
- Reopened in Blender 4.5.16 LTS. Mesh topology, position, normals, UVs, and vertex-group/weight snapshots agree; the visible boots still have 2,720 triangles apiece. Only boot material slots and face material indices differ. Original material graphs, packed character atlas, nonboot bindings, checked scene state, visibility, rig/rest bones, sockets, and four actions/keys/NLA match.
- Evaluated mesh world coordinates, object transforms and bone matrices match byte-for-byte in the saved pose, bind, Walk f18 and Run f2.75–4.25 / f10.75–12.25 at `.25` steps (24 fps). These are parity checks against the fitted source, not a new contact test. The [fitted diagnostic](../fastening-fit-01/README.md) still applies: true Run wardrobe crossings and strap-to-hoop seating loss remain; the bare shaft was not repaired.
- The coloured portrait and an otherwise identical Eevee control render of the fitted source were compared pixel-for-pixel outside the projected boot rectangle with AA/outline padding. No production export, GLB validation, browser check, demo, or motion approval.

## Reproduce

Use Blender 4.5.16 LTS and system Python with Pillow. Copy the delivered artifacts or use a scratch checkout before restaging; the `.blend` container hash can differ on rebuild.

```sh
B=assets/characters/angler-locomotion/review/boot-design-01/colour-preview-01
P=$(mktemp -d /tmp/opencode/boot-colour-01.XXXXXX)
(cd "$B" && sha256sum -c SHA256SUMS)
blender -b -t 8 --python-exit-code 1 --python "$B/preview.py" -- stage
blender -b -t 8 --python-exit-code 1 --python "$B/preview.py" -- render "$P"
python3 "$B/preview.py" sheets "$P"
```
