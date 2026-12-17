# Graph Report - betta-tank  (2026-12-17)

## Corpus Check
- Corpus is ~26,720 words - fits in a single context window. You may not need a graph.

## Summary
- 660 nodes · 1588 edges · 35 communities (19 shown, 16 thin omitted)
- Extraction: 92% EXTRACTED · 8% INFERRED · 0% AMBIGUOUS · INFERRED: 122 edges (avg confidence: 0.85)
- Token cost: 90,297 input · 0 output

## Community Hubs (Navigation)
- Fish Motion and Moods
- Social Behaviour Between Fish
- Bred Art Painting
- Windows Shell Integration
- Rules and Saving Tests
- My Fish Window
- Item Art and Sound Generation
- Sprite Sheet Slicing
- Helpers and Breeding Rules
- Nest and Module Layout
- Fish Model and Tank Limits
- Tank State and Sandbox
- Selling and Daily Shop
- App Startup and Art Painting
- Nest and Coin Effects
- Pet Growth and Mystery Fish
- Genetics and Inheritance
- Paths and Build Scripts
- Entry Points and Demo
- Main Loop and Visibility
- Coins, Feeding and Care
- Genome Reading and Random Fish
- README Feature Concepts
- Buying and Pricing
- Bubble Effects
- Giants and Art Identity
- Art Template Pipeline
- Sprite Frame Loading
- Save File and Names
- Breeding and Damage Tests
- Art Stand-in Fallback

## God Nodes (most connected - your core abstractions)
1. `App` - 86 edges
2. `Game` - 65 edges
3. `Betta Tank desktop pet` - 37 edges
4. `Fish` - 35 edges
5. `phenotype()` - 18 edges
6. `Sprite` - 18 edges
7. `Pet` - 17 edges
8. `random_fish()` - 15 edges
9. `paint()` - 15 edges
10. `type_of()` - 14 edges

## Surprising Connections (you probably didn't know these)
- `Fish art painting from genes` --references--> `recolor()`  [EXTRACTED]
  README.md → tools/bred_art.py
- `Fish art painting from genes` --references--> `paint()`  [EXTRACTED]
  README.md → tools/bred_art.py
- `Betta Tank desktop pet` --references--> `App`  [EXTRACTED]
  README.md → betta_tank.py
- `Bubble effects` --references--> `Bubbles`  [EXTRACTED]
  README.md → bubbles.py
- `Launching and desktop shortcut` --references--> `main()`  [EXTRACTED]
  README.md → create_shortcut.py

## Import Cycles
- None detected.

## Hyperedges (group relationships)
- **Coin economy** — readme_coins, readme_collectors, readme_shop, readme_selling, readme_price_rise, readme_todays_fish [EXTRACTED 1.00]
- **Fish-to-fish behaviour** — readme_face_off, readme_nest_guarding, readme_pellet_snatching, readme_courtship, readme_idle_social, readme_drop_in [EXTRACTED 1.00]
- **Genes to fish appearance** — readme_breeding, readme_heredity, readme_painting, readme_patterns [EXTRACTED 1.00]

## Communities (35 total, 16 thin omitted)

### Community 0 - "Fish Motion and Moods"
Cohesion: 0.08
Nodes (3): Fish, idea(), trait()

### Community 1 - "Social Behaviour Between Fish"
Cohesion: 0.07
Nodes (29): Courtship dance, New fish drop-in, Babies tagging along and waking sleepers, Pellet snatching glare, clamp(), Courtship, run(), enter() (+21 more)

### Community 2 - "Bred Art Painting"
Cohesion: 0.08
Nodes (24): art_dir(), at(), clamp(), distances(), drawn(), fin_coords(), flaring(), gradient() (+16 more)

### Community 3 - "Windows Shell Integration"
Cohesion: 0.08
Nodes (17): pressed(), Launching and desktop shortcut, Main monitor, fullscreen hiding and resource use, Global shortcut, tray icon and menu, dpi_aware(), foreground_app(), fullscreen_busy(), key_down() (+9 more)

### Community 4 - "Rules and Saving Tests"
Cohesion: 0.09
Nodes (9): Unit tests (test_game), Art, names(), Natures, Rules, run(), Saving, solo() (+1 more)

### Community 5 - "My Fish Window"
Cohesion: 0.13
Nodes (11): ask_look(), paint(), pick(), ask_name(), box(), centre(), confirm_release(), yes() (+3 more)

### Community 6 - "Item Art and Sound Generation"
Cohesion: 0.14
Nodes (20): app_icon(), bubbles(), castle(), centred(), chime(), coins(), cursor(), cut_coins() (+12 more)

### Community 8 - "Sprite Sheet Slicing"
Cohesion: 0.15
Nodes (13): align(), cut(), cut_out(), drop_specks(), helpers(), main(), neighbours(), save_stage() (+5 more)

### Community 10 - "Nest and Module Layout"
Cohesion: 0.14
Nodes (3): Nest, spots(), Source file layout

### Community 12 - "Tank State and Sandbox"
Cohesion: 0.16
Nodes (3): My fish collection, Sandbox mode, Sandbox

### Community 13 - "Selling and Daily Shop"
Cohesion: 0.16
Nodes (4): phenotype(), title(), type_of(), Daily

### Community 17 - "Genetics and Inheritance"
Cohesion: 0.22
Nodes (6): _blend(), breed(), colour_name(), _jitter(), _mutate(), repaint()

### Community 19 - "Paths and Build Scripts"
Cohesion: 0.21
Nodes (3): main(), prepare(), Standalone Windows build with PyInstaller

### Community 20 - "Entry Points and Demo"
Cohesion: 0.24
Nodes (4): demo(), main(), names(), paint_one()

### Community 22 - "Coins, Feeding and Care"
Cohesion: 0.18
Nodes (4): Coin drops (bronze, silver, gold, diamond), Coin collectors (snail and hermit crab), Feeder mode (Ctrl+Alt+F pellets), Growth stages (baby, juvenile, adult)

### Community 23 - "Genome Reading and Random Fish"
Cohesion: 0.21
Nodes (4): read_fish(), clean(), random_fish(), RandomFish

### Community 24 - "README Feature Concepts"
Cohesion: 0.26
Nodes (11): Betta Tank desktop pet, Bubble nest, Mouse and keyboard controls, Face-off between fish, docs/lineup.png: the fifteen betta types, Nest guarding, Pattern rarity, giants and shimmer, Fish personalities (+3 more)

### Community 27 - "Giants and Art Identity"
Cohesion: 0.24
Nodes (6): art_id(), _genome(), plain(), Fish art painting from genes, Giants, run()

### Community 31 - "Save File and Names"
Cohesion: 0.40
Nodes (3): clean_name(), read(), Save file in %APPDATA%\BettaTank

## Knowledge Gaps
- **16 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `App` connect `App Startup and Art Painting` to `Fish Motion and Moods`, `App Menu and Ownership Actions`, `Nest and Module Layout`, `Nest and Coin Effects`, `Shop and Helper Windows`, `Entry Points and Demo`, `Main Loop and Visibility`, `Coins, Feeding and Care`, `README Feature Concepts`, `Bubble Effects`, `Speech Bubbles and Cleanup`, `Sprite Frame Loading`?**
  _High betweenness centrality (0.228) - this node is a cross-community bridge._
- **Are the 4 inferred relationships involving `App` (e.g. with `Bubbles` and `Fish`) actually correct?**
  _`App` has 4 INFERRED edges - model-reasoned connections that need verification._
- **Should `Fish Motion and Moods` be split into smaller, more focused modules?**
  _Cohesion score 0.07910014513788098 - nodes in this community are weakly interconnected._
- **Why does `Game` connect `Helpers and Breeding Rules` to `Sandbox Fish Editing`, `Breeding and Damage Tests`, `Rules and Saving Tests`, `Nest and Module Layout`, `Fish Model and Tank Limits`, `Tank State and Sandbox`, `Selling and Daily Shop`, `Buying and Pricing`, `Save File and Names`?**
  _High betweenness centrality (0.135) - this node is a cross-community bridge._
- **Are the 2 inferred relationships involving `Fish` (e.g. with `App` and `Sprite`) actually correct?**
  _`Fish` has 2 INFERRED edges - model-reasoned connections that need verification._
- **Should `Social Behaviour Between Fish` be split into smaller, more focused modules?**
  _Cohesion score 0.07493061979648474 - nodes in this community are weakly interconnected._
- **Why does `Betta Tank desktop pet` connect `README Feature Concepts` to `Social Behaviour Between Fish`, `Art Stand-in Fallback`, `Windows Shell Integration`, `Rules and Saving Tests`, `Nest and Module Layout`, `Tank State and Sandbox`, `App Startup and Art Painting`, `Pet Growth and Mystery Fish`, `Genetics and Inheritance`, `Paths and Build Scripts`, `Coins, Feeding and Care`, `Bubble Effects`, `Giants and Art Identity`, `Art Template Pipeline`, `Save File and Names`?**
  _High betweenness centrality (0.124) - this node is a cross-community bridge._