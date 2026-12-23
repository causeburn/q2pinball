<p align="center"><img src="docs/logocover.jpg" alt="Q2 Pinball" width="720"></p>

# Q2 Pinball

A pinball game for the **Shanling Q2** running **Q2 Pod**. Four boards: **Inferno**, **Heaven**, **Canada** and **Cyberpunk**.

## The goal

You're trapped in hell. **Unlock the gate and escape.**

Score **100,000 points** and the gate at the top of the table unlocks for **30 seconds**. Shoot the ball through it before it slams shut and you escape hell. Miss, and it locks again until you score another 100,000. You have 3 balls.

Escape hell and you land in **Heaven**, with your score and balls carried over. Score another 100,000 there and the pearly gate opens for 30 seconds. Through it is **Canada**: another 100,000 pulls the goalie, and you have 30 seconds to score. Then comes **Cyberpunk**, where the way out is a data portal. You can also start on any board from the board select screen.

## Screenshots

| Title | Board select | Game over |
|---|---|---|
| ![Title screen](docs/screenshots/title.png) | ![Board select](docs/screenshots/board-select.png) | ![Game over](docs/screenshots/game-over.png) |

| Inferno | Inferno, gate open | You made it! |
|---|---|---|
| ![Inferno](docs/screenshots/playing.png) | ![Inferno with the gate open](docs/screenshots/gate-open.png) | ![Thanks for playing](docs/screenshots/thanks.png) |

| Canada | Canada, goal! |
|---|---|
| ![Canada](docs/screenshots/canada.png) | ![Canada, a goal in the open net](docs/screenshots/canada-goal.png) |

| Cyberpunk | Cyberpunk, System Overload |
|---|---|
| ![Cyberpunk](docs/screenshots/cyberpunk.png) | ![Cyberpunk during System Overload multiball](docs/screenshots/system-overload.png) |

## How to play

These work the same on every board:

- **Score 100,000 points** to open the gate at the top of the table. You have **30 seconds** to get the ball through it. Miss, and it closes until you score another 100,000.
- **Get through the gate** to move on to the next board, with your score and balls carried over: Inferno, Heaven, Canada, then Cyberpunk. Get out of Cyberpunk and you've beaten the game.
- **You have 3 balls.** Every board has a hole that gives you an extra ball when it's lit.
- **Multiball**: each board has its own way to start it. Everything scores 1.5x until only one ball is left.
- **Combos**: hit one shot right after another for bonus points.
- **Kickbacks**: when lit, they save a ball from draining down the side lanes. Each board has a target that relights them after 3 hits.
- **Don't tilt**: nudge the table more than 3 times in 10 seconds and you lose the ball.

### Inferno

- **The gate**: your way out of hell.
- **Skull**: hit its face 3 times to open its jaw, then shoot the ball in to lock it. 3 locks start multiball. While the gate is open, the skull sinks into the floor to clear your path.
- **3X and 5X cups**: your next shot scores triple or five times.
- **Skull drop target**: knock it down for points. It pops back up a few seconds later.
- **Star**: 3 hits relight the kickbacks.

### Heaven

- **The pearly gate**: at the top of the stairway.
- **Stairway**: a step lights up for every bit closer you get to the gate. Shoot the ball up it for big points, and through the gate when it's open.
- **Seraph**: hit it from below 3 times, then shoot it again to lock the ball. 3 locks start multiball.
- **Stained glass**: knock down all three to raise your bonus multiplier.
- **Sun**: 3 hits relight the kickbacks.
- **Trumpet**: a kick hole on the left. **Dove**: an extra ball when it's lit.
- **Harp**: plays a note where you hit it.

### Canada

- **The net**: this is the gate. Put the ball in for the goal.
- **Pucks**: hit all six to spell CANADA. Lit letters stay lit from ball to ball.
- **The falls**: once CANADA is spelled, one ball in the falls sends three over them for multiball. During multiball the falls are the jackpot.
- **Ice resurfacer**: hit it 3 times in one ball for a hat trick. It leaves the ice while the net is open, and after a hat trick until your next ball.
- **Loonie**: roll through it to set it spinning. 3 times relights the kickbacks.
- **Maple syrup**: a kick hole on the left. **Donut**: an extra ball when it's lit.
- **Beaver**: slaps the ball away with its tail.
- Too many nudges is a PENALTY!

### Cyberpunk

- **The portal**: this is the gate. ACCESS GRANTED if you make it, ACCESS DENIED if you don't.
- **Glass ramp**: shoot it from below for points. It runs over the rest of the table, straight up to the portal.
- **HACK**: hit the four keys under the mainframe. Lit letters stay lit from ball to ball.
- **Mainframe**: once HACK is spelled, one ball in its slot starts System Overload: 3 balls, and the whole screen goes psychedelic until only one is left. During it the slot is the jackpot.
- **Cube**: 3 hits in one ball is an OVERCLOCK for 5,000 points. Every 3 hits relight the kickbacks.
- **Data port**: a kick hole on the left. **Power cell**: an extra ball when it's lit.
- Too many nudges is a SYSTEM CRASH!

## Controls

- **Prev / Next**: left / right flipper
- **Play/Pause**: hold to pull the plunger back, release to fire (longer hold, harder shot). Also starts a game.
- **Board select**: Prev / Next to choose (two boards show at a time, keep going to see the rest), Play or Centre to start, tap Return to go back.
- **Centre**: nudge the table. More than 3 nudges in 10 seconds is a TILT.
- **Tap Return**: pause. The wheel changes the volume on the pause screen. Tap Return or press Play to resume.
- **Wheel**: volume (only while paused), and letters when entering initials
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
