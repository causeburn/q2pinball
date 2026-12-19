# Third-party notes
- Device layer (framebuffer, input socket, pacing) follows Diamond Bond's Buddy (q2-fidget, MIT), as CauseBurn's Airhead does.
- Links at run time against the Q2's own glibc 2.28 (LGPL-2.1) and alsa-lib (LGPL-2.1) already on the device; none of their code is included in this package.
- Sounds: the game's own effects files supplied by CauseBurn, plus original synthesized effects (tools/sfx.py).
- Fonts used to draw the logo at build time: Orbitron (SIL Open Font License 1.1).
