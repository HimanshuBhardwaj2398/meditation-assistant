# Inward
A reader at a desk in daylight should be able to scan the index and settle into a long passage. Use warm paper, deep green ink, and a continuous landscape behind the entire page with borderless headings. Reserve Georgia for titles and text, system sans for controls, and monospace for references. Use the console stylesheet's shared color tokens. On narrow screens let readers open the index on demand. Pair selected colors with weight or a visible marker.

## Welcome screen

Use the lake illustration on the home screen, with navigation in the open paper area. On a phone, use the upper portion of the page for the lake and keep the links below. Give each destination a verb and one short sentence.

The background in `console/bodhi-lake.webp` was generated with the built-in ImageGen tool and encoded as WebP. The original prompt follows.

> Generate a wide landscape 16:10, edge-to-edge hand-painted atmospheric watercolor and delicate ink on warm ivory paper, for a serene meditation library home screen. Art only. Asymmetric composition. Leave the entire LEFT HALF extremely pale warm cream luminous negative space (mist and nearly invisible paper texture, no objects) for UI I will add later. On the RIGHT half a beautiful ancient spreading bodhi tree growing on a small mossy rocky shore at the water's edge, windswept delicate sage and deep forest green leaf canopy framing the upper right, twisting elegant branches. A single small yet distinct Buddhist monk in a muted saffron robe seated in meditation with back to viewer beneath the tree at 73% across the image, 67% down, looking across a glassy pale jade lake towards a small peach sunrise disk in luminous mist. Soft layered distant blue-green mountains receding into fog. Slight ripples, reflections, delicate wild grasses at lower right, loose expressive brushwork, early morning light. Refined illustrated book frontispiece, uncluttered, evocative of quiet contemplation. Keep all features in the right half including sun. No text, no calligraphy, no seals, no borders, no logos, no UI.

## Motion
`console/src/Landscape.tsx` draws individual leaves and moving reflections on a transparent canvas. The artwork and the drawing share a coordinate system so the shoreline and twig positions stay aligned across crops. Leave the figure, type and controls still. Pause when reduced motion is requested and allow visitors to pause or resume the scene themselves.

## Navigation

Ask comes first and opens the single-question form. Explore opens the reader with a collapsible library overview.
Research groups Under the hood and Compare searches. Keep method details, research and releases collapsed until requested.
Manage appears only in the local workspace. Preserve the selected document and
scroll position when readers return, and keep drafts through navigation.
The manuscript and meditation icons respond to hover and keyboard focus unless
reduced motion is enabled.
