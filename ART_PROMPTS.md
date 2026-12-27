# Art prompts

Prompts for replacing the art that is drawn by code (the show, the arenas, the gym, the race courses) with richer
pictures. They match the painted sheets already in `source/` and `background/`.

## How to use them

1. Paste the **style block** first, then one prompt below it.
2. Attach a picture the game already has as a style reference, if your generator takes one:
   `source/crab.webp` for characters and props, `background/Sunken Ruins Beneath Caustic Light.png` for places.
3. Save the result under the file name given, in `source/`. Keep it at full size: don't shrink or crop it.
4. Cut it to size (see below). Nothing changes in the game until then.

**Good to know**

- The window is 640 x 360, so big, clear shapes survive and tiny details don't.
- Green (`#00FF00`) or magenta (`#FF00FF`) backgrounds are cut away, so that colour must not be in the picture itself.
  Use magenta for anything with green in it.
- Reject a picture with a gradient or shadow on the plain background, uneven spacing, cut-off edges or any writing.
- Places must be empty: the game draws the fish, the crowd and the words on top.

**Where things stand:** everything here is in the game except the rival portraits (9, left out on purpose). To change a picture, replace its file in `source/` (`.jpg`, `.webp` or `.png`) and
run `python tools/slice_arena.py` (for the decorations, 12: `python tools/slice_decor.py`).

## Style block (goes before every prompt)

```text
High-quality 16-bit pixel art for a cosy underwater aquarium game. Crisp square pixels on one consistent grid, clean
dark outlines, 3 to 4 tones of shading per colour, light from the upper left, rich saturated jewel colours, cute but
elegant. No blur, no anti-aliasing, no soft glow, no text, no letters, no numbers, no watermark, no border.
```

## Fish show

### 1. The theatre: `source/show_stage.png`, 16:9, 1672 x 941 or larger

```text
A grand underwater theatre stage seen straight on, completely empty. A giant open scallop shell in cream and rose pink
stands at the back as the centrepiece, its centre 40 percent from the left edge of the picture, edged with glowing
pearls. Deep plum velvet drapes behind it, a red velvet valance with gold fringe and round warm bulbs along the very
top. Polished wooden stage floor beginning 72 percent of the way down, with gold trim along its front edge. The right
quarter is plain, dark drapery with nothing on it. Warm and festive. No characters, no audience, no furniture.
```

For the lights going down, ask for an edit of the same picture and save it as `source/show_stage_dim.png`:

```text
The same picture, exactly the same layout and size, with the house lights off: everything in deep indigo shadow except
one warm spotlight falling from the top onto the shell, making a soft oval pool of light on the floor below it.
```

### 2. The judges: `source/show_judges.png`, 1536 x 1024

```text
A sprite sheet on a flat pure green #00FF00 background: a strict grid of 4 columns and 3 rows, evenly spaced, every
figure the same size, facing the viewer, shown from the chest up, centred in its cell with clear space around it.
Row 1: Madame Pearl, an elegant lady oyster with a lustrous pearl face, a pink shell as a ruffled collar and long lashes.
Row 2: Professor Finley, an elderly blue fish with round gold spectacles and a bushy white moustache.
Row 3: Maestro Bubbles, a round golden pufferfish conductor with a crimson bow tie.
Column 1: calm. Column 2: thinking hard, eyes to one side. Column 3: delighted, eyes wide and beaming.
Column 4: shocked, mouth open. Same design, size and position across each row; only the face changes. Nothing green.
```

### 3. Curtain and props: `source/show_props.png`, 1536 x 1024

```text
A sprite sheet on a flat pure green #00FF00 background, 6 separate objects in 3 columns and 2 rows, evenly spaced, each
centred in its cell, seen straight on. 1: a tall closed red velvet curtain panel with heavy folds and gold fringe at
the bottom. 2: a wide, low judges' desk in burgundy and gold with carved shells. 3: a round winner's rosette in royal
blue and gold with two ribbon tails. 4: a blank cream score paddle on a short wooden handle. 5: a plain winners' podium
block in purple marble with gold edges. 6: a brass stage lamp. No numbers and no writing on anything. Nothing green.
```

## Training

### 4. The gym: `source/gym.png`, 16:9, 1672 x 941 or larger

```text
An empty underwater martial arts gym seen straight on. Warm wooden beams, paper screens glowing with soft sea light,
racks of shell dumbbells against the far wall at both edges, coiled rope, a small brass gong. A clear sandy floor
starting 82 percent of the way down, and a calm, uncluttered middle. Teal water, warm wood. No characters, nothing
hanging in the centre.
```

### 5. Training gear: `source/gym_props.png`, 1536 x 1024

```text
A sprite sheet on a flat pure magenta #FF00FF background, a strict grid of 4 columns and 2 rows, each object centred in
its cell. Row 1: the same crimson leather punching bag with gold bands and a short chain, 4 frames: hanging still,
dented from a hit on its left side, swinging to the right, bursting a small puff of sand. Row 2: a golden training
hoop seen at a three-quarter angle; a mossy boulder; a glowing pearl on a cream and gold shell stand; a small brass gong.
Nothing pink, purple or magenta in the objects.
```

## Tournament

### 6. Four arenas: `source/arena_1.png` to `arena_4.png`, 16:9, 1672 x 941 or larger each

Use this frame four times, with one of the scenes put in where it says SCENE.

```text
An underwater fighting arena seen straight on from the front row, completely empty: SCENE. Tiers of distant spectator
fish, small and slightly hazy, fill the band between 50 and 80 percent of the way down. A clear floor with a worn oval
ring starts 82 percent of the way down. The upper middle is open water, lower in contrast, so two fighters in front of
it stand out. Tall features only near the left and right edges. No large characters, no writing on banners.
```

- **1, Village Pond:** `a friendly village pond in warm green light, lily pads seen from below, reeds at both sides, homemade bunting`
- **2, Reef:** `a sunny coral reef arena in bright turquoise, coloured corals at both sides, shell garlands, shafts of sunlight`
- **3, Sunken Coliseum:** `a sunken marble coliseum at dusk in violet light, broken columns at both sides, an arcade behind the stands, crimson banners with a plain gold star`
- **4, Grand Final:** `a midnight royal arena, a huge golden arch over deep starry water, glowing crystals at both sides, gold columns, spotlights`

### 7. Crowd and hits

`source/crowd.png`, 1536 x 1024:

```text
A sprite sheet on a flat pure magenta #FF00FF background, a strict grid of 4 columns and 2 rows: 8 different sea
creatures of an audience, seen from behind, head and shoulders only, in dark silhouette-like colours with one bright
rim of light: betta fish, round puffer, seahorse, crab with raised claws, octopus, small shark, turtle, jellyfish.
Evenly spaced, all the same height. Nothing pink, purple or magenta in the creatures.
```

`source/hit_burst.png`, 1536 x 1024:

```text
A sprite sheet on a flat pure green #00FF00 background, a strict grid of 4 columns and 2 rows: 8 frames, in order, of
one cartoon impact burst under water: a white flash, a sharp golden star, orange rays reaching out, a ring of bubbles
growing, breaking into droplets, fading to three small bubbles. Every frame centred on the same point. Nothing green.
```

## Races

### 8. Courses: far and near layers

The game slides the near layer faster than the far one, so they are separate pictures and must repeat sideways. Save
them as `source/race_far_1.png` and `source/race_near_1.png`, up to `_4`. Use the scene words: `green village creek`,
`bright coral reef`, `violet sunken ruins`, `moonlit crystal deep`.

```text
A wide, seamlessly tiling background for a side-scrolling race through a SCENE under water: distant hills or shapes in
three hazy layers, pale and low in contrast, light from above. The left and right edges must join perfectly. Even
interest along its whole width, no single landmark in the middle. No foreground, no characters. 16:9.
```

```text
A wide, seamlessly tiling foreground strip for a side-scrolling race through a SCENE, on a flat pure magenta #FF00FF
background: a sandy sea floor along the bottom 14 percent with plants, corals or stones growing up from it, none taller
than a third of the picture. Everything above is flat magenta. Nothing pink,
purple or magenta in the scenery itself: corals are red, orange, yellow or teal. The left and right edges must join perfectly. 16:9.
```

## Rivals and rewards

### 9. Six portraits: `source/rival_portraits.png`, 1536 x 1024

```text
A sprite sheet on a flat pure magenta #FF00FF background, a strict grid of 3 columns and 2 rows: six character
portraits of betta fish, head and front fins, facing right at a three-quarter angle, each with a strong personality.
1: Brutus, a huge, scarred, armoured-scale bruiser with a dock-worker's rope around him and a crooked grin.
2: Zip, a small, slim, mustard and blue speedster, eyes wide, leaning forward.
3: Cordelia, a refined duchess with sweeping two-coloured fins, half-closed eyes and a tiny pearl tiara.
4: Old Barnacle, a weathered marbled veteran with a few barnacles, a grey beard-like fin and kind eyes.
5: Kage, a black and silver ninja-like fish with spiky crown fins, half in shadow, calm.
6: Vesper, a dazzling young prodigy with deep blue star-speckled ruffled fins and a cocky smile.
Nothing pink, purple or magenta in the fish.
```

### 10. Trophies and medals: `source/trophies.png`, 1536 x 1024

```text
A sprite sheet on a flat pure green #00FF00 background, a strict grid of 4 columns and 3 rows, each object centred.
Columns are four levels, each grander than the last: 1 simple shell and wood, 2 coral and pearl, 3 marble and laurel,
4 crystal and royal gold. Row 1: a tournament cup. Row 2: a race trophy with a pair of swept fins. Row 3: a round medal
on a ribbon. No numbers or writing. Nothing green.
```

### 11. Fish care: `source/fish_care.png`, 16:9, 1672 x 941 or larger

```text
A cosy underwater clinic for fish, seen straight on, empty: a soft bed of moss in a big open clam shell in the middle,
shelves of little medicine bottles, a warm lantern, gentle bubbles, pale mint and cream colours. Calm and comforting.
No characters.
```

## Decorations

### 12. The four decorations: `source/decor.png`, 3:2, 2K or larger

Each is a little scene of its own with an uneven foot of sand and pebbles, so it settles into any wallpaper instead of
looking pasted on.

```text
A sprite sheet on a flat pure magenta #FF00FF background, a strict grid of 2 columns and 2 rows, one large aquarium
decoration centred in each cell with clear magenta space around it, seen straight on. Each stands on its own low,
irregular mound of pale sand with pebbles, small shells and tufts of sea grass, so its bottom edge is uneven and natural.
Top left: a lush planted thicket, tall flowing emerald and lime ribbon leaves of different heights, with broad leaves and
small ferns at the foot. Top right: a wide fan of crimson and orange coral with feathery red plants and a small yellow
sponge. Bottom left: an arch of stacked mossy stones a fish could swim through, with teal and amber corals growing on it.
Bottom right: a weathered fairy-tale castle ruin with tall towers, slate blue roofs, warm light in its windows, an open
gate, ivy and coral climbing the walls. Rich detail, strong shapes. Nothing pink, purple or magenta in the decorations.
No fish, no shadows on the background.
```
