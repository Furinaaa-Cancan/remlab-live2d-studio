"""Make one offline decision per hand and continuous clip, never per frame."""

from dataclasses import dataclass, field
from hashlib import sha256
from io import BytesIO
from pathlib import Path

import numpy as np

import glove_fist
import glove_turn
import hand_pose_library as poses
from hand_quality import acceleration, crossings, wrist_angle
from wrist_stabilize import stabilize


@dataclass
class Selection:
    turns: np.ndarray
    fists: list[bool]
    report: dict
    rendered: dict = field(default_factory=dict)


def fingerprint(path, hand, elbow, arms):
    """Invalidate manual decisions when the input or producing code changes."""
    digest = sha256(Path(path).read_bytes())
    for arr in (hand, elbow, arms):
        digest.update(np.ascontiguousarray(arr).tobytes())
    for name in ("hand_pose_library", "hand_quality", "hand_select", "glove_turn",
                 "glove_fist", "glove_pack", "wrist_stabilize", "glove_render"):
        digest.update(Path(__file__).with_name(name + ".py").read_bytes())
    return digest.hexdigest()


def motion_flags(peak, bend, covered):
    """Group suspicious samples separated by <=2 quiet frames. Not proof of error."""
    flags = (peak > 20) | (bend > 100)
    indices = np.flatnonzero(flags & ~covered)
    if not indices.size:
        return
    cuts = np.flatnonzero((np.diff(indices) > 3) |
                          (np.diff(np.cumsum(covered)[indices]) != 0))
    for group in np.split(indices, cuts + 1):
        severity = np.maximum(peak[group] / 20, bend[group] / 100)
        yield poses.Clip("review", int(group[0]), int(group[-1]),
                         int(group[np.argmax(severity)]))


def recommend(clip, shape, before, after):
    """Quality gates calibrated for this take, not universal anatomical bounds."""
    if after["peak"] > max(7, before["peak"] * 1.1):
        return "original", "motion-regression"
    if clip == poses.REACH:
        ok = after["bend"] < before["bend"] - 10
        return ("mapped", "wrist") if ok else ("original", "wrist-regression")
    if clip == poses.FACE:
        ok = after["peak"] < .65 * before["peak"]
        return ("mapped", "turn") if ok else ("original", "turn-regression")
    if clip == poses.FIST and shape == "fist" and after["crossings"] < before["crossings"] / 2:
        return "mapped", "fewer-crossings"
    return "original", "unresolved"


def cache_token(signature, key, data):
    return "blender:" + sha256(signature.encode() + key.encode() + data).hexdigest()


def read_cache(folder, signature, key, token, clip):
    from hand_quality import paths

    if folder is None:
        raise ValueError("Blender choice requires a review folder")
    data = (folder / f"{key.replace(':', '-')}.npz").read_bytes()
    if token != cache_token(signature, key, data):
        raise ValueError(f"Unreviewed or stale Blender data for {key}")
    with np.load(BytesIO(data), allow_pickle=False) as cache:
        frames = {}
        for n in range(clip.first, clip.last + 1):
            cel = cache[str(n)]
            if cel.dtype != "<i2" or cel.ndim != 1 or not list(paths(cel))[0]:
                raise ValueError(f"Invalid Blender paths for {key}")
            frames[n] = cel
        return frames


def evaluate(path, hand, elbow, arms, decisions=None, folder=None):
    take = poses.take_id(hand)
    if not np.isfinite(hand).all() or not np.isfinite(elbow).all() or np.any(hand[..., 2] <= 0):
        raise ValueError("Invalid hand motion or depth")
    signature = fingerprint(path, hand, elbow, arms)
    if decisions is not None and decisions["signature"] != signature:
        raise ValueError("Stale hand review: rebuild candidates before approving")
    choices = {} if decisions is None else dict(decisions["choices"])
    report = dict(signature=signature, take=take, frames=len(hand), clips={})
    identity = np.tile(np.eye(3), (len(hand), 2, 1, 1))
    known = take == poses.TRACKMAKER and hand.shape == (635, 2, 21, 3)
    candidate = glove_turn.correction(hand) if known else identity
    result = Selection(identity.copy(), [False, False], report)
    with np.load(path) as g:
        verts, wrists = g["verts"], g["wrist"]
        if not np.array_equal(wrists, hand[:, :, 0]):
            raise ValueError("Glove and joint tracks disagree at the wrist")
        for s, weld in enumerate(g["weld"]):
            side = "RL"[s]
            joints = hand[:, s]
            ids = np.unique(weld, return_index=True)[1]
            faces = weld[g["tri"][s]]
            body = faces[g["kind"][s] == 0]
            raw = verts[:, s, ids] - joints[:, :1]
            stabilize(raw, g["axis"][s, ids])
            mapped = raw.copy()
            if known:
                glove_fist.articulate(mapped, joints, faces, s)
                glove_turn.rotate(mapped, joints[:, 0], candidate[:, s])
            ratios = poses.extension(glove_turn._camera(joints))
            signals = []
            for mesh, turns in ((raw, identity), (mapped, candidate)):
                # Include both joins; RMS uses the original vertex multiplicities.
                peak = np.pad(acceleration(mesh[:, weld]), 1)
                angles = wrist_angle(joints, elbow[:, s], turns[:, s])
                signals.append((peak, angles))
            covered = np.zeros(len(hand), bool)
            clips = [c for c in poses.CLIPS if known and side in c.sides]
            for clip in clips:
                covered[clip.span] = True
            clips.extend(motion_flags(*signals[0], covered))
            for clip in clips:
                key = f"{side}:{clip.first}-{clip.last}"
                n = clip.key
                shape = poses.classify(ratios[n])
                window = slice(max(0, clip.first - 1), clip.last + 2)
                scores = []
                for (peak, angles), mesh in zip(signals, (raw, mapped)):
                    score = dict(peak=round(float(peak[window].max()), 3),
                                 bend=round(float(angles[n]), 2))
                    if clip == poses.FIST:
                        xyz = glove_turn._camera(mesh[n] + joints[n, 0])
                        score["crossings"] = crossings(xyz, body)
                    scores.append(score)
                automatic, reason = recommend(clip, shape, *scores)
                if clip.name == "review":
                    reason = "motion-outlier"
                choice = choices.pop(key, automatic)
                # Only mapped contacts with unresolved crossings are sent to
                # Cycles. A different rasterizer cannot repair motion outliers.
                eligible = automatic == "mapped" and scores[1].get("crossings", 0) > 0
                mode = choice
                if eligible and choice.startswith("blender:"):
                    frames = read_cache(folder, signature, key, choice, clip)
                    result.rendered.update({(s, i): cel for i, cel in frames.items()})
                    mode = "mapped"
                if mode not in ("mapped", "original") or (mode == "mapped" and clip.name == "review"):
                    raise ValueError(f"No {mode} candidate for {key}")
                if mode == "mapped":
                    result.turns[clip.span, s] = candidate[clip.span, s]
                    if clip == poses.FIST:
                        result.fists[s] = True
                score = scores[mode == "mapped"]
                # Rendering cannot recover missing observations. Keep the pinned
                # turn intact and report the unresolved motion for human review.
                review = (automatic == "original" or score.get("crossings", 0) > 0
                          or score["peak"] > 20 or score["bend"] > 100)
                report["clips"][key] = dict(
                    first=clip.first, last=clip.last, key=n, name=clip.name, shape=shape,
                    original=scores[0], mapped=scores[1] if clip.name != "review" else None,
                    automatic=automatic, reason=reason, selected=choice, review=review,
                    render_candidate=eligible,
                )
    if choices:
        raise ValueError(f"Unknown hand clips: {sorted(choices)}")
    return result
