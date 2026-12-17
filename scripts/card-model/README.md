# Console card model

The animated isometric drawing of the air compressor that the Archetype console shows on this
example's "See it in action" card (`/console/blueprints/<key>`, agent `lfa`). The machine is the air
production unit of a Metro do Porto train, the one the MetroPT-3 dataset records. The console keeps
only the generated SVG, as
`services/console_2_service/service_frontend/src/lib/components/agents/models/lfa-compressor.svg`
in `atai_core`.

```sh
node scripts/card-model/lfa-compressor.mjs --out scripts/card-model/lfa-compressor.svg                       # the SVG
node scripts/card-model/lfa-compressor.mjs --out scripts/card-model/lfa-compressor.svg --preview preview.html  # plus a standalone page; ?t=<s> pauses it at that second
```

Run it from the repository root with Node 18 or later; it needs no packages.

- `lfa-compressor.mjs` draws the model and scripts its motion; `common.mjs` holds what every card
  model shares (the SMIL, the console's token classes, writing the files), copied unchanged from the
  sibling examples (`operational-state-monitoring-agent-example`, `rare-event-detection-agent-example`,
  `task-verification-agent-example`).
- The SVG is styled with the console's design-token utilities only (`fill-card`,
  `stroke-foreground/50`, `dark:` variants, and `atai-critical` for the leak), so it themes with the
  console.
- The motion is SMIL inside the SVG, so the console runs it without a script; it only pauses the
  SVG offscreen and under `prefers-reduced-motion`, where time 0 shows the model at rest.
- The 12 s cycle: the motor turns, the cooler fan spins and air runs through the pipes; at 5.6 s a
  flange on the dryer's outlet starts to leak (a pulsing red halo, puffs of air) and the reservoir's
  gauge sags; from 10 s the needle recovers. The compressor runs throughout.
- `kit/` is the vendored Anatomy kit (MIT, see `kit/LICENSE`), unchanged.

To update the card, regenerate the SVG here, copy it over the console's file and open a PR in
`atai_core`.

`screenshots/` holds the model in light and dark, at rest (time 0) and mid-leak (7.75 s), next to
the RED card's `red-pump.svg` for scale. They were rendered in headless Chrome with stand-in values
for the console's tokens, so the exact greys and red differ a little from the console's.
