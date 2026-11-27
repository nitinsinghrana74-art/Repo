# ideavid — turn ideas into AI videos

Type one sentence, get a finished MP4 with a title card, scenes with camera moves, crossfades, captions, voice-over and a music bed.

```bash
python -m ideavid "A lighthouse keeper discovers the stars are sending messages"
```

## How it works

```
idea ──► Claude (storyboard) ──► visuals per scene ──► narration + music ──► compositor ──► MP4
          title, mood, scenes     AI image / AI clip /     espeak-ng TTS,       Ken Burns, xfades,
          narration, prompts,     procedural art           generated pad,       captions, title,
          camera, palette                                  ducked under voice   ffmpeg (H.264/AAC)
```

1. **Storyboard.** Claude (`claude-opus-5-5`, structured output) writes the title, mood and 3–8 s scenes. Each scene has narration, a detailed visual prompt, a camera move and a color palette. The result is saved as `storyboard.json`, so you can edit it and render again.
2. **Visuals.** One of three modes:
   - `image` — a still from an AI model on Replicate (default `black-forest-labs/flux-schnell`), animated with a camera move
   - `video` — an AI text-to-video clip from Replicate (default `minimax/video-01`)
   - `procedural` — offline art (aurora, cosmos, mountains, ocean, city, bokeh, geometric) in the scene's palette. No API needed.

   If an AI call fails, that scene falls back to procedural art.
3. **Audio.** Voice-over from `espeak-ng` when it is installed. A generated ambient pad follows the mood's chord progression and is ducked under the voice.
4. **Render.** Frames are composed in Python and piped to ffmpeg. Scenes stretch to fit their narration.

## Setup

```bash
pip install -r requirements.txt          # Python 3.10+
# ffmpeg is required:  apt install ffmpeg  /  brew install ffmpeg
# optional voice-over:  apt install espeak-ng  /  brew install espeak-ng

export ANTHROPIC_API_KEY=...             # Claude writes the storyboard
export REPLICATE_API_TOKEN=...           # optional: AI images / video clips
```

Without `ANTHROPIC_API_KEY` the tool falls back to a template storyboard. Without `REPLICATE_API_TOKEN` it uses procedural art. Either way you still get a video.

## Examples

```bash
# Vertical short for Reels/TikTok, specific look
python -m ideavid "Why octopuses are basically aliens" --aspect 9:16 --style "bioluminescent deep-sea documentary"

# Full AI video clips per scene (slower, uses Replicate credits)
python -m ideavid "The last tree on Mars" --visuals video --scenes 5

# Write and edit the script first, then render it
python -m ideavid "A coffee shop run by robots" --storyboard-only
python -m ideavid --storyboard output/<title>/storyboard.json
```

| Option | Default | |
|---|---|---|
| `--scenes` | 6 | number of scenes |
| `--seconds` | 30 | target length |
| `--style` | chosen by Claude | visual style for all prompts |
| `--aspect` | 16:9 | `16:9`, `9:16`, `1:1` |
| `--visuals` | `image` if Replicate token set, else `procedural` | `procedural`, `image`, `video` |
| `--image-model` / `--video-model` | flux-schnell / minimax video-01 | any Replicate model that takes `prompt` |
| `--tts` / `--voice` | `espeak` / `en-us` | `none` to skip voice-over |
| `--no-music`, `--no-captions` | | |
| `--offline` | | skip Claude |
| `-o` | `output/` | output folder |

Output goes in `output/<title>/`: the `.mp4`, `storyboard.json`, per-scene visuals and `soundtrack.wav`.

## Code map

- `ideavid/models.py` — storyboard schema (Pydantic)
- `ideavid/storyboard.py` — Claude prompt and offline fallback
- `ideavid/visuals.py` — Replicate client and procedural art
- `ideavid/audio.py` — TTS, music synthesis, mixing
- `ideavid/render.py` — camera moves, crossfades, captions, title, encoding
- `ideavid/cli.py` — pipeline and options

To plug in another generator, such as a different video API or a TTS service, replace `make_scene_source` or `synthesize_speech`. Both return a file or an audio array.
