# Dungeon Protocol replay polish

Craft pass using [unslop by Damir Sokolovsky](https://heydamir.design/unslop), [@heydamir](https://x.com/heydamir), CC BY 4.0. The skill's palette, typography and spacing guidance informed this adaptation.

## Audit and scope

Light slop: keep the existing dark stone and amber palette, system/mono typography, pixel artwork, comparison layout, feature set and section order. The rich visual is already the real product. No generated image or new decoration is needed.

- Header: tracked uppercase experiment label and an oversized, heavy implementation slogan
- Resources: five equally prominent gold links compete with the player
- Notice: a large accent box repeats technical caveats before the content
- Controls: inconsistent spacing, heights and radii; selection competes with playback
- Canvas chrome: uppercase labels, bold small type and raw status enums
- Results: numeric columns align left and lack a consistent tabular rhythm
- Notes: one long technical paragraph dominates the lower page
- Responsive arena: three columns shrink labels below readable sizes

## Direction

Product: recorded model battles in a seeded dungeon, with auditable playback

Character: tactical, restrained, exact

World: dungeon cartography and field notes

Moments: the real pixel arena carries the colour; relics and model identity retain their meaning

Signature: a tabular seed-and-turn counter

The user requested the finished design pass and a demonstration, so this pass proceeded directly to implementation.

## Nine passes

1. Spacing: 4px rhythm, 32px desktop / 16px phone page edges, 16px toolbar, 12px related-control gaps, 40px before results
2. Colour: quiet graphite/stone surfaces, three text roles, amber for the timeline and relic information; preserve the dungeon's semantic colours
3. Icons: keep text controls; no decorative icons or emoji
4. Copy: restore the product name, describe the actual dungeon replay, shorten playback/resource labels and retain full caveats under Run notes
5. Type: system interface plus mono counters, 400/500 weights, sentence-case labels, tabular numbers and readable canvas labels
6. Layout: preserve section order; put controls and arena in one console; collapse archive navigation on phones and stack all model panels in the compact arena
7. Details: 16px console / 12px groups / 8px controls, aligned numeric columns, visible keyboard focus and quiet selected states
8. Visuals: preserve pixel tiles, sprites, items and fog of war; no generated image or model rerun
9. Motion: named colour/border/background transitions only, one 160ms easing curve and reduced-motion support; playback still advances only recorded frames

## Acceptance

Check desktop and compact layouts, both style choices, persistent style selection, all models in compact view, play/pause/seek/reset, the turn-54 relic transition, unknown-map masking and unchanged recorded outcomes. The original game engine and all model result JSON remain unchanged.

## Verification receipt

- Desktop review at 1280px: comparison arena, toolbar, results hierarchy and quiet navigation
- Phone review at 390px: all three model panels, arena fits without clipping, labels remain at least 11px after canvas scaling
- Browser checks: both styles preserve turn 54 and its real relic state; all numeric columns align right; no document overflow
- Static checks: both scripts parse, `git diff --check` passes, original game script and recorded JSON files are unchanged
- The native 15px dungeon tile grid remains artwork; the surrounding interface uses the 4px spacing rhythm

No image prompt was needed: the actual dungeon replay is the product visual. No story video was requested.

## Comparison consistency correction

Both styles retain every model at every viewport. The pixel arena and ASCII cards stack all players on compact screens, with no model selector. Wide screens retain the side-by-side comparison. Switching style preserves the recorded turn and player states.

Correction verification: at 390px and 1280px, browser canvas pixel checks find each of the three recorded player sprites. Both styles have three models and preserve the selected turn/state. Compact pixel view stacks all three panels and retains the recorded ranking; the model selector has been removed.
