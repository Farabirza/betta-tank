# Betta Tank

A pixel-art betta that lives on your Windows desktop. Your whole screen is the aquarium: feed it,
collect its coins, watch it grow, then buy more fish and give each one a name.

![The fifteen types of betta](docs/lineup.png)

## Run it

You need Windows and Python 3.10 or newer (with tkinter, which the python.org installer includes),
plus two libraries that paint your fish:

```
pip install Pillow numpy
```

Without them the game still runs, but every fish stays a plain red one.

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
| `Ctrl+Alt+F` | Feeder on: click to drop pellets, from the packs you buy. `Esc`, right-click or the shortcut again to stop. It also stops after 30 s without a click. |
| `Ctrl+Alt+G` | The next food you have: pellets, then each buff food. A small picture beside the cursor shows which. With the feeder on, the mouse wheel does the same |
| Right-click a fish | A short menu: status and hunger, feeder, medicine, breed, pair, **Fish details...** (a small window with everything about it), **Film this fish**, rename, **More** (share, sell, release, put away), **Take a photo**, **Open menu...**, sandbox |
| Right-click the tray icon or the water | Feeder, **Add a fish from a code...**, **Take a photo**, **Open menu...**, sandbox, hide tank, quit |
| **Open menu...** | Your logbook, with everything in one place. The ribbons on its left are the pages, drag it by its cover, and close it with the round button. Where the Shop has more than fits, turn the page with its buttons or the mouse wheel: **My fish** (All fish, Pairs, Fish care), **Shop** (Today, Fish, Food, Decor, Upgrades, Helpers), **Quests**, **Competition** (Training, Tournament, Races, Fish show, Expedition), **Collection**, **Wallpapers**, **Tank** settings (names, sounds, crab raids, automatic breeding, fish size, collectors, theme, shortcuts), and **Film**. **Take a photo** and **Hide tank** are the lowest ribbons and the sandbox switch is at the top |
| Click a coin | Collect it: it bursts into sparks with a chime (switch **Coin sounds** off on the **Tank** page, which also covers your coin collector's softer one; **Sound effects** there is for everything else: menu, shop, food, training, contests, wiping algae and chasing the crab) |
| Click a bubble | Pop it |
| Click the crab or a patch of algae | Shoo the crab (5 coin bounty), wipe the algae off (a wafer with **Algae harvesting**) |
| Hold the cursor near a juvenile or adult | It turns and flares at it, or comes to say hello: the more hearts it has, the likelier |
| Click a fish | See how it is, and pet it. What it does depends on its hearts and its mood: a stranger darts off, a friend rubs along your cursor, one with gold hearts swims a slow circle round it, a gloomy one turns away and a hungry one begs |
| Drag the fish or a decoration | Move it |
| Drag a coin collector | Pick it up (a snail or hermit crab hides in its shell for a few seconds); let go up high and it sinks back down in bubbles |

Both shortcuts can be changed on the **Tank** page of the menu.

## Your fish

- You start with a male and a female, one of them only a few meals from being an adult, and 100 coins. Every fish you buy is a **new fish of its own**, with its own
  colours, name, hunger, growth and health.
- A new tank holds **5 fish**. **Shop > Bigger tank** adds one place at a time, with no limit: the
  first costs 300 coins and each one after that 200 more. Extra fish wait in **My fish**.
- Every fish is male (♂) or female (♀), shown beside its name.
- **My fish** (in **Open menu...**) lists them all. Show or put away each one,
  rename it (up to 16 characters), sell it or release it. **Family** and **Hall of Fame** are there too: see **Saying goodbye**.
- **Details** beside the list (or right-click a fish > **Details...**) tell all about one fish: the meals it needs to
  reach the next stage, when it gets hungry, its personality, parents and value, and its **heredity**: what it
  shows, and what it carries and may pass on.
- A fish that is put away is **paused**: it doesn't get hungry or sick, and drops no coins.
- **Show names** writes each name and gender sign above its fish. Click a fish to see how long its
  food boosts have left.
- **Fish size** sets how big they all are: 50%, 75%, 100%, 125% or 150%.

## Quests

**Open menu... > Quests** has these lists.

**First steps** are eight things to try once, in any order, for new players: feed a fish, pick up 5 coins, pet a fish, open
a surprise, buy a fish, train one, raise one to adult and enter a show. They pay 400 coins together, and the list goes
away when all are done and claimed. A tank that had only just begun when they arrived also gets the second fish and 100 coins.

**Today's quests** are three things to do yourself, new each day. Finishing all three pays 100 coins more.

A finished quest or first step has a **Claim** button with its coins, and there is one to **claim all**. A red seal on
the **Quests** ribbon says that coins are waiting. They never run out, also not when new quests come the next day.

| Quest | Coins |
|---|---|
| Feed your fish 5 pellets by hand | 60 |
| Wipe off 2 patches of algae | 60 |
| Shoo the crab away | 80 |
| Pick up 15 coins yourself | 50 |
| Open 2 surprises | 80 |
| Pet your fish 3 times (a click counts once every 10 minutes for each fish) | 40 |
| Train your fish 2 times | 60 |
| Enter a fish show | 50 |

The pay is the same however many fish you have. The auto
feeder, your coin collector and its chasing of the wild crab don't count. Nothing is lost if you skip a day.

**Customer requests** are up to two customers, each after a particular fish: a tail, a pattern, or both.

- Deliver a healthy **adult** that matches and you get its sell value **plus a bonus** (rarer patterns and
  pricier tails pay more). The fish is gone for good, and the last fish in the tank can't go.
- New requests come every day (your PC's date), and the ones you did not fill go.
- **Refresh requests** brings all new ones at once, also for those you filled. It is free, once a day.

## Bond

Each fish grows fond of you: a pellet you drop yourself counts, and so does a click (once every 10 minutes).
The hearts show when you click it, and under **Details**. Once all five are red they turn **gold** one by one, which takes twice as long:
each gold heart brings its presents 10% sooner, and with five gold hearts it brings two coins at once. From three hearts it follows your cursor more, comes
to say hello when the tank appears, and while well fed now and then brings you a gold coin. Pellets from the
auto feeder don't count, and affection never fades.

## Surprises

Every 10 to 20 minutes of tank time, something nice may turn up. Click it before it goes. In a new
tank the first one is a treasure chest, within about 3 minutes, and it always holds coins:

- a **bottle** drifting by, with a letter in it (see below)
- a **treasure chest** sinking to the floor (30 to 80 coins, or a few pieces of buff food)
- a **rare visitor**, a fish with a rare pattern passing through (40 to 100 coins)

A chest rattles, springs open and throws up light and coins (or lets your food rise out of it). A visitor loops for joy
in a burst of stardust and darts off.

**Letters.** Click a bottle and a rolled letter rises out of it and opens. There are 36: a diary in six parts, messages from
far away, riddles, treasure maps, and tips with real numbers from the game. None comes twice before you have had them all.

- Something is attached to each: 10 to 40 coins, or a few pieces of buff or stamina food. It is yours as soon as the bottle opens.
- A **riddle** has three answers and one try. The right one pays 30 coins.
- A **map** has a clue. **Turn it over** and click where you would dig: three tries, 60 coins.
- Read them again, or go on with a riddle or map, in **Open menu... > Collection > Letters**.


**Open menu... > Tank** switches them off. The sandbox never has them.

## Training and tournaments

Every fish has four stats, **strength, agility, toughness and focus**, and **stamina**. How far they can go differs from fish to fish: see **Limits** below.

- **Open menu... > Competition > Training:** a session costs 20 stamina and coins (10, plus half of the stat it has reached) and
  raises one stat, by less as it gets higher. A small window shows it at work: ramming a bag (strength), swimming
  through hoops (agility), holding against a current (toughness) or watching a pearl (focus). The fish must be a fed,
  healthy juvenile or adult that swims in the tank, not one that is put away, guarding eggs or in a tournament.
- **Breakthroughs:** a session that goes well has a small chance to be a fired-up one, for double (8%) or triple (2%)
  the usual gain. Before the last go the fish powers up and bursts into flames that follow its own fins: gold for double, blue and
  violet with small lightning for triple.
- **In a contest too:** now and then the same aura comes over your fish in the middle of a flare-off, a race or a show. Each of
  them (in a tournament: each match) has a chance of 6 in 100, and one in five is the violet one. In a flare-off you only see it
  if your fish gets cornered, with its nerve down to 60 or less: it strikes
  at once and has 35% (violet: 75%) more power for the rest of that match. In a race it swims one of the later legs in
  14% (22%) less time and hits no hoop there. In a show the performance scores 0.8 (1.4) points more, but never after a slip.
  Rivals don't get one. Fire shrimp makes it twice as likely.
- **How it feels today matters.** In good condition and mood it learns more. In Fair or Poor condition a session can
  fail (up to 45% with a gloomy mood) and leave the fish unwell; in Good condition with a gloomy mood it can only fail
  to learn. The page shows the risk before you pay. The coins and stamina are spent either way.
- Stamina comes back by itself, 100 points in 8 hours, also while the game is closed.
- A fish's first **1st place** at each level, in tournaments and in races, adds 10 to its top stamina (up to 180).
- Each day every fish has a **condition** (Poor to Peak) and a **mood** (Gloomy to Fired up) that change how well
  it does. A bond lifts the mood; hunger and murky water drag things down.
- A bred baby starts with part of its parents' stats. Other fish start with random ones.
- **Limits:** every fish has a limit of its own for each stat (say 94 strength, 96 agility, 99 toughness and 87 focus), and no training
  or play takes it past that. The Training page and **Fish details** show them. A fish you buy or find has them from 75 to 100. A bred
  baby's start close to those of the better parent and are more often higher than lower, so a family gets better over the
  generations, up to 150. A much weaker parent pulls them down a lot, and the nearer the top, the more often a baby
  falls short: then you have to pick the best ones to go on. The other competitors stop at 100.
- **Grade:** the average of its four limits gives a fish its grade. **Fish details**, the list in **My fish** and the message
  when eggs hatch show it. Grade is how good a fish can become; its pattern is how rare it looks.
  Selling, releasing or delivering an S or better warns you first.

| Grade | Average limit | Bought or found | Selling: of the type's first price |
|---|---|---|---|
| E | below 82 | 7 in 100 | 10% less |
| D | 82 | 27 in 100 | 5% less |
| C | 86 | 47 in 100 | the same |
| B | 91 | 19 in 100 | 10% more |
| A | 100 | hardly ever | 25% more |
| S | 115 | bred only | 50% more |
| SS | 130 | bred only | 100% more |
| SSS | 145 | bred only | 200% more |

- The Training page lists the juveniles and adults that swim in your tank.
- **The fish lists** of Training, Tournament, Races and Expedition show only fish that can take part. One that only needs a rest stays in the
  list, below the rested ones. A line under the list says how many others there are, and which of them only need feeding.

A fish can enter each cup and each race **once a day** (your PC's date): a Local cup, a Regional cup and a Creek race on one
day is fine, two Creek races are not.

**Open menu... > Competition > Tournament** is a knockout of 8 flare-offs. Nobody gets hurt. Each match opens a small window,
in an arena that gets grander with the level; strength, toughness and focus matter most (agility counts in races),
Feisty fish and giants have a small edge, and there is some luck. Semi-final losers play for bronze. A match is settled before you
watch it, so closing the window loses nothing.

| Level | Stamina | Gold | Silver | Bronze | Rivals' stats, about |
|---|---|---|---|---|---|
| Local | 50 | 150 | 80 | 40 | 19 |
| Regional | 60 | 400 | 200 | 100 | 40 |
| National | 70 | 800 | 400 | 200 | 62 |
| International | 80 | 1500 | 700 | 350 | 80 |

A **top 3** finish wins a bronze, silver or gold trophy and lets that fish enter the next level. Selling or
releasing a fish ends its run.

**Open menu... > Competition > Races** are for six fish over five legs, in one go. Sprints ask for agility and a little strength,
hoops for agility and focus (a fish without focus bumps into them), currents for toughness, strength and agility. Zippy
fish have a small edge and giants a small drag. Races share stamina with training and tournaments, but have levels and
trophies of their own. The page shows the course and who swims in the next race.

| Level | Stamina | 1st | 2nd | 3rd | The others' stats, about |
|---|---|---|---|---|---|
| Creek | 25 | 60 | 35 | 20 | 19 |
| Reef | 30 | 160 | 90 | 45 | 40 |
| Ruins | 35 | 320 | 180 | 90 | 62 |
| Moonlight | 40 | 500 | 270 | 130 | 80 |

**Rivals** are six named fish, always with the same look and character: Brutus, Zip, Cordelia, Old Barnacle, Kage and
Vesper. Two of them turn up in every tournament and race, the ones you have met more often, and one in every fish
show. They compete at your level, remember who won last time, and get better with every meeting, up to a point.

## Breeding

Only a **pair** can breed. **Open menu... > My fish > Pairs** shows yours, and who is getting closer.

- **By themselves:** a healthy male and female adult that swim in the tank together bond slowly, and become a pair after
  about two hours of the game running (a little sooner or later: some get on better than others).
- **Matching** two fish costs 30 coins and works at once, or fails. The chance is 35% for strangers and rises to 90% as
  they bond. If it fails they squabble, lose a tenth of the full bond, and the same two need 30 minutes to calm down.
- **Either way they dance for it:** the two find each other and circle, and a heart bursts between them, or breaks if they squabble.
- A pair has a ♥ by their names, swims together and never quarrels. A fish has one partner. If you **separate** a pair,
  the two only become one again if you match them, and neither takes a new partner for 2 hours.

Right-click one of a pair and choose **Breed with...** its partner, or use the Pairs page. It costs
50 coins and always works. In sandbox mode any two adults can, for free and at once. Otherwise it happens in stages:

1. **Courtship:** the pair circle each other under a fresh bubble nest.
2. **Eggs:** the eggs are laid in the nest (the 50 coins are taken now). Click the nest to see the time left.
   After 10 minutes they hatch; dark eyes show shortly before.
3. **Fry:** the hatchling is a tiny, slim fry (it has its own picture, drawn from `source/fry.webp`) for 3 minutes, shown when you click it, then it grows into a baby.

The male guards the nest, so he must be fed (see *Eggs in the bubble nest* below for what goes wrong
if he is not). One clutch at a time. The baby takes one of each parent's two genes for every trait: body, fin and
accent colours blend; tail shape and pattern follow dominance; dumbo fins and shimmer only show when
both genes carry them; now and then a gene mutates. Brothers and sisters can look alike - breed them
with each other to see hidden traits come out.

A new fish's pictures are painted on your PC, which takes a few seconds; until then it shows as a
plain red fish of its type.

### Automatic breeding

**Open menu... > Tank > Automatic breeding** (off at first) lets pairs breed by themselves, for free. A pair does when
both are in the tank, well fed, healthy and in *Good* condition or better, there are no other eggs, and the tank has a
place free for the baby. Then that pair rests for 6 hours, also while the game is closed. Breeding them yourself starts
that rest too, but you can still breed them by hand during it.

## Saying goodbye

No fish stays forever, but none of them dies: it goes back to nature, and you choose the moment.

- A fish has **30 days** with you as an adult. A day counts once it has swum in the tank for 30 minutes, so days you don't
  play and days it is put away don't count. Its details show the day it is at.
- On **day 25** it becomes an **elder** (✦ beside its name, and a golden glint now and then). Training teaches it 40% less, but the
  others learn 1 point more from every good session while it swims with them. It can still breed and compete.
- On **day 30** it is **ready to go**. It drops no coins and can't train, compete, breed, be sold or be put away, and it waits for you,
  however long you take.
- **Right-click it > Say goodbye...** (or **My fish > Goodbye...**) opens a quiet rice paddy at sunset, with its story. Nothing happens until you
  click **Open the bag**; close the window before that and it stays. If both fish of a pair are ready, they can go together.
- It leaves a **farewell gift**: half its sell value, and a fifth more for every heart (one and a half times with five hearts).
- Its partner is free to pair again. If the tank would be empty, a fish you put away comes out, or a young wild betta arrives.
- Now and then one that has left sends a **postcard**.
- Releasing or selling a fish earlier still works, but it brings no ceremony, no star and no place in the Hall of Fame.

**My fish > Family** shows the parents, grandparents and children of any fish, also of those that have gone back to nature. Fish from before
there was a family tree may have parents of whom only the name is known.

**My fish > Hall of Fame** is for fish that came first at least once and then went back to nature. Their own children
learn 1 point more from every good session in what that parent was best at.

### Aquarium rank

**Quests > Aquarium rank** lists 39 things that earn a **star**, for fish, competition, the tank and your collection. A star is yours for good.
Every farewell gives one more, and a champion's two. With enough stars you can hold a small ceremony there for your next rank:

| Rank | Stars | What you get |
|---|---|---|
| Little bowl | 0 | |
| Home tank | 4 | one more place in the tank |
| Planted tank | 9 | the stone lantern |
| Show tank | 15 | one more place, 500 coins |
| Betta house | 22 | the moon gate |
| Grand aquarium | 30 | one more place, 1500 coins |
| Living legend | 40 | the golden betta |

## Expedition

**Open menu... > Competition > Expedition** sends one to three fish exploring for about 8 minutes. They swim, search and fight by
themselves in a small window you can move, hide and open again. Rules: `expedition.py`, window and page: `outing.py`.

- **Who may go:** healthy, well-fed adults from the tank with 30 stamina each. One fish has to stay in the tank. One in a
  tournament or guarding eggs can't go. Whoever is away is not hungry and earns nothing, and its place in the tank is kept.
- **The page:** on the left is the trip (place, team, food), on the right the fish and food to choose from. Click a slot to empty it.
  Number 1 faces trouble first. The line above **Set off** compares your team's stats with the fish there; it doesn't count the food.
  A ✓ on a place means it was explored today.
- **On the way** there are 12 events: coins, food, an old jar (focus), a drifting chest (agility), a net (agility), thorns
  (toughness), a place to rest, three fish that bar the way, and the boss. Natures count too.
- **Fights** are one against one. When your first fish gives up, the next one faces what is left of the other. Energy lost stays
  lost, apart from a little after each event, so take **up to 3 pieces of food**: stamina food wakes up a tired fish by
  itself, a treat may win a friend, and what is left comes back. Stat food counts, and runs out on the way.
- **Win** and the place is cleared. One that gave up on the way is 20 stamina more tired. **Lose** and you keep everything they found, but
  the whole team goes into fish care.
- **A friendly fish** turns up on about one trip in three. Some join for nothing, some ask for a treat or coins (a bit more than it
  would sell for). You have a minute to answer, in the window or on the page; after that the rule you set there decides. In focus mode
  it decides after 4 seconds. Grades go up to A, rarely S, and get better in deeper places.
- **Exclusive patterns:** about one friend in twelve has a pattern the shop never has, a different one in each place, and asks only half
  of what it is worth. They are recessive, can be bred, and have their own place in the Collection.
- **Once a day:** each place can be explored once a day (your PC's date), however it went. The trip waits while the tank is hidden,
  the game is closed or you are in the sandbox.
- **Four places.** Beating the boss of one opens the way to the next. Wins are for a team of three, without food:

  | Place | Stats there | Boss | Only there | Exclusive | About half the trips won at | 9 in 10 at | Coins |
  |---|---|---|---|---|---|---|---|
  | Reed Shallows | 19 | Old Pike | | Reed Tiger | 20 | 30 | 120 |
  | Sunken Forest | 40 | Grandpa Whiskers | a trunk to push aside (strength) | Forest Leopard | 42 | 55 | 240 |
  | Coral Ruins | 62 | Queen Moray | a statue and jellyfish (focus) | Coral Mosaic | 64 | 83 | 350 |
  | The Deep | 80 | The Lantern | a clam with a pearl (agility), jellyfish | Deep Lantern | 81 | 103 | 500 |

## Fish show

**Open menu... > Competition > Fish show**. There are three shows a day (your PC's date), each with its own
theme such as *Best Koi pattern*, *Best Halfmoon*, *Best Giant* or *Best Blue fish*, and five rival fish.
Pick a show, one of your fish and a routine, and enter it. A window shows the whole evening: the others take their
turns, yours goes on last under the spotlight, the judges hold up their cards, and the first three go on the podium.
**Skip** jumps to your fish and then to the end; closing the window loses nothing.

- **Three judges** give up to 10.0 each. Madame Pearl looks at colour and pattern (rarer is more, and shimmer
  helps), Professor Finley at fins and shape (pricier tails, and giants), Maestro Bubbles at the routine. Fitting
  the theme adds 0.8 with each of the first two. Their taste adds or takes up to 0.4, fixed by the show and the fish.
- **The routine** is where training counts, and mood and condition too. Feisty fish get 0.6 more for it.

| Routine | Leans on | Chance of a slip | |
|---|---|---|---|
| Elegant glide | Focus | none | Safe, but tops out lowest |
| Power flare | Strength | 12% untrained, 4% at 100 | In between |
| Daring spin | Agility | 34% untrained, 10% at 100 | The highest scores, and the worst falls |

- **A named rival** enters every show, Cordelia most often. Each remembers you, and performs better every time you meet.
- **Who can enter:** a healthy, fed adult swimming in your real tank (not put away). Each show takes one fish, and the same fish may enter
  all three. If nobody can enter, the page says why. Not in the sandbox.
- **Prizes** (for each show): 1st 250 coins and a ribbon, 2nd 120, 3rd 60. Each ribbon adds 10% to that fish's sell
  value (see **Selling**), and its details show how many it has won.

## Fish codes

Share a fish as a line of text, like `BETTA-AEPB4-KA6DY-...`:

- **Share fish (card and code)...** (right-click a fish > More) makes a card with its picture, name, type,
  personality, stage and coins earned. Copy the code, copy the card picture to paste into a chat, or save it in
  Pictures\Betta Tank. A mystery baby has none yet, and sandbox fish can't be shared.
- **Add a fish from a code...** (right-click menu) takes a pasted code, shows the fish, and adds it
  as a **baby** for what its type and rare traits are worth (free in the sandbox). It still has to grow up, and its gender is new.
- The code holds the fish's colours, pattern, tail and hidden traits, so its babies come out the same
  as the original's. A mistyped or cut-off code is refused. Codes keep working in later versions:
  new patterns and tails are only ever added to the end of the lists in `genes.py`.

## Collection book

**Open menu... > Collection**. Its **Rewards** tab has coins for milestones, which you claim with a click (a seal on the ribbon tells you when): 5, 10 and 15 types; 4, 8 and 11
patterns; 10 to 165 combinations; and 500 for every type in one pattern, or every pattern on one type. It records
every look you have ever owned,
even after you sell the fish:

- **Types:** the 15 tails, as a picture once found and a `?` until then.
- **Patterns:** the 11 patterns plus the shimmer and giant traits, with how rare each is.
- **Combinations:** a grid of every type with every pattern (165 squares). Point at one to see which it is.

A speech bubble tells you when something new goes in. A mystery fish counts once it has grown up,
and sandbox fish never count. A save from before the book fills it from the fish you own.

### Eggs in the bubble nest

When a nest is **full**, right-click its builder, or the fish it is paired with, and choose
**Spawn in the nest**. The pair dance under the nest, then lay eggs. It is free, unlike **Breed with...**,
which builds the nest for you:

- Pearly eggs appear under the bubbles. After 10 minutes they hatch into a baby (dark eyes show shortly
  before), which gets a name from the name library and waits in **My fish** if the tank is full. It starts as a fry.
- One clutch at a time. Clicking a nest with eggs in it does not pop it.
- The builder must stay healthy and fed. If it goes hungry, falls sick, or is put away or removed, the
  nest breaks up and **the eggs are lost**.
- Eggs are saved. Closing the game keeps them: they hatch when time is up, even if the game was closed
  (the baby is there when you come back). In the sandbox they wait.

## Photo mode and tank themes

- **Take a photo** (right-click menu, or the bottom of the **Open menu...** sidebar) saves the tank as a PNG in `Betta Tank` in your Pictures folder: your wallpaper, the
  fish, decorations, nest, bubbles and coins, without your desktop icons or other windows. Names are left out.
- **Tank theme** (**Open menu... > Tank**, appears once you own two wallpapers) changes the wallpaper for you:
  - **A different wallpaper every day** goes through the wallpapers you own, one per day.
  - **Day and night** uses one wallpaper from 7:00 to 19:00 and another after that. At first these are
    *Sunlit Seascape* and *Moonlit Depths* if you own them. Pick one in **Open menu... > Wallpapers** and it
    becomes the one for the time of day it is now.
  - A wallpaper you buy or pick yourself stays until the next day, or time of day, also if you restart the game.

## Filming the tank

**Open menu... > Film** records the tank and makes an MP4 of it (60 pictures a second) in `Betta Tank` in your
Pictures folder. Like photos, films show only the tank: no windows, icons or messages. Matches, races and shows
have windows of their own and are not in it.

- **Camera**: *Follow a fish* glides along with it, *Stay still* films a frame you drag into place first, and
  *Whole tank* shows everything (with the water out of focus above and below it in a tall frame).
- **Frame**: 9:16 (1080 x 1920), 4:5, 1:1, 16:9 or your own size, from 240 to 3840 pixels a side. **Zoom**: wide, medium or close.
- **Length**: 15, 30 or 60 seconds, or until you stop it (5 minutes at most). While it records, a small panel shows the time, with
  **Stop** and **Discard**. It waits while the tank is hidden.
- **Game sounds** are the coins and rewards, also if you play without sound. The rest of the film is silent. The
  followed fish's name can be written in the video.
- Right-click a fish > **Film this fish** starts at once, with the settings of last time.
- Your last 5 recordings are kept, and **New video** makes another video of one with other settings: another fish, zoom or
  frame. Removing a recording leaves its videos alone.

It needs the free program ffmpeg (`winget install ffmpeg`, once), or `ffmpeg.exe` beside the built game.

## Sandbox mode

Choose **Try the sandbox** at the top of the main window, or in the right-click menu, to play without coins.

- Add any type of fish for free, fully grown, and remove them whenever you like. As many swim as your tank has places for,
  and at least one stays.
- Right-click a fish to switch its **Stage** (baby, juvenile, adult) or choose its **Colours** and
  pattern, or pick **Random colours and pattern** (the Colours window has a **Randomize** button too).
- Every new fish gets a name from a library (Ember, Pearl, Mochi...). The rename box has a **Random name**
  button.
- Fish are never hungry or sick. No coins drop and there are no reminders. The shop is hidden.
- Your own fish are **paused** and untouched. **Back to my tank** returns to them.
- The first visit starts with copies of the fish in your tank. After that the sandbox stays as you
  left it. The app always opens in normal mode.

## The game

- **Hunger:** peckish 30 minutes after being full, hungry after 1 hour (you get a notification),
  sick after 4 hours. Medicine costs up to 20 coins, so you are never stuck.
- **Under the weather:** now and then (about once in 40 hours of tank time for each fish, sooner in murky water, when
  hungry or in low condition) a fish falls ill, one at a time; failed training can do it too. It makes no coins and
  can't train, compete, breed or be delivered until it has been in **Open menu... > My fish > Fish care** (or right-click it):
  30 minutes, also while the game is closed, for up to 25 coins. It leaves the tank meanwhile (its place is kept), is fed
  there, and swims back in once it is well. After that no bad luck strikes it for 12 hours.
- **No deaths:** it can't get sick while the app is closed, the PC is asleep, or a fullscreen app
  is hiding the tank.
- **Coins:** a well-fed fish drops one about every minute (an adult) or a bit over a minute (a juvenile). Each fish's
  wait varies a little and starts at a different point, so they don't all drop together. The fuller a fish is, the
  faster it works (down to 60% speed as it nears peckish); sick fish drop none. Babies drop none.

  | Drop | Worth | Who drops it |
  |---|---|---|
  | Bronze coin | 2 | juveniles |
  | Silver coin | 3 | adults |
  | Gold coin, sparkling | 15 | adults now and then (6 in 100), juveniles less often (2 in 100) |
  | Diamond, sparkling | 150 | very rarely, an adult that has already produced over 1000 coins |

- **Hunger and stamina bars:** click a fish and its speech bubble shows how full and how rested it is.
- **Growth:** a fish you buy in **Shop > Fish** arrives as a juvenile (a Mystery Fish and a bred fish start younger; a fish from Today's fish arrives at the stage shown). Babies turn juvenile after 15 meals and adult after 50. A bred hatchling is a **fry** first (3 minutes).
  Adults drop silver instead of bronze.
- **New fish:** a fish you buy, add or bring out of **My fish** drops in from the top of the screen
  in a splash of bubbles, and the others swim over to look.
- **Face-off:** two juveniles or adults that meet turn mouth to mouth and flare, then swim apart.
  Sometimes one wins: it chases the other, which hides by a decoration or at the edge.
- **Nest guarding:** a nest owner rushes at any fish that comes close, and sends it off.
- **Pellet snatching:** a juvenile or adult that just misses a pellet glares at the one that got it.
- **Courtship:** when you breed two swimming fish, they circle each other near the top, then lay eggs.
  Opening the feeder or moving a parent cuts the dance short, but the eggs are still laid.
- **Babies** sometimes tag along behind an adult.
- **Sleepers:** now and then a fish nudges a sleeping one, which wakes with a grumpy puff and leaves.
- None of this changes hunger, health or coins.
- **Personality:** every fish has one, shown when you click or right-click it. A tank gets a mix of
  them. Babies get their own, not their parents'.

  | Personality | How it behaves | Its edge |
  |---|---|---|
  | Feisty | flares quickly and often, picks face-offs and usually wins them | +0.6 for its routine in fish shows |
  | Shy | keeps away from other fish and never flares | once bonded, brings presents twice as often |
  | Zippy | swims much faster and rests little | coins come 10% faster |
  | Lazy | swims slowly, rests long and sleeps a lot | gets hungry 20% more slowly |
  | Curious | visits your cursor and pokes sleeping fish | finds a coin every 20 minutes or so |
  | Greedy | races for food | every fourth pellet counts as one meal more |
- **Fins:** they all flow: a wave runs down the tail and along the top, bottom and belly fins, and the side fin beats.
- **Galaxy fish:** a night sky with glowing clouds in the fish's brightest colour, and a few big stars that twinkle as it swims.
- **Bubble nest:** a fed, healthy adult builds one at the top of the screen. Click it to pop it.
  It also breaks up when its builder gets hungry.
- **Bubbles:** after eating, when it dashes or flicks its tail, and while it rests or sleeps.

## Shop

**Shop > Decor** sells the decorations. Drag one to move it afterwards. Right-click it to put it away;
**Shop > Decor** brings it back, in the same place.
They stand on the desktop itself, so any window you open covers them; the fish swim in front of everything.
The plants sway with the water, and now and then bubbles come out of the castle gate.

The tank holds **6 decorations** at once; the effects have no limit, so every decoration you own can be working. The top of
**Shop > Decor** counts both. One you buy (or are given) when the tank is full is put away until you swap it. A tank from before
this limit keeps everything it owns, but the surplus is put away.

An effect comes on top of what your wallpaper does, and works also when the decoration is put away. **Effect off** beside it in
**Shop > Decor** (or in its right-click menu) stops that:

| Decoration | Effect | Who uses it |
|---|---|---|
| Green plant | fish get hungry 15% more slowly | fish hide among the leaves |
| Coral garden | fish grow fond of you twice as fast | fish peck at it |
| Stone arch | algae grows 50% faster: more wafers, if you can harvest them | fish swim through it, coin collectors climb it |
| Castle | stamina comes back 25% faster while the game runs | fish hide inside, coin collectors climb its wall |
| Driftwood arch | +1 agility from good training | fish swim through it |
| Old jars | +1 toughness from good training | fish rest behind them |
| Shipwreck | 25% more surprises | fish hide in it, and bubbles come out of the hole |
| Water lilies | fish fall ill 25% less often | fish nibble at the roots |
| Glass float | pairs bond 25% faster | fish peck at it |
| Floating island | +1 focus from good training | fish peck at the moss |
| Stone lantern (a gift) | +1 strength from good training | fish rest behind it |
| Moon gate (a gift) | eggs hatch 15% sooner | fish swim through it |
| Golden betta (a gift) | 10% bigger prizes in every contest | fish peck at it |

**Fish play on these five** by themselves while they stand in the tank and no window covers them. Every other time or so it teaches
them something: +1 to a stat, at most 5 points a day for each fish (**Fish details** shows how many today). Babies only play.

**A fish of yours has to win something first** before the shop sells one. A win counts for good, also when that fish has left.

| Decoration | Coins | For sale after | How they play | What they may gain |
|---|---|---|---|---|
| Swimming hoop | 900 | winning the Creek race | dash through it, there and back | agility |
| Old mirror | 1100 | winning a fish show | flare at the fish in there | focus |
| Hot spring | 1300 | winning the Regional cup | hold out over its bubbles | toughness |
| Water wheel | 1400 | winning the Local cup | push it round | strength |
| Moss ball (floats) | 1600 | winning the Reef race | bump it about | any stat |

The three gifts are not for sale: they come with your **aquarium rank**.
The water lilies, the glass float, the island and the moss ball **float**: they hang in the water, bobbing a little, wherever you drag them.

Shy and curious fish go there most, and the loser of a face-off hides in the castle or the plants. Fish and collectors only
use a decoration you can see, not one behind a window.

### Selling

A baby always sells for 10 coins. A juvenile sells for 30% of its type's first price and an adult for 80%, more with a rare
pattern, shimmer or giant size. Every first place in a show, tournament or race adds 10% (up to 10 times), and training
adds 3 coins for each stat point above 120 in all. The **grade** adds or takes a share of the type's first price (see
**Limits**); a rare look does not multiply that part. The farewell gift is a share of the sell value, so it follows the grade too.

**Shop > Fish** shows the shape of every type. You choose the **type**; the colours and pattern are a surprise, so two of the same type rarely match.

| Type | Coins | | Extras (bought once) | Coins |
|---|---|---|---|---|
| Veiltail | 100 | | Better pellets, four stages (see **Food**) | 60 to 2000 |
| Wild Type | 125 | | Snail (collects coins) | 100 |
| Round Tail | 125 | | Hermit crab (collects coins, a bit faster; after the snail) | 250 |
| Plakat | 150 | | Auto feeder (feeds every fish in the tank) | 1000 |
| Delta | 175 | | Green plant | 300 |
| Halfmoon | 200 | | Coral garden | 400 |
| Comb Tail | 225 | | Stone arch | 500 |
| Spade Tail | 250 | | Castle | 1000 |
| Crowntail | 300 | | Red crab (collects coins, very fast; after the hermit crab) | 600 |
| Half-sun | 350 | | Prawn (the fastest, leaps to catch falling coins; after the red crab) | 1200 |
| Over-halfmoon | 400 | | Driftwood arch | 800 |
| Double Tail | 450 | | Old jars | 600 |
| Rosetail | 500 | | Shipwreck | 1500 |
| Feathertail | 550 | | Water lilies | 450 |
| Dumbo | 600 | | Glass float | 550 |
|  |  | | Floating island | 1200 |
| | | | Algae harvesting (your collector learns) | 300 |
| | | | Crab guard (your collector learns; after the snail) | 400 |
| | | | Treasure sense (your collector learns; after the snail) | 800 |

| Pattern | How often |
|---|---|
| Solid | 30 in 100 |
| Ombre, Butterfly | 16 in 100 each |
| Cambodian, Mustard Gas | 8 in 100 each |
| Marble | 7 in 100 |
| Koi | 5 in 100 |
| Samurai, Dragon Scale | 3 in 100 each |
| Galaxy, Alien | 2 in 100 each |

About 3 in 100 are **giants**: the adult is half as big again. It is a hidden trait, like shimmer.

Each fish you buy makes the **next one of that type** dearer, by a quarter of its first price: a
Plakat costs 150, then 188, then 225. Selling does not bring the price down.

The Shop shows only the black shape of a type, because the colours are a surprise.

**Mystery Fish** (250 coins, never dearer) is a dusky purple baby. When it grows into a juvenile it shows
which type and colours it is, and its grade.

**Selling** (right-click a fish, or **My fish**):

| Fish | You get |
|---|---|
| Baby | 10 coins |
| Juvenile | 30% of its type's first price |
| Adult | 80% of its type's first price |

Juveniles and adults fetch 30% more for marble, 50% more for koi, 60% for samurai and dragon scale,
80% for galaxy and alien, and 30% more again for shimmer or a giant. The grade counts too (see **Limits**). The
last fish in the tank can't be sold, and neither can one that is ready to go back to nature.

About 8 in 100 also shimmer. A fish can carry a rarer pattern or tail, dumbo fins or shimmer without
showing it, and pass it on when you breed it.

## Food

Pellets come in **packs of 100 for 200 coins** (**Shop > Food**), as many packs as you like, whatever their stage. You
start with one pack. Dropping one uses it up; one nobody eats goes back in the box. When the last one is gone you are
told, and there are no free ones: buy the next pack before your coins run out. **Shop > Upgrades** sells better
pellets, bought once each. It shows one card, for the next stage, in this order:

| Pellets | Coins | Meals each counts as toward growing |
|---|---|---|
| Plain | yours from the start | 1 |
| Premium | 60 | 2 |
| Protein | 300 | 3 |
| Gourmet | 800 | 4 |
| Royal | 2000 | 5 |

Every pellet fills a fish by the same 20 minutes; the better ones only make it grow sooner. They are also more fun to
watch: Premium throws a few sparks, Protein more of them with a ring, Gourmet bursts into gold glitter, and Royal
trails stardust and leaves it twinkling round the fish.

**Shop > Food** sells buff food in packs, 2 or 3 of each a day. Four kinds are never sold: they come out of surprises (treasure
chests and drifting bottles) and what a collector with Treasure sense digs up.

| Food | Pack | Coins | What it does (10 minutes a piece, unless it says otherwise) |
|---|---|---|---|
| Bloodworm | 10 | 120 | coins come twice as fast |
| Brine shrimp | 10 | 100 | gold coins are five times as likely |
| Daphnia | 10 | 40 | swims half as fast again, doesn't sleep, and gets hungry twice as fast: more meals, so it grows sooner |
| Waxworm | 10 | 60 | grows fond of you three times as fast |
| Mosquito larvae | - | only found | stamina comes back six times as fast, for an hour each |
| Spirulina | - | only found | good training teaches one point more |
| Moon jelly | 10 | 90 | never falls ill by itself, and gets hungry half as fast |
| Fire shrimp | - | only found | breakthroughs and auras are twice as likely |
| Egg yolk | 10 | 80 | every meal of a baby or a juvenile counts double |
| Sea grapes | 10 | 90 | training never fails |
| Beef heart | 5 | 100 | +15 strength for 30 minutes |
| Glassworm | 5 | 100 | +15 agility for 30 minutes |
| Clam | 5 | 100 | +15 toughness for 30 minutes |
| Glowing plankton | 5 | 100 | +15 focus for 30 minutes |
| Royal jelly | - | only found | +10 to all four stats for 30 minutes |

**Stat food** (the last five) lifts a stat past the fish's own limit, and even past 150. It counts in tournaments, races, shows and
against invaders, and shows as a gold part of the bar in **Fish details**. Training, what a baby inherits, the grade and the
sell value go by the real stats. In a tournament the stats are taken when the fish enters. More of the same adds time, not points;
royal jelly works on top of the others.

- Click a fish to see how long each boost has left.
- A pack you buy is what the feeder drops next. Switch with `Ctrl+Alt+G`, the mouse wheel or **Food** in the menu.
- Each piece dropped uses one. A piece nobody eats goes back in stock.
- The fish that eats it lights up, and you read what it got.
- Buff food is not a meal: a fish takes it full or hungry, and it changes neither hunger nor growth.
  Babies drop no coins and don't train, so they leave bloodworm, brine shrimp, mosquito larvae, spirulina, fire shrimp,
  sea grapes and stat food alone, and an adult has no use for egg yolk. A fish that couldn't love you more leaves waxworms.
- A second piece of the same food adds its time once more.
- Different treats work together. Boosts pause while a fish is put away or the game is closed.
- Sandbox mode has pellets only.

**Stamina food** is sold there too, one at a time. It goes straight to the fish you choose: right-click it, or use the
buttons on the Training, Tournament and Races pages. What you don't use keeps.

| Food | Coins | Brings back | Sold a day |
|---|---|---|---|
| Algae wafer | 15 | 10 stamina | 3 |
| Tubifex cube | 40 | 25 stamina | 3 |
| Krill | 90 | 50 stamina | 2 |
| Caviar | 200 | all of it | 1 |

When 20 pellets or fewer are left, a fish reminds you to buy more, and again every half hour until you do.
In focus mode that waits until you switch it off.

The **auto feeder** drops a pellet of your current stage for each fish about every 20
minutes, before it is ever peckish, out of your pellet stock. While the tank is hidden or behind a fullscreen app it feeds them unseen;
behind a fullscreen app, where fish earn nothing, that is free. It can't
cure a sick fish (give it medicine), and buff food is still yours to give.

Its machine hangs in the upper half of the tank, and the pellets fall out of it. Drag it where you like. Right-click it, or use
**Shop > Upgrades**, to put it away: it feeds your fish just the same, only from the top of the tank as if by itself.

A **Bigger tank** (one more place) costs 300 coins, then 500, 700 and so on.

## Focus mode

Right-click anything in the tank and choose **Focus mode**, then a bottom corner. The fish go there and swim slowly in that
part of the screen until you choose **Off** (or start the game again). Meanwhile:

- They don't visit your cursor, quarrel, play or blow bubbles, and nothing pops up or makes a sound by itself. What you do
  yourself still answers, and Windows still notifies you when a fish is hungry or sick.
- No new crabs, algae, invaders or surprises come. A crab that was there leaves.
- They still get hungry and make coins, which fall in that corner. The auto feeder feeds them without dropping pellets.
- Food you drop yourself still brings them out; then they go back.

## Trouble in the tank

Three things go wrong now and then. None can hurt a fish for good, and they only run while you can see the tank.
**Open menu... > Tank** switches them off: **Crab raids and algae** and **Invading fish** (the sandbox never has them).

- **Crab raider.** Every 15 to 35 minutes a dark mud crab scuttles in along the floor and takes the coins
  lying there (it can carry three). It stays until you **click it**: then it drops what it stole, you get that
  back and a 5 coin bounty. A healthy juvenile or adult that isn't shy may flare at it (Feisty fish most often),
  but that only makes it cower for a moment. If your coin collector has **Crab guard**, it runs at the crab after a
  few seconds and chases it off: you get your coins back, but no bounty unless it is a **Bounty hunter**.
- **Algae.** Every 6 to 12 minutes a patch of algae grows on the floor, up to five. Each patch makes your
  fish hungry 20% sooner, so a murky tank needs feeding more. **Click a patch** to wipe it off. With **Algae harvesting**
  (300 coins) it becomes an algae wafer, and your coin collector gathers patches too, a wafer each.

- **Invading fish.** Every 1 to 2 hours a dark stranger with a skull before its name swims in and wants your tank. It only
  comes when your best adult has about 25 in its stats, and never while one of your fish is unwell or in care.
  - For a minute it looks round. **Click a fish** to send it, or one adult steps up by itself: Feisty ones sooner, Shy ones last.
    Click the invader, or right-click a fish, to see what to expect: *should win, an even fight, risky* or *hopeless*.
  - They flare nose to nose until one has no nerve left. Strength counts most, then toughness and focus, then agility.
    **A fish that loses is unwell** and needs fish care. Hiding the tank or closing the game doesn't save it.
  - The winner gets 40 to 160 coins (by the invader's level), a better mood for the rest of the day, and it counts on its card.
  - Lost? You can send two more, and the invader is a little more tired each time. No second fish goes by itself.
  - If nobody beats it, it stays for about 10 minutes, scares the others, steals a pellet now and then, and leaves, taking 10 to 30% of your coins and some of one kind of food. One that has
    beaten a fish of yours may come back, for half as much more.
  - One in eight is a **giant**: much stronger, for double the coins.
  - Rarely (6 times in 100, twice that with Fire shrimp), a cornered fish bursts into the same **aura** as in contests.

## Coin collectors

There is room for **one** coin collector at a time. You can own several; putting one out puts the other away. The
**snail** and the **hermit crab** crawl along the bottom picking up the coins that land. The hermit crab is a bit faster
(and sold once you own the snail). The **red crab**, sold after it for 600 coins, is much faster. The **prawn**, sold after
the red crab for 1200 coins, is the fastest: it swims just above the bottom and leaps to catch coins as they fall.
Right-click a collector to put it away; **Tank** in the menu brings it back.
**Shop > Helpers** sells the collectors on its left page and their skills on its right. There, too, **Use** puts one you own\nto work, and **Working** marks the one that is out.

On its own a collector only picks up coins. **Shop > Helpers** teaches it more, once for all of them:

| Upgrade | What it does | Coins |
|---|---|---|
| Algae harvesting | gathers algae; every patch it or you take becomes a wafer | 300 |
| Crab guard | chases the mud crab off (after the snail) | 400 |
| Treasure sense | every 20 to 40 minutes on screen, digs up coins or buff food (after the snail) | 800 |
| Composter | one patch in four gives two wafers (after Algae harvesting) | 350 |
| Bounty hunter | a crab your collector chases off pays you the 5 coin bounty (after Crab guard) | 250 |
| Fetcher | opens a chest, or catches a bottle, that you are about to miss; the letter waits under **Collection > Letters** (after the snail) | 600 |
| Lucky shell | one coin in ten that your collector picks up counts twice (after the snail) | 900 |

In **Open menu... > Tank**, **Coin collector** picks which one is out. One that is put away collects nothing.

## Today's fish

**Shop > Today** sells 2 to 5 particular fish, new each day by your PC's date. Each card shows
the fish's picture, type, pattern, special traits, stage and gender. Its looks are shown before you buy; it can still carry hidden traits.

- The price follows the type and stage (a juvenile costs more than a baby, an adult about twice as
  much), rises for rare patterns, shimmer and giants, and varies a little from day to day.
- **Refresh** swaps the fish and the wallpaper on sale for others, up to 3 times a day: 50 coins, then 100, then 200.
  The next day the new stock is free and the price is back to 50. Food limits don't start over.
- A fish you buy leaves the list. It does not make its type dearer in the ordinary shop.

## Wallpapers

**Shop > Today** and **Wallpapers** offer one desktop picture a day, chosen from the ones you don't own yet.
The nine pictures in `background/` each have their own price (100 to 700 coins), and the day's price
moves a little either way. Once you buy it, nothing else is on sale until tomorrow, unless you **Refresh** the shop.

Each one does something for your fish while it is on your desktop (your own wallpaper does nothing):

| Wallpaper | Effect |
|---|---|
| Sunlit Seascape | coins come 10% faster |
| Tranquil Reef | +1 agility from a training session that goes well |
| Sunken Ruins | +1 strength from a training session that goes well |
| Treasure Chest Ruins | 50% more bottles, chests and visitors |
| Sunset Seabed | stamina comes back 50% faster while the game runs |
| Cherry Blossom Garden | fish fall ill half as often |
| Moonlit Depths | +1 focus from a training session that goes well |
| Frozen Pond | +1 toughness from a training session that goes well |
| Crystal Cavern | gold coins are 50% more likely |
| Kelp Forest | fish get hungry 10% more slowly |
| Mangrove Roots | eggs hatch 25% sooner (as they are laid) |
| Lotus Pond | pairs bond 50% faster |
| Glowing Jellyfish Bay | fish grow fond of you 50% faster |
| Volcano Vents | training is 10% cheaper |
| Lost City of Atlantis | 10% bigger prizes in shows, races and tournaments |

- Buying a wallpaper sets it as your desktop picture straight away. The game remembers what you had
  before, so **Your own wallpaper** on the Wallpapers page (once you own one) puts it back.
- The Wallpapers page previews today's wallpaper large. Your own wallpapers show as thumbnails; the ones you
  haven't met yet are "?" cards, so they stay a surprise until they are on sale.
- Switch between the wallpapers you own in **Open menu... > Wallpapers**. After switching, the next switch has to wait
  30 minutes. A wallpaper you just bought goes on at once and starts that wait too. Your own wallpaper can always go
  back on. The tank theme waits its turn too: a change that falls in those 30 minutes comes right after them.
- It changes Windows' wallpaper only, not its fit setting (use *Fill* so the picture covers the screen).
- Sandbox mode has no shop, so no wallpapers are sold there.

## Notes

- The tank uses the main monitor only, and hides during fullscreen apps and presentations.
- With five fish it uses about 35-70 MB of RAM (more at larger sizes), about a quarter of one CPU
  core while they swim and up to about 40% while they chase food. A bigger tank costs more: in one
  test, 20 fish used about a third of a core and 40 about half.
- Coins still on the floor are banked when you quit.
- If the save file is damaged, the game keeps a copy beside it (`save.json.bak`) and tells you.
- **Open menu... > Tank > Reset all progress...** starts over with a new pair and 100 coins, after asking. Your settings stay, and
  the old save is kept beside the new one (`save.json.bak`, then `save.json.2.bak`...). To go back, quit the game,
  delete the new `save.json` and give that copy its name.
- Progress is saved in `%APPDATA%\BettaTank\save.json`, with your painted fish beside it. Problems are
  written to `error.log` there. An older save next to the program is copied over the first time.

## Changing things

| File | What is in it |
|---|---|
| `game.py` | Rules: timers, prices, gold and diamond chances |
| `betta_tank.py` | The app: feeder, coins, decorations, menus |
| `mytank.py` | The small boxes: names, confirming, colours, fish codes, the share card |
| `pairs.py` | Who bonds with whom, matching, and when pairs breed by themselves |
| `pages.py` | The My fish (with details), pairs, quests, wallpaper, collection and fish show pages |
| `fish.py` | How one fish looks, swims and eats |
| `sprite.py` | The small transparent window everything is drawn in |
| `bubbles.py` | Bubble effects |
| `decor.py` | How fish and coin collectors use the decorations |
| `legacy.py` | The rules of a fish's days, its farewell, the family, the Hall of Fame, stars and rank |
| `farewell.py` | The windows for a farewell and for a new rank (drawn in `source/farewell*.jpg`, cut by `tools/slice_legacy.py`) |
| `heritage.py` | The Family, Hall of Fame and Aquarium rank pages |
| `prawn.py` | The prawn's leaps |
| `social.py` | What fish do to each other, and the drop-in |
| `nest.py` | The bubble nest and its eggs |
| `hostile.py` | The crab raider and the algae |
| `invasion.py` | Invading fish: who comes, who may face it, and what a face-off does |
| `invader.py` | The invader in the tank |
| `tools/moment_effects.py` | Draws the hearts, the chest's light and coins and the visitor's stardust, and writes their chimes |
| `tools/buff_effects.py` | Draws what buff and stamina food do to a fish, and makes the sounds of the menu, the shop and the feeder |
| `surprise.py` | The bottle, the treasure chest and the rare visitor (drawn in `source/surprise.jpg`, cut by `tools/slice_surprise.py`) |
| `letters.py` | What is written in the bottles, the riddles and the treasure maps |
| `parchment.py` | The window a letter is read in, and crumpled up |
| `petting.py` | What a fish does when you click it or keep your cursor by it |
| `autofeeder.py` | The auto feeder's machine |
| `contest.py` | Stats, stamina, condition and mood, training, the tournament rules and how likely an aura is |
| `arena.py` | The Training and Tournament pages |
| `aura.py` | The flames round a fish that has a breakthrough or an aura in a contest, drawn from its outline (the light, rays and sounds: `tools/aura_art.py`) |
| `stage.py` | The windows a match and a training session are watched in |
| `raceway.py` | The window a race is watched in |
| `races.py` | The rules of the races |
| `shows.py` | How a fish show is judged: the judges' cards and the routines |
| `pageant.py` | The window a fish show is watched in |
| `rivals.py` | The named rivals: who they are and what they remember |
| `tools/card.py` | Draws the fish card on `sprites/items/card_frame.png` (Pillow, only when you open Share fish) |
| `theme.py` | The colours of the windows you watch something in (dark purple, cream, gold), and the plain look of the small boxes |
| `filming.py` | Recording the tank, the Film page, and the panel and frame you see while filming |
| `film.py` | Draws a recording as a video, in a process of its own: the camera, the pictures, the sounds |
| `paper.py` | The look of the main window: paper, ink, raised buttons, and where everything is on the book |
| `gamemenu.py` | The main menu: a logbook with ribbons, drawn from `sprites/book/` (built when opened, destroyed when closed; no animation) |
| `genes.py` | Heredity: genes, breeding, random shop fish |
| `tools/bred_art.py` | Paints each fish from `tools/templates/` |
| `win.py` | Global shortcut, tray icon, fullscreen detection |

Each type of fish is one red drawing in `raw/betta_templates/`, all over the same body.
`tools/bred_art.py` recolours it from a fish's genes. `veiltail_flare.webp` is the same drawing with the gills open; its head is used for every type. After changing a drawing, run these:

```
python tools/betta_templates.py
python tools/bred_art.py --types
python tools/make_lineup.py
```

`--types` also clears `sprites/painted/`, so your own fish are painted again with the new drawing.
If you change how `bred_art.py` paints, raise `ART_VERSION` in `genes.py` so everyone's fish are redone.

The coin collectors are cut from `source/snail.webp`, `source/hermit.webp` and `source/ghostcrab.webp` (the red crab) by
`tools/slice_sheets.py`. All fish share `source/baby.webp` for their baby stage, tinted with their
colours, and `source/fry.webp` for the fry stage before it (`tools/add_fry.py` adds it to the
ready-made types; `tools/bred_art.py` paints it for bred fish).
The trails and bursts of the better pellets are drawn by `tools/food_effects.py`,
the finish line and the sounds of a match and a show by `tools/arena_art.py`. The arenas, the crowd, the
gym, the theatre, the race courses, the judges, the trophies and fish care are painted: `tools/slice_arena.py` cuts
them from `source/` (both into `sprites/arena`), and `tools/slice_trip.py` the places of the expeditions. `ART_PROMPTS.md` has the prompts they were made with.
The coins and diamond are cut from `source/coins.png`; `tools/make_items.py` also draws the pickup
burst and writes the chimes. The crab, algae (`source/algae.webp`), foods are drawn pictures in `source/crab.webp`,
`source/items_pests.webp` and `source/items_goods.webp`, cut and shrunk by `tools/slice_items.py`
(run it after changing one; it overwrites those sprites in `sprites/items/`).
The newer decorations, the prawn, the wild crab (the red crab in other colours) and the feeding cursor come from `source/decor_2.jpg`,
`source/prawn.webp`, `source/snail_shell.webp`, `source/hermit_shell.webp`, `source/ghostcrab.webp` and `source/feeder.jpg`, by `tools/slice_more.py`. The stamina food, the five newer
buff foods, the auto feeder and the letters come from `source/foods.jpg`, `source/feeder_letters.jpg` and `source/parchment.jpg`, by
`tools/slice_letters.py`.
The decorations fish play on come from `source/decor_3.jpg`, by `tools/slice_play.py`, which also turns the wheel and crumples the letter.
The older decorations are cut from `source/decor.jpg` by `tools/slice_decor.py`, which also makes the plants sway.
The logbook and its ribbons, tag, seal and buttons are cut from `source/logbook.jpg` and `source/logbook_pieces.jpg`
by `tools/slice_logbook.py` (run it after changing one, or the sizes in `paper.py`).

To build a Windows program that needs no Python, run `pip install pyinstaller` once, then
`python build_exe.py`. It appears in `dist/BettaTank/`.

Tests: `python -m unittest` (`test_game.py` has the rules, `test_pairs.py` pairs, breeding and the wait between wallpapers, `test_quests.py` claiming rewards, `test_balance.py` the price of food and the limits and locks on decorations, `test_caps.py` the limits of each fish, claiming milestones and painting show rivals ahead, `test_rules.py` stamina from first places, the wait after separating and what an invader takes, `test_play.py` gold hearts, petting and the decorations fish play on, `test_film.py` filming, `test_legacy.py` farewells, the family and the rank, `test_invasion.py` invading fish, `test_letters.py` letters, the newer foods, the auto feeder's machine and auras in contests, `test_expedition.py` expeditions, `test_app.py` the app and its windows, off screen)
