# Riverside Field Trial — independent browser QA

**Preview verified:** [Riverside Field Trial](http://100.123.70.76:8752/demos/angler-locomotion/movement-demo.html). The server was already running at the current Tailscale IPv4, serving `~/.cache/gunfishing-river-demo.au4oKWVq/dist`. No server or source changes were made for QA.

## Provenance

- [SHA-256 of HTTP response bodies](served-sha256.txt): final HTML `7f0ef8adec8363dd0118a92f5fed2b58597c2f4c0ed7be8a99bfc7e51eb2c0b9`, stylesheet `movement-demo-B40Fqwtk.css` (`9a79bbe237c18f1019cebc76ebed521dd7320b7b8eb81bbd644dda48e1bc4240`), and equipped v2 GLB `66c306154fd2de27c2de41351e31d4ac0c2a1e7c2b8fdd1eeff01b8a941ceb27` (approved pin). The locomotion GLB matches the checked-out export.
- A fresh `npm run build -- --outDir /tmp/opencode/gunfishing-final-qa/rebuild` succeeded ([log](build.log)); each active demo dependency and the HTML matched the deployed response and served file byte-for-byte. The server directory still contains the previous fingerprinted CSS and JS as unreferenced files. The old and new movement JS files have identical bytes. Vite warned about its external outDir policy and the loader chunk exceeding 500 kB after minification.
- Chrome 158.0.8127.36 via Puppeteer, WebGL2/SwiftShader. Desktop: 1440×900 CSS and buffer pixels. Emulated portrait phone: 320×568 CSS pixels, emulated DPR 2, capped rendering buffer 480×852 pixels. Interaction used real browser input (keyboard, touchscreen and touch handle drag), with DOM reads for assertions; no game-state mutation.

## Desktop: 1440×900

- Full keyboard run at the same served URL, started before the portrait CSS update. It loaded the earlier `movement-demo-B6vBoKev.css` and `movement-demo-Cbh5jeHS.js`; the newer JS is byte-identical and the stylesheet changes are confined to responsive rules that do not match this viewport. The [final CSS desktop smoke](final-smoke.log) also passed Cast → Escape → Reset, with HTTP 200 for all active dependencies and no browser errors or warnings.
- `F` cast → **Watch the float** → **Bite!** → no input → **The bite slipped away**, still **0 / 3 fish**. On the next cast, `F` pulled and four `F` taps reeled through **Coming ashore** to **Fish landed!**, **1 / 3 fish**. Repeated catches reached **Goal met — three fish!** / **3 fish · Goal met**, then **4 fish · Goal met**.
- Movement input while reeling left the gait **Planted**. Escape returned **Cast cancelled** without removing the catch count. `D` walked at 1.78 u/s, Shift ran at 4.20 u/s, and Space sprinted at 8.48 u/s. Cast was ignored away from the landing; `R` restored **Standing**, **At the casting mark**, **0 / 3 fish**.
- Desktop viewport, hit targets, WebGL2 and console assertions passed: 5/5 hit points per sampled control, no WebGL error or context loss, no warnings, page errors or failed requests.

[Desktop cast flight](desktop-1440x900-flight.png) · [Desktop bite](desktop-1440x900-bite.png) · [Missed bite](desktop-1440x900-miss.png) · [Desktop reel](desktop-1440x900-reel.png) · [Desktop catch](desktop-1440x900-catch.png) · [Goal](desktop-1440x900-goal.png) · [Desktop browser trace](desktop-browser.log)

## Phone: 320×568 portrait

- An explicit cache-disabled reload fetched the pinned HTML and `movement-demo-B40Fqwtk.css`; their Chrome response-body hashes matched the pins above. The HTML, stylesheet, movement bundle, loader and both GLBs returned HTTP 200. WebGL2 stayed live (`getError() = 0`); no console warnings/errors, page errors, or failed requests.
- Touch Cast → **Bite!** → Pull → **Hooked!** → **Reel it in** (progress 0/4, 1/4 and 4/4 after four total taps) → **Coming ashore** → **Fish landed!**, **1 / 3 fish**. The stick and Sprint hid while fishing and returned afterward. Touch Cancel returned **Cast cancelled** without removing the catch. Stick drag produced Walk (1.46 u/s) and Run (4.20 u/s), and a second finger on Sprint triggered **Burst** while the stick was held (Sprint at **8.48 u/s** in the [final smoke test](final-smoke.log)). Away from the spot, **Find the landing** disabled Cast. Touch Reset returned **At the casting mark**, **Standing**, **0 / 3 fish**.
- The portrait grid put the HUD top at **142.59 CSS px**, exactly **8 px** below the movement card bottom (**134.59 px**) and **17 px** below Reset (**125.59 px**) in ready, bite, reel, away and reset. Each visible control hit its own element or descendant at the center and four inset probe points (**5/5**); the checker excluded ancestor/descendant layout pairs. Target sizes: Reset **90×44**, idle Cast **80×49**, Pull/Reel **128×49**, Cancel **71×49**, stick **88×88**, Sprint **67×44** CSS px.
- **Visual issue:** the world-space `!` beacon overlaps part of “Pull now to set the hook.” at 320×568. The Bite title, Pull button and bobber remain visible; this did not block the catch or intercept input. The larger HUD also covers the upper rod in this framing.

[Phone bite](phone-320x568-bite.png) · [Phone reel](phone-320x568-reel.png) · [Phone catch](phone-320x568-catch.png) · [Phone browser trace](phone-browser.log)

## Rendering relative to Blender

This is gameplay-camera evidence, not a same-camera rerender. The closer rear three-quarter view shows rod, tip-to-float line and dock while hiding most of the face that is visible in the [styled Blender cast still](../../../../assets/props/minnow-rod/review/styled-v1/gameplay-f031.png). The game has its own hard-edged riverbank, simple contact shadow, float, line and effects rather than the Eevee turntable stage and shadows. The palette and rod silhouette read consistently with the [matched reference plate](../../../../assets/props/minnow-rod/review/runtime-v2/engine/gameplay-f090.png); the plate's more angular runtime reel housing, hook and bail are approved differences, not regressions inferred from these gameplay screenshots. These results do not replace device/GPU performance testing or a per-frame comparison against Blender.
