"""Storyboard data model shared by the writer (Claude) and the renderer."""

from __future__ import annotations

from typing import List, Literal

from pydantic import BaseModel, Field

Motif = Literal["aurora", "cosmos", "mountains", "ocean", "city", "bokeh", "geometric", "office"]
CameraMove = Literal["zoom_in", "zoom_out", "pan_left", "pan_right", "pan_up", "static"]
Mood = Literal["epic", "calm", "hopeful", "mysterious", "energetic", "melancholic"]


class Scene(BaseModel):
    narration: str = Field(description="Voice-over for this scene, 1-2 short spoken sentences.")
    visual_prompt: str = Field(
        description="Detailed cinematic prompt for an image/video model: subject, setting, "
        "lighting, lens, color grade, style. No text or logos in the frame."
    )
    motif: Motif = Field(description="Closest procedural backdrop, used when no AI model is configured.")
    palette: List[str] = Field(description="3-4 hex colors (#RRGGBB) from dark to bright that fit the scene.")
    camera: CameraMove
    duration_seconds: float = Field(description="Scene length, 3 to 8 seconds.")


class Storyboard(BaseModel):
    title: str = Field(description="Short, punchy video title (max 6 words).")
    logline: str = Field(description="One sentence summary of the video.")
    mood: Mood
    scenes: List[Scene]
