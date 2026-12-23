# Third-party notes
- Device layer (framebuffer, input socket, pacing) follows Diamond Bond's Buddy (q2-fidget, MIT), as CauseBurn's Airhead does.
- Links at run time against the Q2's own glibc 2.28 (LGPL-2.1) and alsa-lib (LGPL-2.1) already on the device; none of their code is included in this package.
- Sounds: the game's own effects files supplied by CauseBurn, plus original synthesized effects (tools/sfx.py), including a few notes of O Canada (public domain). Canada's and Cyberpunk's music was supplied by CauseBurn as free to use. Cyberpunk's robot voice was made with espeak-ng (tools/cyber_voice.py); none of its code is included.
- Fonts used at build time: Orbitron and Barlow Condensed (both SIL Open Font License 1.1). Barlow Condensed glyphs are packed into the game for its text.
