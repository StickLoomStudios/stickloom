"""The shared, versioned narration instructions exposed in the authoring contract."""
from .threed.engine.finishing import CUE_MARGIN, SPEECH_SPEEDS
from .voice import FPS, NARRATION_MARGIN

# Measured with the pinned Kokoro assets, Puck (en-us) at 0.92, RC6 2D settings.
EXAMPLES = (
    (3, "The light flickers.", 1.322),
    (5, "Wait. Did that little door just move?", 2.335),
    (10, "Take one slow breath. That little current is carrying us home.", 3.803),
    (15, "We used to leave a lamp in the window. Tonight, the whole harbor is lit, and there is still only one boat I am looking for.", 7.992),
    (20, "When the tide turned, we could hear the old bell again. It rang once, then twice. Mara set down her cup and opened the door.", 8.156),
)
ENGLISH_WORDS_PER_SECOND = 1.8
ENGLISH_PAUSE_RESERVE = .35


def guidance():
    rules = (
        "Write for the ear. Use natural, engaging speech suited to the story, audience, tone and requested language. "
        "Draw on storytelling, humor, suspense or clear explanation when it serves the film. Respect the creator's script and instructions.",
        "Time lines to the relevant visual action. Add information, feeling or perspective instead of repeating what is already visible. "
        "Allow deliberate silence and breaths. In 3D, leave gaps or omit a cue. The current 2D format requires a nonblank scene line, "
        "so leave quiet room around it, and leave Puck off when the whole film is intended to be silent.",
        "Before generating JSON, budget speech and picture together for each scene or cue. Use explicit frame counts when the running "
        "time matters. If a line is long, shorten it in the same voice or redistribute time across scenes during initial creation. "
        "Keep the requested total film length whenever possible. Get permission before changing timing or the user's script during repair.",
        f"For 2D, use scenes[i].line and scenes[i].duration_frames at {FPS} fps. A fixed scene budgets "
        f"max(0, duration_frames / {FPS} - {NARRATION_MARGIN:.2f}) seconds for synthesized speech. "
        f"To fit measured audio it needs at least ceil((audio_seconds + {NARRATION_MARGIN:.2f}) × {FPS}) frames. "
        "Omitting duration_frames lets speech determine narrated scene length.",
        "For 3D with audio.voice set to puck and narration enabled in the chosen profile, use audio.cues[i].text, "
        f"and budget max(0, (end - start + 1) / timeline.fps - {CUE_MARGIN:.2f}) seconds for the trimmed speech. "
        "Plan at normal speed for natural delivery. The local renderer can try these speed settings if needed: "
        + ", ".join(map(str, SPEECH_SPEEDS)) + ". In a montage, use the matching rule for each individual clip.",
        f"For rough English planning, keep to about {ENGLISH_WORDS_PER_SECOND:g} spoken words per second "
        f"after reserving at least {ENGLISH_PAUSE_RESERVE:g} seconds per line for delivery. This starts below the measured rate "
        "for plain conversational lines. Budget extra for pauses, punctuation, names, expanded numbers, acronyms and technical "
        "terms. Use shorter lines when uncertain. The character limit alone never proves audio will fit.",
        "Studio offers local Puck with US English pronunciation. Honor the requested language in the writing. For other languages, "
        "avoid applying the English word rate or promising correct local pronunciation. Even audio that fits may need a listening check.",
        "Use Studio's narration check and actual synthesized audio as the final timing authority. "
        "For narration-only repair, change only the listed text fields. Preserve visuals, animations, durations and unaffected lines.",
    )
    examples = [
        f'{duration}s ({duration * FPS} frames, {duration - NARRATION_MARGIN:.2f}s for speech, measured {measured:.3f}s): “{line}”'
        for duration, line, measured in EXAMPLES
    ]
    return {
        "guidance": rules,
        "examples": examples,
        "example_voice": "Measured 2D examples using the pinned Kokoro Puck voice at 0.92 speed. The remaining time is available for visual beats.",
    }
