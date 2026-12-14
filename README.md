# Betta Tank

A pixel-art betta that lives on your Windows desktop. Your whole screen is the aquarium: feed it,
collect its coins, watch it grow and fill the tank.

![The nine bettas](docs/lineup.png)

## Run it

You need Windows and Python 3.10 or newer (with tkinter, which the python.org installer includes).
There is nothing else to install.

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
| Right-click the fish or tray icon | Menu: shop, your fish, medicine, change shortcut, hide, quit |
| Click a coin | Collect it |
| Click a bubble | Pop it |
| Drag the fish or a decoration | Move it |

The feeder shortcut can be changed from the menu.

## The game

- **Hunger:** peckish 30 minutes after being full, hungry after 1 hour (you get a notification),
  sick after 4 hours. Medicine costs up to 20 coins, so you are never stuck.
- **No deaths:** it can't get sick while the app is closed, the PC is asleep, or a fullscreen app
  is hiding the tank.
- **Coins:** a well-fed betta drops one a minute. Now and then it drops a **big coin**, worth five.
- **Growth:** juvenile after 15 pellets, adult after 50. Bigger fish drop more valuable coins.
- **Bubbles:** after eating, when it dashes or flicks its tail, and while it rests or sleeps.

## Shop

| Fish | Coins | | Extras | Coins |
|---|---|---|---|---|
| Blue | free | | Premium food (twice as filling) | 60 |
| Rainbow | 150 | | Snail (collects coins) | 100 |
| Red-blue | 150 | | Green plant | 30 |
| Scarlet | 180 | | Red plant | 40 |
| Mustard gas | 220 | | Rock | 25 |
| Nemo koi | 260 | | Castle | 80 |
| Violet | 300 | | | |
| Black crowntail | 400 | | | |
| Wild | 500 | | | |

## Notes

- The tank uses the main monitor only, and hides during fullscreen apps and presentations.
- It uses about 30-40 MB of RAM.
- Progress is saved in `save.json` next to the program. Problems are written to `error.log`.

## Changing things

| File | What is in it |
|---|---|
| `game.py` | Rules: timers, prices, big coin chance |
| `betta_tank.py` | Windows, movement, menus |
| `bubbles.py` | Bubble effects |
| `win.py` | Global shortcut, tray icon, fullscreen detection |

Fish art is cut from the green-screen sheets in `source/` (4 x 4 frames each). After changing one,
run these (they need `pip install Pillow numpy`):

```
python tools/slice_sheets.py
python tools/make_items.py
```

Tests: `python -m unittest test_game`
