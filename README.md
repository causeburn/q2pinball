<p align="center"><img src="docs/logocover.jpg" alt="Q2 Pinball" width="720"></p>

# Q2 Pinball

A pinball game for the **Shanling Q2** running **Q2 Pod**. Level 1: **Inferno**.

## The goal

Score **100,000 points** and the gate at the top of the table opens for **30 seconds**. Get the ball through the gate before it closes to escape the Inferno. Miss it and the gate shuts; you need another 100,000 points to open it again. You have 3 balls.

## Screenshots

| Title | Playing | Gate open |
|---|---|---|
| ![Title screen](docs/screenshots/title.png) | ![Playing](docs/screenshots/playing.png) | ![Gate open](docs/screenshots/gate-open.png) |

| You escaped! | Game over |
|---|---|
| ![Thanks for playing](docs/screenshots/thanks.png) | ![Game over](docs/screenshots/game-over.png) |

## What's on the screen

![Guide to everything on the screen](docs/screenshots/guide.png)

**Left panel**
1. **Score**
2. **Locks**: one light per ball locked in the skull. 3 locks start multiball.
3. **Tilt**: one light per nudge. More than 3 nudges in 10 seconds is a TILT and you lose the ball.
4. **Level** and its name.

**Right panel**

5. **High score**
6. **Gate**: GATE CLOSED, or GATE OPEN with a 30 second countdown.
7. **Bonus multiplier**: the end-of-ball bonus is multiplied by this.
8. **Ball**: the ball you're on, and the balls you have left.

**The table**

9. **The gate**: your way out. Barred until you reach 100,000 points, then open for 30 seconds. Shoot the ball up the middle to get through.
10. **3X cup**: land in it and your next shot scores triple (for 10 seconds).
11. **5X cup**: same, but five times.
12. **SPECIAL pentagram**: worth 750 when lit. Light it by rolling through both top lanes (17).
13. **Snake eye bumper**
14. **Teal eye bumper**
15. **All-seeing pyramid eye bumper**
16. **Skull dome**: hit its face 3 times to drop its jaw, then shoot the ball in to lock it. 3 locks start a 3-ball multiball; during multiball, shots into the skull's face score jackpots. While the gate is open the skull sinks into the floor to clear the path.
17. **Top lanes** on either side of the skull: roll through both to light SPECIAL.
18. **SOUL hole**: collects a soul for your bonus.
19. **Bone ledge** with the inverted cross.
20. **Turning bone kicker**: slowly spins as you play.
21. **EXTRA hole**: gives an extra ball when it's lit (it lights at 60,000 points, then every 100,000).
22. **Bonus lanes**: roll through all 3 to raise the bonus multiplier.
23. **Star bumper**: guards the middle. Hit it 3 times to relight both kickbacks.
24. **Red line bumpers**: light up and kick the ball back towards the flippers.
25. **Outlanes and kickbacks**: a lit kickback fires a ball back into play instead of letting it drain.
26. **Flippers**
27. **Demon head**: decoration only (the ball passes over it). It laughs at you every time you drain.
28. **Plunger**: hold Play/Pause to pull it back, let go to fire.
29. **Chaos star**: crackles with lightning every time you flip.
30. **The ball**

Shots made within 3 seconds of each other build a **combo** (up to x5). A ball save protects you for about 10 seconds after each launch.

## Controls

- **Prev / Next**: left / right flipper
- **Play/Pause**: hold to pull the plunger back, release to fire (longer hold, harder shot). Also starts a game.
- **Centre**: nudge the table. More than 3 nudges in 10 seconds is a TILT.
- **Wheel**: volume (and letters when entering initials)
- **Hold Return** (about a second): quit, on any screen.

## Install

1. Download `q2pinball.zip` and unzip it so the hidden `.q2pinball` folder sits at the root of the SD card.
2. On the Q2, open **Library > Games** and pick **Q2 Pinball**.

High scores are kept in `.q2pinball/userdata/`.

## Build

`build.sh` makes `dist/q2pinball.zip`. It needs python3 (numpy, Pillow), ffmpeg, clang, ld.lld and zip, plus the Q2's own libraries (glibc 2.28 and libasound) unsquashed from a Q2 Pod `update.tar`'s `rootfs.squashfs`. Point `Q2ROOT` at that rootfs:

```sh
Q2ROOT=/path/to/rootfs ./build.sh
```

- `src/game.c`: the game (physics, rules, drawing, sound mixing)
- `src/q2.c`: the Q2 side (framebuffer, buttons, audio, saves)
- `src/host.c`: a PC test harness used during development (not part of the game)
- `tools/`: scripts that draw the table art and screens and pack the assets
- `sounds/`: sound effects and music

Want to make a board or see something changed? Add your comments to the CauseBurn GitHub! More boards coming!
