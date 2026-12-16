# Betta Tank

A pixel-art betta that lives on your Windows desktop. Your whole screen is the aquarium: feed it,
collect its coins, watch it grow, then buy more fish and give each one a name.

![The fifteen bettas](docs/lineup.png)

## Run it

You need Windows and Python 3.10 or newer (with tkinter, which the python.org installer includes).
There is nothing else to install to play. Breeding also needs `pip install Pillow numpy`, to paint the babies.

```
git clone https://github.com/Farabirza/betta-tank.git
```

Then double-click `start.bat`, or run `python betta_tank.py`.

For a one-click desktop shortcut with the fish icon, run this once in the folder:

```
python create_shortcut.py
```

Run it again if you move the folder. Only one copy runs at a time: starting it again just makes the
fish say hello.

To quit, right-click the fish or its tray icon and choose **Quit**.

## Controls

| Do this | What happens |
|---|---|
| `Ctrl+Alt+F` | Feeder on: click to drop pellets. `Esc`, right-click or the shortcut again to stop. It also stops after 30 s without a click. |
| Right-click a fish | Its status and medicine, rename it, put it away, release it, plus the full menu |
| Right-click the tray icon | Menu: My fish, shop, fish size, show names, change shortcut, hide tank, quit |
| Click a coin | Collect it: it bursts into sparks with a chime (switch **Coin sounds** off in the menu) |
| Click a bubble | Pop it |
| Drag the fish or a decoration | Move it |

The feeder shortcut can be changed from the menu.

## Your fish

- You start with one Royal Blue Halfmoon. Every fish you buy is a **new fish of its own**, with its
  own name, hunger, growth and health. You can buy the same type as often as you like.
- Up to **5 fish** swim at once. You can own more: the extras wait in **My fish**.
- **My fish** (right-click a fish or the tray icon) lists them all. Show or put away each one,
  rename it (up to 16 characters) or release it.
- A fish that is put away is **paused**: it doesn't get hungry or sick, and drops no coins.
- **Show names** writes each name above its fish.
- **Fish size** sets how big they all are: 50%, 75%, 100%, 125% or 150%.

## Breeding

Right-click an **adult** fish and choose **Breed with...** another healthy adult. It costs 50 coins
(free in sandbox mode). The baby takes one of each parent's two genes for every trait: body, fin and
accent colours blend; tail shape and pattern follow dominance; dumbo fins and shimmer only show when
both genes carry them; now and then a gene mutates. Brothers and sisters can look alike - breed them
with each other to see hidden traits come out.

A baby's pictures are painted on your PC, which takes a few seconds; until then it borrows a shop
fish's looks. **Painting needs `pip install Pillow numpy`** - everything else runs without them.

## Sandbox mode

Right-click a fish or the tray icon and tick **Sandbox mode** to play without coins.

- Add any of the fish types for free, fully grown, and remove them whenever you like. Up to 5 swim
  at once and at least one stays.
- No coins drop, nothing gets sick and there are no reminders. The shop is hidden.
- Your own fish are **paused** and untouched. Untick it to get them back.
- The first visit starts with copies of the fish in your tank. After that the sandbox stays as you
  left it. The app always opens in normal mode.

## The game

- **Hunger:** peckish 30 minutes after being full, hungry after 1 hour (you get a notification),
  sick after 4 hours. Medicine costs up to 20 coins, so you are never stuck.
- **No deaths:** it can't get sick while the app is closed, the PC is asleep, or a fullscreen app
  is hiding the tank.
- **Coins:** a well-fed fish drops one a minute. Babies drop none.

  | Drop | Worth | Who drops it |
  |---|---|---|
  | Bronze coin | 1 | juveniles |
  | Silver coin | 2 | adults |
  | Gold coin, sparkling | 10 | juveniles and adults, now and then |
  | Diamond, sparkling | 100 | very rarely, an adult that has already produced over 1000 coins |

- **Growth:** every fish starts as a baby, turns juvenile after 15 pellets and adult after 50.
  Adults drop silver instead of bronze.
- **Bubbles:** after eating, when it dashes or flicks its tail, and while it rests or sleeps.

## Shop

Fish types are named after real tail shapes and colours, matched to the artwork by eye.

| Fish | Coins | | Extras (bought once) | Coins |
|---|---|---|---|---|
| Royal Blue Halfmoon | 100 (first one free) | | Premium food (twice as filling) | 60 |
| Super Red Halfmoon | 120 | | Snail (collects coins) | 100 |
| Black-Red Crowntail | 160 | | Hermit crab (a new look for the snail) | 150 |
| Red Dragon Halfmoon | 180 | | Green plant | 30 |
| Wild-type Betta | 200 | | Red plant | 40 |
| Platinum White Crowntail | 220 | | Rock | 25 |
| Red-Blue Marble Halfmoon | 250 | | Castle | 80 |
| Mustard Gas Halfmoon | 300 | |  |  |
| Green-Gold Halfmoon | 350 | |  |  |
| Purple Butterfly Rosetail | 400 | |  |  |
| Koi Halfmoon | 500 | |  |  |
| Candy Rosetail | 600 | |  |  |
| Turquoise Alien Betta | 700 | |  |  |
| Cotton Candy Dumbo | 800 | |  |  |
| Sunset Fire Halfmoon | 900 | |  |  |

## Coin collector

Buy the **snail** and it crawls along the bottom, collecting the coins that land. Once you also own
the **hermit crab** it is a second look for the same helper.

In the menu, **Coin collector** lets you **show or hide** it and switch between the looks you own. A
hidden collector collects nothing.

## Notes

- The tank uses the main monitor only, and hides during fullscreen apps and presentations.
- With five fish it uses about 35-70 MB of RAM (more at larger sizes), about a quarter of one CPU
  core while they swim and up to about 40% while they chase food.
- Progress is saved in `save.json` next to the program. Problems are written to `error.log`.

## Changing things

| File | What is in it |
|---|---|
| `game.py` | Rules: timers, prices, gold and diamond chances |
| `betta_tank.py` | The app: feeder, coins, decorations, menus |
| `mytank.py` | The My fish window and the rename box |
| `fish.py` | How one fish looks, swims and eats |
| `sprite.py` | The small transparent window everything is drawn in |
| `bubbles.py` | Bubble effects |
| `genes.py` | Heredity: genes, breeding, what shop fish pass on |
| `tools/bred_art.py` | Paints a bred fish from `tools/templates/` |
| `win.py` | Global shortcut, tray icon, fullscreen detection |

Fish art is cut from the sheets in `source/` (4 x 4 frames each, on a green, white or transparent
background). All fish share `source/baby.webp` for their baby stage, tinted with the adult's
colours. After changing a sheet, run these (they need `pip install Pillow numpy`):

```
python tools/slice_sheets.py
python tools/make_items.py
python tools/make_lineup.py
```

The snail and hermit crab are cut from `source/snail.webp` and `source/hermit.webp`.
The coins and diamond are cut from `source/coins.png`; `tools/make_items.py` also draws the pickup
burst and writes the chimes.

Tests: `python -m unittest test_game`
