"""Blender-side worker: pose a rigged hand from per-frame bone directions and render data passes.

Run only as `python hand_direct_worker.py MODEL.blend JOBS.json OUTDIR` in an environment
with bpy 4.5. Never imported by the player build.
Expected scene: armature "Armature", mesh "hand_mesh", bones fingerNjointM.
The armature axes and bind pose follow the LibHand model (CC BY 3.0).

Each job carries the finger directions (thumb first, three bones each, in the model's
palm axes), the camera alignment, the wrist position in camera space, the principal-point
shift and the focal length. Nothing is interpolated or smoothed here.
"""

import json
from pathlib import Path
import sys

import bpy
import numpy as np
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

SIZE = 1920
MARGIN = 16


def load(model):
    bpy.context.preferences.filepaths.use_scripts_auto_execute = False
    bpy.ops.wm.open_mainfile(filepath=str(model), load_ui=False, use_scripts=False)
    scene = bpy.context.scene
    rig, hand = scene.objects["Armature"], scene.objects["hand_mesh"]
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 4
    scene.cycles.use_denoising = False
    scene.cycles.max_bounces = 0
    scene.render.film_transparent = True
    scene.render.use_compositing = False
    scene.render.use_sequencer = False
    scene.render.resolution_percentage = 100
    scene.render.resolution_x = scene.render.resolution_y = SIZE
    scene.render.image_settings.file_format = "OPEN_EXR"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.image_settings.color_depth = "32"
    scene.use_nodes = False
    camera = bpy.data.objects.new("Direct camera", bpy.data.cameras.new("Camera"))
    scene.collection.objects.link(camera)
    scene.camera = camera
    camera.data.sensor_width = 36
    hand.data.materials.clear()
    mat = bpy.data.materials.new("Passes")
    hand.data.materials.append(mat)
    mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    nodes.clear()
    combine = nodes.new("ShaderNodeCombineXYZ")
    links.new(nodes.new("ShaderNodeCameraData").outputs["View Z Depth"], combine.inputs[0])
    dot = nodes.new("ShaderNodeVectorMath")
    dot.operation = "DOT_PRODUCT"
    links.new(nodes.new("ShaderNodeNewGeometry").outputs["Normal"], dot.inputs[0])
    links.new(dot.outputs["Value"], combine.inputs[1])
    # Bind-space coordinates: the gold band, and the proximal wrist for the cuff clip.
    co = np.array([v.co[:] for v in hand.data.vertices])
    for name, value in (("Chevron", co[:, 0] - .46 * np.abs(co[:, 1] + .04)), ("BindX", co[:, 0])):
        attr = hand.data.attributes.new(name, "FLOAT", "POINT")
        attr.data.foreach_set("value", value.astype("f"))
    stripe = nodes.new("ShaderNodeAttribute")
    stripe.attribute_name = "Chevron"
    links.new(stripe.outputs["Fac"], combine.inputs[2])
    bind = nodes.new("ShaderNodeAttribute")
    bind.attribute_name = "BindX"
    emission = nodes.new("ShaderNodeEmission")
    links.new(combine.outputs[0], emission.inputs[0])
    links.new(emission.outputs[0], nodes.new("ShaderNodeOutputMaterial").inputs["Surface"])
    return scene, rig, hand, camera, links, emission, combine, bind, dot


def point(bones, i, j, direction):
    b = bones[f"finger{i}joint{j}"]
    b.matrix_basis = Matrix.Identity(4)
    bpy.context.view_layer.update()
    q = b.matrix.to_quaternion()
    b.rotation_mode = "QUATERNION"
    b.rotation_quaternion = q.inverted() @ b.vector.rotation_difference(direction.normalized()) @ q
    bpy.context.view_layer.update()
    assert b.vector.normalized().dot(direction.normalized()) > .999


def grab(path):
    image = bpy.data.images.load(str(path))
    try:
        pixels = np.empty(SIZE * SIZE * 4, np.float32)
        image.pixels.foreach_get(pixels)
    finally:
        bpy.data.images.remove(image)
    return np.flipud(pixels.reshape(SIZE, SIZE, 4))


def collisions(hand):
    graph = bpy.context.evaluated_depsgraph_get()
    tree = BVHTree.FromObject(hand, graph)
    mesh = hand.data
    total = 0
    for i, j in tree.overlap(tree):
        if i < j and set(mesh.polygons[i].vertices).isdisjoint(mesh.polygons[j].vertices):
            total += 1
    return total


def main(model, jobs, out):
    scene, rig, hand, camera, links, emission, combine, bind, dot = load(model)
    bones = rig.pose.bones
    pivot = Vector((1.53, 0, -.07)) + rig.matrix_world.translation
    for job in jobs:
        for i, directions in enumerate(job["guide"]):
            for j, direction in enumerate(directions, 1):
                point(bones, 5 - i, j, Vector(direction))
                if i == 0 and j == 1 and job.get("opposition"):
                    # Roll the thumb about its own shaft before posing the next joint.
                    b = bones["finger5joint1"]
                    roll = Matrix.Rotation(job["opposition"], 3, "Y").to_quaternion()
                    b.rotation_quaternion = b.rotation_quaternion @ roll
        align = Matrix(job["align"])
        camera.location = pivot - align.transposed() @ Vector(job["wrist"])
        camera.rotation_euler = align.transposed().to_euler()
        camera.data.lens = job["focal"] * 36 / 640
        camera.data.shift_x, camera.data.shift_y = np.array(job["shift"]) / 640
        dot.inputs[1].default_value = Vector(job["light"])
        bpy.context.view_layer.update()
        flip = job["side"] == 0

        def project(p):
            x, y = np.array(world_to_camera_view(scene, camera, p)[:2]) * [SIZE, -SIZE] + [0, SIZE]
            return np.array([SIZE - x if flip else x, y])

        joints = np.array([[project(rig.matrix_world @ bones[f"finger{i}joint{j}"].head if j == 1 else
                                    rig.matrix_world @ bones[f"finger{i}joint{j - 1}"].tail)
                            for j in range(1, 4)] +
                           [project(rig.matrix_world @ bones[f"finger{i}joint3"].tail)]
                           for i in range(1, 6)])
        scene.cycles.samples = 4
        links.new(combine.outputs[0], emission.inputs[0])
        scene.render.filepath = str(out / "beauty.exr")
        bpy.ops.render.render(write_still=True)
        beauty = grab(out / "beauty.exr")
        scene.cycles.samples = 2
        links.new(bind.outputs["Fac"], emission.inputs[0])
        scene.render.filepath = str(out / "bind.exr")
        bpy.ops.render.render(write_still=True)
        wrist = grab(out / "bind.exr")
        if flip:
            beauty, wrist = beauty[:, ::-1], wrist[:, ::-1]
        ys, xs = np.nonzero(beauty[..., 3] > .001)
        if not len(xs):
            # Refuse this pose alone; the parent treats an edge-flagged job as not renderable.
            np.savez_compressed(out / f"{job['key']}.npz", edge=np.array([True]))
            continue
        x0, x1 = max(xs.min() - MARGIN, 0), min(xs.max() + MARGIN + 1, SIZE)
        y0, y1 = max(ys.min() - MARGIN, 0), min(ys.max() + MARGIN + 1, SIZE)
        np.savez_compressed(
            out / f"{job['key']}.npz",
            beauty=np.ascontiguousarray(beauty[y0:y1, x0:x1]),
            bind=np.ascontiguousarray(wrist[y0:y1, x0:x1, 0]),
            alpha=np.ascontiguousarray(wrist[y0:y1, x0:x1, 3]),
            offset=np.array([x0, y0]),
            edge=np.array([xs.min() == 0 or ys.min() == 0 or xs.max() == SIZE - 1 or ys.max() == SIZE - 1]),
            joints=joints, collisions=collisions(hand))


if __name__ == "__main__":
    main(Path(sys.argv[1]), json.loads(Path(sys.argv[2]).read_text()), Path(sys.argv[3]))
