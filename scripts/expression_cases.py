# Copyright 2027 PowerCommands
# SPDX-License-Identifier: Apache-2.0
"""Matched POC 02 passages and one-variable diagnostic conditions."""

from dataclasses import dataclass

from commentary_lab.expression import PROFILES, ExpressionProfile, SpeechSegment

VOICES = ("af_heart", "am_michael", "bf_emma", "bm_george")


@dataclass(frozen=True)
class Case:
    """Describe a condition that can be rendered with any selected voice."""

    group: str
    name: str
    label: str
    intended: str
    original: str
    segments: tuple[SpeechSegment, ...]
    profile: ExpressionProfile
    technique: str
    expected: str


def configuration(segments: tuple[SpeechSegment, ...], profile: ExpressionProfile) -> dict:
    """Describe the effective rate, pauses, and input for every synthesis call."""
    return {
        "base_speed": profile.speed,
        "fade_ms": profile.fade_ms,
        "segments": [
            {
                "text": part.text,
                "speed": profile.speed if part.speed is None else part.speed,
                "pause_after_ms": part.pause_after_ms,
            }
            for part in segments
        ],
    }


def _context(
    name: str,
    intended: str,
    parts: tuple[SpeechSegment, ...],
    technique: str,
    expected: str,
) -> Case:
    return Case(
        "profiles", name, name.title(), intended, " ".join(p.text for p in parts),
        parts, PROFILES[name], technique, expected,
    )


PRIMARY = (
    _context(
        "neutral", "Clear, factual presenter introduction",
        (SpeechSegment(
            "Our guest today is Maya Brown. She leads the city archive and will explain "
            "how the new collection was put together."
        ),),
        "Straight declarative sentences at the default rate.",
        "A balanced introduction with an even pace and clear phrasing.",
    ),
    _context(
        "conversational", "Relaxed, approachable introduction",
        (SpeechSegment(
            "Hey, glad you're here. Grab a seat. Have you ever wondered what happens "
            "in this studio before the lights come on? Let's take a look."
        ),),
        "Contractions, informal wording, a question, and a slightly slower rate.",
        "An easy rhythm and an inviting lift on the question.",
    ),
    _context(
        "excited", "Enthusiastic reaction to an unexpected event",
        (SpeechSegment(
            "Wait, the little rover is moving again! Look at that. "
            "We thought it was done, and now it's rolling right up the ramp!"
        ),),
        "Short reaction phrases, exclamations, and a modest rate increase.",
        "Energy and emphasis on the surprise, alongside the quicker pace.",
    ),
    _context(
        "dramatic", "Deliberate announcement with tension",
        (
            SpeechSegment("The room has gone quiet. Three names remain on the list.", pause_after_ms=550),
            SpeechSegment("And the final place goes to the team from the smallest school."),
        ),
        "A two-part reveal at a lower rate, with a timed pause and short join fades.",
        "Anticipation before the announcement and a measured reveal.",
    ),
    _context(
        "urgent", "Immediate reaction to a decisive boxing moment",
        (
            SpeechSegment("Jordan goes down! The count has started!", 1.12, 150),
            SpeechSegment("He's trying to get up.", 1.03, 250),
            SpeechSegment("That's it! The referee waves it off!", 1.08),
        ),
        "Short calls, rate changes, timed gaps, and short join fades.",
        "A sharp first reaction, suspense during the count, and a definite finish.",
    ),
    _context(
        "disappointed", "Restrained reaction to a disappointing outcome",
        (SpeechSegment(
            "Oh, that's a tough result. They came so close, right to the final second. "
            "You could see how much it meant to them."
        ),),
        "Subdued wording, commas, and a modest reduction in rate.",
        "A restrained delivery with space for the result to register.",
    ),
    _context(
        "analytical", "Calm analysis of a performance",
        (SpeechSegment(
            "The first two laps tell us quite a bit. She gained time on the straight, "
            "then gave some of it back in the corners. That explains why the gap stayed so small."
        ),),
        "Structured explanation, contrasting clauses, and a slightly slower rate.",
        "Clear changes in focus and a steady explanatory pace.",
    ),
)

TEXT_BASE = "Wait, listen. The room is quiet. Is that the signal."
NAME_BASE = "Our next guest is Siobhan."
DYNAMIC_PARTS = (
    "Both runners are level as they enter the final bend.",
    "The crowd is on its feet. Here comes Lane.",
    "Lane takes the lead!",
    "That late surge made the difference.",
)
DYNAMIC_TEXT = " ".join(DYNAMIC_PARTS)


def _diagnostic(
    group: str,
    name: str,
    label: str,
    original: str,
    text: str,
    technique: str,
    expected: str,
    speed: float = 1.0,
) -> Case:
    return Case(
        group, name, label, "Matched delivery diagnostic", original, (SpeechSegment(text),),
        ExpressionProfile(speed), technique, expected,
    )


TEXT_CASES = (
    _diagnostic("text-and-rate", "default", "Default", TEXT_BASE, TEXT_BASE,
                "Unedited single call at 1.00×.", "Reference for these text and rate comparisons."),
    _diagnostic("text-and-rate", "no-comma", "Comma removed", TEXT_BASE,
                TEXT_BASE.replace("Wait,", "Wait"), "Remove the comma after Wait.",
                "Less separation between the first two words."),
    _diagnostic("text-and-rate", "ellipsis", "Ellipsis", TEXT_BASE,
                TEXT_BASE.replace("Wait,", "Wait…"), "Replace the comma with an ellipsis.",
                "A longer hesitation after Wait."),
    _diagnostic("text-and-rate", "exclamation", "Exclamation", TEXT_BASE,
                TEXT_BASE.replace("listen.", "listen!"), "Change the first period to an exclamation.",
                "Greater emphasis on listen."),
    _diagnostic("text-and-rate", "question", "Question", TEXT_BASE,
                TEXT_BASE[:-1] + "?", "Change the final period to a question mark.",
                "Question-like intonation in the final phrase."),
    _diagnostic("text-and-rate", "sentence-boundary", "Sentence length", TEXT_BASE,
                TEXT_BASE.replace("quiet. Is", "quiet, is"), "Join the last two sentences with a comma.",
                "A smaller boundary between those phrases. Spoken words are held constant."),
    _diagnostic("text-and-rate", "capitalization", "Capitalization", TEXT_BASE,
                TEXT_BASE.replace("quiet", "QUIET"), "Capitalize QUIET.",
                "Possible stress or phoneme changes on the capitalized word."),
    _diagnostic("text-and-rate", "word-choice", "Word choice", TEXT_BASE,
                TEXT_BASE.replace("quiet", "silent").replace("signal", "cue"),
                "Substitute silent for quiet and cue for signal.",
                "Different stress and rhythm. This comparison changes the spoken words."),
    _diagnostic("text-and-rate", "rate-slow", "Slower rate", TEXT_BASE, TEXT_BASE,
                "Set speech rate to 0.85×.", "A longer take with slower speech.", speed=0.85),
    _diagnostic("text-and-rate", "rate-fast", "Faster rate", TEXT_BASE, TEXT_BASE,
                "Set speech rate to 1.15×.", "A shorter take with faster speech.", speed=1.15),
)

PRONUNCIATION = (
    _diagnostic("pronunciation", "default", "Dictionary pronunciation", NAME_BASE, NAME_BASE,
                "Let Misaki look up Siobhan.", "Reference pronunciation or a missed name."),
    _diagnostic("pronunciation", "override", "Phoneme override", NAME_BASE,
                "Our next guest is [Siobhan](/ʃəvˈɔn/).",
                "Use the documented Misaki phoneme annotation on the name.",
                "The name should be present. Listen for its accuracy and fit with the voice."),
)


def _dynamic(
    name: str,
    label: str,
    technique: str,
    expected: str,
    *,
    pauses: tuple[int, ...] = (0, 0, 0, 0),
    speeds: tuple[float, ...] = (1.0, 1.0, 1.0, 1.0),
    fade_ms: int = 0,
) -> Case:
    parts = (SpeechSegment(DYNAMIC_TEXT),) if name == "single" else tuple(
        SpeechSegment(text, speed, pause)
        for text, speed, pause in zip(DYNAMIC_PARTS, speeds, pauses, strict=True)
    )
    return Case(
        "dynamic-pacing", name, label, "Build, react, pause, and return to analysis",
        DYNAMIC_TEXT, parts, ExpressionProfile(fade_ms=fade_ms), technique, expected,
    )


DYNAMIC = (
    _dynamic("single", "Single call", "Synthesize the whole passage at 1.00×.",
             "Reference for passage-level prosody and timing."),
    _dynamic("segmented", "Segmented at 1.00×", "Four calls with matching text and no inserted silence.",
             "Prosody and boundary timing may change with separate calls."),
    _dynamic("pause-short", "150 ms pause", "Insert 150 ms after the reaction.",
             "A short beat before analysis.", pauses=(0, 0, 150, 0)),
    _dynamic("pause-long", "600 ms pause", "Insert 600 ms after the reaction.",
             "A longer beat before analysis.", pauses=(0, 0, 600, 0)),
    _dynamic("faded", "600 ms pause with fades", "Add 5 ms fades at each join to the 600 ms condition.",
             "Smaller sample jumps at joins, with unchanged duration.", pauses=(0, 0, 600, 0), fade_ms=5),
    _dynamic("vary-rate", "Segment-specific rates", "Change segment rates without adding pauses or fades.",
             "A controlled build and a faster reaction.", speeds=(0.97, 1.04, 1.13, 0.96)),
    _dynamic("combined", "Combined dynamic pacing", "Vary rates, insert 120 ms and 500 ms pauses, and fade joins.",
             "A build into the reaction, a deliberate pause, and a slower analytical finish.",
             pauses=(0, 120, 500, 0), speeds=(0.97, 1.04, 1.13, 0.96), fade_ms=5),
)

DIAGNOSTICS = TEXT_CASES + PRONUNCIATION + DYNAMIC
