"""Make one offline decision per hand and continuous clip, never per frame."""

from dataclasses import dataclass, field
from hashlib import sha256
from pathlib import Path

import numpy as np

import glove_fist
import glove_turn
import hand_direct
import hand_pose_library as poses
from hand_quality import acceleration, crossings, wrist_angle
from wrist_stabilize import stabilize


@dataclass
class Selection:
    turns: np.ndarray
    fists: list[bool]
    report: dict
    models: dict = field(default_factory=dict)  # (side, frame) -> (cel, cuff) rendered from the 3D hand
    renders: dict = field(default_factory=dict)  # sparse direct color layers, paired with models


def fingerprint(path, hand, elbow, arms, renderer=None):
    """Invalidate manual decisions when the input or producing code changes."""
    digest = sha256(Path(path).read_bytes())
    for arr in (hand, elbow, arms):
        digest.update(np.ascontiguousarray(arr).tobytes())
    for name in ("hand_pose_library", "hand_quality", "hand_select", "hand_direct", "glove_turn",
                 "glove_fist", "glove_pack", "wrist_stabilize"):
        digest.update(Path(__file__).with_name(name + ".py").read_bytes())
    digest.update((renderer.token if renderer else "").encode())
    if renderer and renderer.toon:
        digest.update(Path(__file__).with_name("hand_toon.py").read_bytes())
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


def judge_run(clean, peak, tuned, residual):
    """Render a defective 2D fist from the performer's own joints, if the take can be trusted."""
    reasons = []
    if tuned:
        reasons.append("2d-clip")
    if clean:
        reasons.append("2d-clean")
    if peak > 20:
        reasons.append("motion-outlier")
    if residual is not None and np.median(residual) > hand_direct.MAX_RESIDUAL:
        reasons.append("poor-fit")
    return ("2d", reasons[0]) if reasons else ("model", "3d-replaces-defective-2d")


def evaluate(path, hand, elbow, arms, decisions=None, renderer=None):
    take = poses.take_id(hand)
    if not np.isfinite(hand).all() or not np.isfinite(elbow).all() or np.any(hand[..., 2] <= 0):
        raise ValueError("Invalid hand motion or depth")
    signature = fingerprint(path, hand, elbow, arms, renderer)
    if decisions is not None and decisions["signature"] != signature:
        raise ValueError("Stale hand review: rebuild candidates before approving")
    choices = {} if decisions is None else dict(decisions["choices"])
    report = dict(signature=signature, take=take, frames=len(hand), clips={},
                  credit=renderer.credit if renderer else None)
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
            using = np.zeros(len(hand), bool)  # frames whose 2D mesh is the mapped one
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
                mode = choices.pop(key, automatic)
                if mode not in ("mapped", "original") or (mode == "mapped" and clip.name == "review"):
                    raise ValueError(f"No {mode} candidate for {key}")
                if mode == "mapped":
                    result.turns[clip.span, s] = candidate[clip.span, s]
                    using[clip.span] = True
                    if clip == poses.FIST:
                        result.fists[s] = True
                score = scores[mode == "mapped"]
                # A better renderer cannot recover missing observations. Keep the
                # pinned turn intact and report the unresolved motion for review.
                review = (automatic == "original" or score.get("crossings", 0) > 0
                          or score["peak"] > 20 or score["bend"] > 100)
                report["clips"][key] = dict(
                    first=clip.first, last=clip.last, key=n, name=clip.name, shape=shape,
                    original=scores[0], mapped=scores[1] if clip.name != "review" else None,
                    automatic=automatic, reason=reason, selected=mode, review=review,
                )
            if renderer is None:
                continue
            # Direct pass: follow the final wrist turn, so the 3D hand lines up
            # with the same joints the 2D cels were built from.
            target = (joints - joints[:, :1]).astype(float)
            glove_turn.rotate(target, joints[:, 0], result.turns[:, s])
            target = target[:, 1:, :2]
            peak = np.where(using, signals[1][0], signals[0][0])
            xyz = glove_turn._camera(joints)
            tuned = np.zeros(len(hand), bool)  # frames of the keyed 2D clips (V, elbow, face turn)
            for clip in clips:
                if clip in (poses.REACH, poses.FACE):
                    tuned[clip.span] = True

            def render(span):
                jobs = [((s, n), hand_direct.params(xyz[n], result.turns[n, s], joints[n, 0], s))
                        for n in range(span.start, span.stop)]
                found = renderer.render(jobs, [arms[n, s, 4] for n in range(span.start, span.stop)])
                residual = np.array([hand_direct.reprojection(found[s, n]["joints"], target[n])
                                     for n in range(span.start, span.stop)])
                return found, residual

            for first, last in hand_direct.closure_runs(ratios):
                key = f"3d:{side}:{first}-{last}"
                span = slice(first, last + 1)
                samples = np.unique(np.linspace(first, last, 5).astype(int))
                counts = [crossings(glove_turn._camera(
                    (mapped if using[i] else raw)[i] + joints[i, 0]), body) for i in samples]
                clean = bool(np.median(counts) < hand_direct.MIN_CROSSINGS)
                locked = bool(tuned[span].any())
                worst = float(peak[span].max())
                forced = choices.get(key) == "model"
                found = residual = None
                if forced or not (clean or locked or worst > 20):
                    found, residual = render(span)
                automatic, reason = judge_run(clean, worst, locked, residual)
                mode = choices.pop(key, automatic)
                if mode not in ("model", "2d"):
                    raise ValueError(f"No {mode} candidate for {key}")
                if mode == "model":
                    if found is None:
                        found, residual = render(span)
                    for n in range(first, last + 1):
                        result.models[s, n] = (found[s, n]["cel"], found[s, n]["cuff"])
                entry = dict(
                    first=first, last=last, name="model-run", shape="fist",
                    crossings=float(np.median(counts)), peak=round(worst, 3),
                    automatic=automatic, reason=reason, selected=mode, review=False)
                if residual is not None:
                    entry["residual"] = dict(median=round(float(np.median(residual)), 4),
                                             p90=round(float(np.percentile(residual, 90)), 4),
                                             max=round(float(residual.max()), 4))
                    entry["overlaps"] = int(np.median([found[s, n]["collisions"]
                                                       for n in range(first, last + 1)]))
                entry["review"] = mode == "2d" and reason == "poor-fit"
                report["clips"][key] = entry
    if known and renderer and renderer.toon:
        import hand_toon

        hand_toon.apply(result, renderer, hand, arms, choices, path)
    if choices:
        raise ValueError(f"Unknown hand clips: {sorted(choices)}")
    return result
