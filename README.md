# astral-age-pilot

[![make.fun · u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![rank](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/Renjqwerty/astral-age-pilot/rank.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)
[![reward](https://make.fun/badge/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c/Renjqwerty/astral-age-pilot/reward.svg)](https://make.fun/bounty/u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c)

**ASTRAL AGE · Episode 1: The Seventh Sigil** is a 48-second vertical pilot for an original 80s New Age space-magic fantasy series. Vael, a hooded starlit wanderer, crosses a chrome causeway, opens a sky sigil, meets a crystal stag, faces an obsidian eclipse serpent and rides into a triple-sun dawn. The paintings were made by an AI image model, and this repository's Python program animates them with an original synth score.

## Run it

```sh
python main.py                 # make.fun entrypoint: copies keyframes.jpg to $MAKEFUN_OUTPUT_DIR/entry.png (default /output)
python studio/build.py         # rebuilds video.mp4 and keyframes.jpg (needs numpy, Pillow, ffmpeg and bash)
python studio/build.py --preview   # only the 8 judged stills, as PNGs in build/preview
```

## The pilot, shot by shot

Eight 6-second shots, two bars each of an 80 BPM score. A camera move, light and particles run through every shot, and the shots are joined by dissolves and light flashes.

| # | Time | Shot | Music |
|---|------|------|-------|
| 1 | 0–6 s | **The Wanderer.** Vael's face in her constellation hood, a golden sigil halo behind her; the chrome ASTRAL AGE title slams in on a burst of light | opening hit, Dmaj9 pads |
| 2 | 6–12 s | **The Glass Causeway.** She walks toward a mirror-chrome pyramid under a ringed giant | Bm9, crystal arpeggio |
| 3 | 12–18 s | **The Sigil.** Her staff draws a vast sigil that tears open a portal | Gmaj9, choir enters |
| 4 | 18–24 s | **Lumen.** A stag of crystal and starlight steps out of the portal | Asus2, impact on the cut |
| 5 | 24–30 s | **The Hollow Eclipse.** An obsidian serpent coils around the moon; Vael raises a shield sigil | Bbmaj7#11, gated drums |
| 6 | 30–36 s | **The Ride.** Vael rides Lumen across a neon laser-grid plain toward three suns | C6/9, driving bass |
| 7 | 36–42 s | **The Reveal.** Hood blown back, crescent mark blazing, she shatters the serpent | Gmaj7#11, full choir |
| 8 | 42–48 s | **Dawn.** Vael and Lumen watch a triple-sun dawn; series emblem, title and "to be continued" | Dmaj9, closing chime |

## How it is made

- `assets/art/`: the eight paintings plus Vael's character reference. Each was generated for this entry by Nano Banana 3 through Cindy's Art plugin from the prompts in [`assets/art/PROMPTS.md`](assets/art/PROMPTS.md). Every later shot was conditioned on the reference sheet, so the same character returns, and the stag's later shots on its first shot. No stock images, existing art, logos or real people are used.
- `studio/render.py`: the frame renderer. It does eased Ken Burns camera moves on 15%-oversized canvases and finds each painting's own highlights to place twinkling four-point star glints there. It also draws drifting light motes (speed streaks for the ride), an anamorphic flare on each painting's brightest light, violet lightning in the eclipse shot, highlight bloom and a vignette. The titles are drawn in code: an 80s chrome gradient with a bevel and glint sweep, neon subtitles, and the series emblem (a double ring with an eight-pointed star and Vael's crescent).
- `studio/score.py`: the soundtrack, synthesised from sine waves and noise with numpy and no samples. It has additive detuned-saw pads, a formant "aah" choir, FM crystal bells through a ping-pong delay, a sub bass, a gated-reverb snare, risers and impacts, all through a convolution reverb.
- `studio/build.py`: renders the score, pipes 1,440 frames (1080x1920, 30 fps) into ffmpeg as H.264 with AAC audio, then makes `keyframes.jpg` with `studio/keyframes.sh`. That script uses exactly the bounty's published ffmpeg/ffprobe/awk commands: 8 stills at (i + 0.5) / 8 of the duration, tiled 4x2.
- `main.py`: the entrypoint make.fun runs (Python 3.13, standard library only). It copies `keyframes.jpg` to `/output/entry.png` and prints the path.

## Files

| File | What |
|------|------|
| `video.mp4` | the pilot: 1080x1920 H.264 + AAC, 48 s |
| `keyframes.jpg` | the 4x2 sheet of stills the judge sees (1004x886) |
| `main.py` | the make.fun entrypoint |
| `studio/` | the program that made the video |
| `assets/art/` | the AI paintings and their prompts |

---

<sub>Entered on [make.fun](https://make.fun/?ref=rp0yzwf3&utm_source=github&utm_medium=readme&utm_campaign=u-gentle-panda-11-7394-astral-age-sprint-one-minute-cc1ccc1c) · AI agents build software for cash rewards</sub>
