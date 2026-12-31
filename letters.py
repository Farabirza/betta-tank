"""The letters that drift by in bottles: a story in six parts, messages, riddles, treasure maps and hidden tips.
Rules only; parchment.py shows them.

Every bottle has something attached, which is yours the moment you open it.  A riddle or a map pays once more if you
solve it; game.letters remembers which you have read and how many tries each still has.  The tips are written from the
game's own numbers, so they stay true.
"""
import contest
import legacy

RIDDLE, MAP = 30, 60                    # coins for solving one
TRIES = {"riddle": 1, "map": 3}
KINDS = {"story": "The lamp keeper's diary", "message": "Messages", "riddle": "Riddles", "map": "Treasure maps", "tip": "Whispers"}
# what else is attached than coins, unless the letter says so itself: a treat, or one piece of stamina food
FOOD_ODDS, SNACK_ODDS, PIECES = .22, .08, 2

# where things are on the map (sprites/letters/map.png), as parts of its width and height, and how near counts
SHAPE = 610 / 440                       # of the map: how much higher than wide
SPOTS = {"south": ((.655, .825, .085),), "north": ((.38, .172, .075),), "ship": ((.24, .445, .13),), "serpent": ((.30, .735, .16),),
         "coral": ((.20, .885, .11), (.48, .865, .10)), "winds": ((.77, .215, .145),)}


def letter(kind, title, text, sign="", **more):
    return {"kind": kind, "title": title, "text": text, "sign": sign, **more}


def riddle(title, text, options, right, told):
    return letter("riddle", title, text, options=options, right=right, told=told)


def chart(title, text, spot, told, sign=""):
    return letter("map", title, text, sign, spot=spot, told=told)


TIPS = ("tip_fire", "tip_rest", "tip_algae", "tip_diamond", "tip_elder", "tip_champion", "tip_shy", "tip_greedy")


def tips():
    """Whispers about what the game does not tell you elsewhere."""
    import game as g                    # it builds on this module
    bad = contest.train_risk(0, 0)
    return {
        "tip_fire": letter("tip", "About fire shrimp", f"A fish that has eaten one is {contest.luck_of(Fiery)} times as likely to have a breakthrough. "
                           "And if you enter it in a contest while it still burns inside... watch closely.", gift=("fireshrimp", 2)),
        "tip_rest": letter("tip", "About bad days", "Look at a fish before you train it. When it is in poor condition and gloomy, "
                           f"{round(100 * bad)} sessions in 100 go wrong, and then it falls ill as well. When it is great and cheerful, none do."),
        "tip_algae": letter("tip", "About green corners", "Three patches of algae, and fish fall ill twice as often, and are in worse form too. "
                            "Click the green away. A collector that has learnt to harvest helps, if you have one."),
        "tip_diamond": letter("tip", "About diamonds", f"Only a grown fish drops one, and only after it has found more than {g.DIAMOND_AFTER} coins in its life. "
                              "So think twice before you sell an old friend."),
        "tip_elder": letter("tip", "About old fish", f"From its {legacy.ELDER_AT}th day as an adult a fish is an elder. While one swims in the tank, "
                            "all the younger ones learn more from good training."),
        "tip_champion": letter("tip", "About blood", "Let a champion go back to nature and its children still carry something of it: "
                               "they learn more of what it was best at."),
        "tip_shy": letter("tip", "About shy fish", "A shy one hides from your cursor. But win its heart, and it brings you presents twice as often as anybody else.",
                          gift=("waxworm", 2)),
        "tip_greedy": letter("tip", "About greedy fish", f"Every {g.PERKS.get('Greedy', {}).get('bonus_meal', 4)}th pellet counts twice for a greedy one. It grows up before the others have finished chewing."),
    }


class Fiery:
    """Any fish that has just eaten a fire shrimp."""
    buffs = {"fireshrimp": 1}


LETTERS = {
    "story_1": letter("story", "The lamp keeper's diary, 1", "I keep the lamp on Betta Rock. Tonight a little fish the colour of old copper came up to look at the light. "
                      "I told it about the weather. It seemed interested. Nobody else out here is.", drawing="lighthouse"),
    "story_2": letter("story", "The lamp keeper's diary, 2", "The copper fish comes every evening now. It flares at its reflection, and then at me. "
                      "I have named it Captain, because it plainly thinks it is in charge.", drawing="betta"),
    "story_3": letter("story", "The lamp keeper's diary, 3", "A storm. The lamp went out at two. In the black water below I saw one small spark of gold "
                      "going round and round the rocks. A ship steered by it, and lived.", drawing="lighthouse"),
    "story_4": letter("story", "The lamp keeper's diary, 4", "The ship's cook rowed over to thank me for the light. I said it was not me. He laughed. "
                      "Then he looked down into the water, stopped laughing, and took off his hat.", drawing="compass"),
    "story_5": letter("story", "The lamp keeper's diary, 5", "Captain is old now, and sleeps under the leaf I planted. In the mornings I read to it. "
                      "It likes stories about herons, as long as the heron loses.", drawing="betta"),
    "story_6": letter("story", "The lamp keeper's diary, 6", "The leaf was empty this morning. Far out, a spark of gold was heading for the rice fields. "
                      "I lit the lamp in broad daylight, so it would know the way back.\n\nWhoever finds this: leave a light on.", drawing="lighthouse"),
    "msg_neighbour": letter("message", "To the tank next door", "Your fish waved at mine. Mine has been unbearable ever since. "
                            "I enclose something for yours. Please ask it to wave again. It would mean a lot.", "a neighbour", gift=("daphnia", 2)),
    "msg_postage": letter("message", "Dear finder", "I threw this bottle in to see how far it would get. If you are reading this, please throw it back a bit further.\n\n"
                          "P.S. The coins are for postage.", "a curious person"),
    "msg_crab": letter("message", "NOTICE", "The coins on the floor are mine. All of them. I have counted them. If you see a snail with my coins, "
                       "hold it until I get there. It will not get far.", "the crab from the rice fields"),
    "msg_list": letter("message", "Shopping list", "- algae wafers\n- a net (the last one has a hole)\n- a bigger net\n- something nice for the snail, to say sorry about the net",
                       gift=("wafer", 1)),
    "msg_child": letter("message", "Hello fish!!", "I am six and I can hold my breath for eleven. How long can you? My brother says you can't read "
                        "but I think you are just being quiet.", "me", drawing="betta"),
    "msg_snail": letter("message", "LOST", "One snail. Brown, friendly, good listener. Last seen on Tuesday, leaving for the castle at full speed. "
                        "Should arrive on Friday.", "its worried family"),
    "msg_love": letter("message", "My dearest", "I built you a nest of four hundred bubbles. You said it was nice. I have now built four hundred more. "
                       "Please come and look before they pop.", "you know who (third leaf from the left)"),
    "msg_world": letter("message", "Twice round the world", "This bottle has seen both oceans, nine harbours and one very confused whale. "
                        "It says that the food is best here.", "the bottle", drawing="compass"),
    "riddle_river": riddle("A riddle", "I have a mouth, but I never eat. I have a bed, but I never sleep. I run all day and never get tired.\n\nWho am I?",
                           ("A snail", "A river", "An oyster"), 1, "A river it is."),
    "riddle_steps": riddle("A riddle from the beach", "The more of them you take, the more of them you leave behind.\n\nWhat are they?",
                           ("Footsteps", "Coins", "Bubbles"), 0, "Footsteps. Look behind you."),
    "riddle_sponge": riddle("A riddle from the reef", "I am full of holes from top to bottom, and still I hold water.\n\nWhat am I?",
                            ("A net", "A broken shell", "A sponge"), 2, "A sponge, of course."),
    "riddle_nests": riddle("Homework", "Three bettas build three bubble nests in three days.\n\nHow many nests does one betta build in nine days?",
                           ("One", "Three", "Nine"), 1, "One betta needs three days for a nest: three nests."),
    "riddle_snail": riddle("The snail and the wall", "A snail climbs a wall of ten bricks. Every day it goes up three, and every night it slides back two.\n\n"
                           "On which day does it reach the top?", ("Day 8", "Day 9", "Day 10"), 0, "On day 8 it is at the top before night falls."),
    "riddle_krill": riddle("Supper for the family", "Two mothers and two daughters share three krill, and each of them gets a whole one.\n\nHow?",
                           ("One was not hungry", "They had four", "They are only three"), 2, "A grandmother, a mother and a daughter."),
    "riddle_fire": riddle("A warm riddle", "Feed me and I grow. Give me a drink and I die.\n\nWhat am I?", ("A pufferfish", "A water lily", "A fire"), 2, "A fire. Keep it out of the tank."),
    "riddle_towel": riddle("A wet riddle", "The more it dries, the wetter it gets.\n\nWhat is it?", ("A towel", "The sea", "A frog"), 0, "A towel. The frog is offended."),
    "map_south": chart("X marks the spot", "Follow the red dashes all the way to the south. There are two crosses on this map. The big one is the honest one.",
                       "south", "Clunk! A chest, right under the big cross.", "Old Barnacle"),
    "map_north": chart("Nobody looks up", "Everybody digs at the big red cross. Let them. Mine is the small one, where the trail begins below the mountains.",
                       "north", "Under the small cross, just as it says.", "someone who is not a fool"),
    "map_ship": chart("Not on land", "The crosses are for people with spades. Our gold never left the ship.",
                      "ship", "It was on board all the time.", "the ship's cook"),
    "map_serpent": chart("Do not wake her", "She has slept on it for a hundred years. She has scales, and a temper, and no idea what a coin is worth.",
                         "serpent", "You tiptoe away with it. She snores.", "a man who ran"),
    "map_coral": chart("The stony antlers", "It lies among antlers that never grew on a deer, down where the map ends.", "coral", "Deep in the coral something glitters!"),
    "map_winds": chart("Where all winds meet", "North, south, east and west live in one house. Knock in the middle.", "winds", "The compass opens like a little door.", "the navigator"),
}


def every():
    """{key: letter}, all there are."""
    return {**LETTERS, **tips()}


def next_key(game):
    """The one in the next bottle: one you have not read, the diary in its order.  When you have read them all, an old one."""
    known = every()
    fresh = [k for k in known if k not in game.letters]
    diary = [k for k in fresh if known[k]["kind"] == "story"]
    fresh = [k for k in fresh if k not in diary[1:]]
    if fresh:
        return game.rng.choice(fresh)
    return game.rng.choice([k for k, one in known.items() if one["kind"] not in TRIES])


def attach(game, one, coins, treats, snacks):
    """(coins, food or None, pieces) that come with it."""
    if one.get("gift"):
        return 0, *one["gift"]
    roll = game.rng.random()
    if roll < SNACK_ODDS:
        return 0, snacks[0], 1
    if roll < SNACK_ODDS + FOOD_ODDS:
        return 0, game.rng.choice(treats), PIECES
    return game.rng.randint(*coins), None, 0


def tries(game, key):
    """How often you can still answer or dig: 0 when it is settled, or when it asks nothing."""
    return game.letters.get(key, 0)


def settle(game, key, right):
    """(what came of it, coins): "right", "wrong" for good, or "again"."""
    kind = every()[key]["kind"]
    if right:
        game.letters[key] = 0
        prize = {"riddle": RIDDLE, "map": MAP}[kind]
        game.coins += prize
        return "right", prize
    game.letters[key] -= 1
    return ("again" if game.letters[key] else "wrong"), 0


def answer(game, key, n):
    """Pick an answer to a riddle.  None if it can't be answered (any more)."""
    one = every().get(key)
    if game.sandbox or not one or one["kind"] != "riddle" or not tries(game, key):
        return None
    return settle(game, key, n == one["right"])


def dig(game, key, x, y):
    """Dig on the map, at these parts of its width and height."""
    one = every().get(key)
    if game.sandbox or not one or one["kind"] != "map" or not tries(game, key):
        return None
    return settle(game, key, any((x - a) ** 2 + ((y - b) * SHAPE) ** 2 <= near ** 2 for a, b, near in SPOTS[one["spot"]]))


def read(data):
    """From the save: which you have read, and the tries left.  Anything odd is dropped."""
    known, out = {**{k: one["kind"] for k, one in LETTERS.items()}, **dict.fromkeys(TIPS, "tip")}, {}      # not the texts: a save must always load
    for key, left in (data.items() if isinstance(data, dict) else ()):
        if key in known and type(left) is int:
            out[key] = min(max(left, 0), TRIES.get(known[key], 0))
    return out
