"""The prawn: a coin collector that does not wait for a coin to land.  It runs under one, crouches and leaps."""
import math
import random

GRAVITY = .9                 # pixels a tick, each tick
REACH = 260                  # how high it can jump
FAR = 230                    # and how far to the side it takes off from
CROUCH = 5                   # ticks
GRAB = 42                    # how near a coin has to be, from its middle
HOP = 24                     # lower than this it just waits for the coin
SINK = 2.0                   # how fast coins fall (App.move_items)


def poses(app):
    """Crouching, going up, level and coming down: facing right (0) and left (1)."""
    if "leap" not in app.helper_cache:
        right = [app.picture(app.helper_folder("prawn"), f"leap_{i}.png") for i in range(4)]
        app.helper_cache["leap"] = right, [app.mirrored(p) for p in right]
    return app.helper_cache["leap"]


def falling(app, s):
    """The coins still on their way down, the nearest first."""
    return sorted((c for c in app.coins if c.y < app.floor(c) - HOP), key=lambda c: abs(c.x - s.x))


def aim(s, coin, ground):
    """(speed sideways, speed up, ticks) to meet that coin at the top of the jump, or None."""
    ticks = 12
    for _ in range(6):                                       # it falls meanwhile, so the jump gets shorter
        high = ground - (coin.y + SINK * (CROUCH + ticks))
        if not HOP < high <= REACH:
            return None
        ticks = math.sqrt(2 * high / GRAVITY)
    across = (coin.x - s.x) / ticks
    return (across, GRAVITY * ticks, ticks) if abs(coin.x - s.x) <= FAR else None


def leaps(app, s):
    """Every tick.  True while it is jumping: then nothing else moves it."""
    ground = app.helper_floor(s) if not s.jump else s.jump["ground"]
    if not s.jump:
        if s.climb or app.ticks % 3:
            return False
        for coin in falling(app, s):
            if aim(s, coin, ground):
                s.jump = {"coin": coin, "wait": CROUCH, "vx": 0.0, "vy": 0.0, "y": ground, "ground": ground}
                break
        else:
            return False
    jump = s.jump
    if jump["wait"]:
        jump["wait"] -= 1
        if jump["coin"] in app.coins and abs(jump["coin"].x - s.x) > 2:
            s.facing = 1 if jump["coin"].x > s.x else -1
        s.set_image(poses(app)[s.facing < 0][0])
        s.move(s.x, ground)
        if jump["wait"]:
            return True
        way = jump["coin"] in app.coins and aim(s, jump["coin"], ground)
        if not way:                                          # someone else got it, or it is too late
            stand(app, s)
            return True
        jump["vx"], jump["vy"] = way[0], way[1]
        app.bubbles.puff(lambda x=s.x: (x + random.uniform(-14, 14), ground), 4, size=1, gap=1, limit=16)
    x, jump["y"] = min(max(s.x + jump["vx"], app.left + 30), app.right - 30), jump["y"] - jump["vy"]
    jump["vy"] -= GRAVITY
    s.set_image(poses(app)[s.facing < 0][1 if jump["vy"] > 5 else 2 if jump["vy"] > -5 else 3])
    s.move(x, min(jump["y"], app.bottom - s.size[1] / 2))       # these pictures are taller: not through the floor
    for coin in app.coins[:]:
        if math.hypot(coin.x - s.x, coin.y - jump["y"]) < GRAB:
            x, y = coin.x, coin.y
            app.collect(coin, ring=False)
            app.moment("glimmer", x, y)
    if jump["y"] >= ground:
        stand(app, s)
        app.bubbles.puff(lambda x=s.x: (x + random.uniform(-16, 16), ground), 2, size=1, gap=2, limit=14)
    return True


def stand(app, s):
    """Down on its legs again."""
    s.jump = None
    s.set_image(app.helper_frames(s.look)[s.facing < 0][0])
    s.move(s.x, app.helper_floor(s))
    s.goal = s.x


def jobs(app, s):
    """Where to run: under the coins that come down, to be there in time."""
    return [c.x for c in falling(app, s)]
