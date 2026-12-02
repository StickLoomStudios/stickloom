"""Allow only bounded, inert story data into the local renderer."""
import json
from typing import Literal

from pydantic import Field, TypeAdapter, ValidationError, model_validator

from . import ORIENTATIONS
from .vector import Animation, Contract, Scene, SceneText, validate_artwork

MAX_BYTES = 2_000_000
MAX_STORY_FRAMES = 3600


class DiagramScene(Scene):
    renderer: Literal['fframes']
    # The production canvas has to carry the complete line at mobile width.
    line: str = Field(min_length=4, max_length=155)


class CanvasArtwork(Contract):
    svg: str = Field(min_length=30)
    animations: list[Animation] = Field(max_length=100)


class FullCanvasScene(SceneText):
    renderer: Literal['fframes']
    line: str = Field(min_length=4, max_length=155)
    artwork: dict[Literal['horizontal', 'vertical'], CanvasArtwork] = Field(min_length=1)

    @model_validator(mode='after')
    def verify_artwork(self):
        for orientation, variant in self.artwork.items():
            try:
                variant.svg = validate_artwork(variant.svg, variant.animations, ORIENTATIONS[orientation])
            except ValueError as error:
                raise ValueError(f'{orientation} artwork: {error}') from error
        return self


class StoryMetadata(Contract):
    format: Literal['stickloom_mixed_v1']
    title: str = Field(min_length=4, max_length=140)
    summary: str = Field(min_length=10, max_length=1000)
    fiction: bool = False
    pacing: Literal['natural'] = 'natural'
    assets: list[dict] = Field(default_factory=list, max_length=0)


class Story(StoryMetadata):
    scenes: list[DiagramScene] = Field(min_length=2, max_length=12)


class FullCanvasStory(StoryMetadata):
    composition: Literal['full_canvas']
    scenes: list[FullCanvasScene] = Field(min_length=2, max_length=12)

    @model_validator(mode='after')
    def verify_formats(self):
        formats = self.scenes[0].artwork.keys()
        if any(scene.artwork.keys() != formats for scene in self.scenes[1:]):
            raise ValueError('Supply the same authored orientations in every full-canvas scene.')
        return self


def unique_members(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def load_story(path, orientation):
    with path.open("rb") as stream:
        raw = stream.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("Choose a UTF-8 story JSON up to 2 MB.")
    try:
        doc = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique_members)
    except (UnicodeError, json.JSONDecodeError, RecursionError) as error:
        raise ValueError("Choose a complete UTF-8 story JSON.") from error
    validator = FullCanvasStory if isinstance(doc, dict) and "composition" in doc else Story
    try:
        story = validator.model_validate(doc)
    except ValidationError as error:
        issues = (".".join(map(str, item["loc"])) + " — " + item["msg"]
                  for item in error.errors(include_url=False, include_context=False, include_input=False)[:4])
        raise ValueError("\n".join(issues)) from None
    if not 12 <= sum(len(scene.line.split()) for scene in story.scenes) <= 220:
        raise ValueError("Use 12–220 spoken words across the complete story.")
    if isinstance(story, FullCanvasStory) and orientation not in story.scenes[0].artwork:
        raise ValueError(f"This story has no authored {orientation} artwork.")
    if sum(scene.duration_frames or 0 for scene in story.scenes) > MAX_STORY_FRAMES:
        raise ValueError("Keep the authored scene durations within two minutes.")
    return story.model_dump(exclude_none=True)


def schema():
    return {"$schema": "https://json-schema.org/draft/2020-12/schema",
            **TypeAdapter(Story | FullCanvasStory).json_schema()}
