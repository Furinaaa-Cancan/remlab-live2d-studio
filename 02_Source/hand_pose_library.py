"""Palm-space references, not rendered sprites or anatomical limits."""

from dataclasses import dataclass
from hashlib import sha256

import numpy as np


# The artist's wrist deltas are specific to this performance. A different
# 635-frame sequence must not inherit them just because its length matches.
TRACKMAKER = "6286be829a1e049fece37797e0977298b45f19cb82e338f99aa2d66361001b7b"


def take_id(hand):
    return sha256(np.asarray(hand, dtype="<f4").tobytes()).hexdigest()


@dataclass(frozen=True)
class Clip:
    name: str
    first: int
    last: int
    key: int
    sides: str = "RL"

    @property
    def span(self):
        return slice(self.first, self.last + 1)


# Full moving intervals, bounded by unchanged frames. Never split the V
# from the elbow or independently retime fingers in the face turn.
REACH = Clip("v-elbow", 119, 163, 153)
FACE = Clip("face", 316, 324, 319, "R")
FIST = Clip("fist", 410, 426, 419)
CLIPS = (REACH, FACE, FIST)

# Thumb to pinky, proximal to distal. X toward index, Y up the palm.
# These are directions, never replacements for the performer's bone lengths.
FIST_DIRECTIONS = np.array([
    [(3, 18, -22), (-10, 10, -18), (-23, 4, 0)],
    [(1, 12, -25), (0, -21, -8), (-2, -10, 17)],
    [(1, 8, -30), (2, -23, -10), (2, -14, 17)],
    [(1, 6, -30), (3, -22, -8), (1, -10, 19)],
    [(0, 5, -24), (3, -16, -4), (5, -10, 14)],
], float)


def extension(xyz):
    """Scale-free chord/arc ratios of the four long fingers, per frame."""
    digits = xyz[..., 5:, :].reshape(*xyz.shape[:-2], 4, 4, 3)
    span = np.linalg.norm(digits[..., -1, :] - digits[..., 0, :], axis=-1)
    lengths = np.linalg.norm(np.diff(digits, axis=-2), axis=-1).sum(-1)
    return span / np.maximum(lengths, 1e-12)


# Broad shape descriptors for triage only. In particular, do not look for
# open finger webs in a closed hand simply because a gap would be visible.
REFERENCES = {
    "open": (1, 1, 1, 1),
    "point": (1, .61, .61, .61),
    "v": (1, 1, .61, .61),
    "fist": (.56, .66, .65, .66),
}


def classify(ratios):
    errors = {k: np.linalg.norm(ratios - v) for k, v in REFERENCES.items()}
    best = min(errors, key=errors.get)
    return best if errors[best] < .32 else "other"
