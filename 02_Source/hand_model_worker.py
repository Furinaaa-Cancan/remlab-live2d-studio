"""Blender-side worker: render a rigged hand model into data passes.

Run only as `python hand_model_worker.py MODEL.blend JOBS.json OUTDIR` inside an
environment with bpy 4.5. Never imported by the player build.
Expected scene: armature "Armature", mesh "hand_mesh", bones fingerNjointM.
The armature axes and bind pose follow the LibHand model (CC BY 3.0).
"""

import json
from pathlib import Path
import sys

import bpy
import numpy as np
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

SIZE = 960
rad = np.radians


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
    camera = bpy.data.objects.new("Library camera", bpy.data.cameras.new("Camera"))
    scene.collection.objects.link(camera)
    scene.camera = camera
    camera.data.lens, camera.data.sensor_width = 85, 36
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
    dot.inputs[1].default_value = (-.62, .26, -.74)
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
    return scene, rig, hand, camera, links, emission, combine, bind


def point(bones, i, j, direction):
    b = bones[f"finger{i}joint{j}"]
    b.matrix_basis = Matrix.Identity(4)
    bpy.context.view_layer.update()
    q = b.matrix.to_quaternion()
    b.rotation_mode = "QUATERNION"
    b.rotation_quaternion = q.inverted() @ b.vector.rotation_difference(direction.normalized()) @ q
    bpy.context.view_layer.update()
    assert b.vector.normalized().dot(direction.normalized()) > .999


def pose(bones, spec):
    """spec: four fingers (flex, pip, dip, lean) little to index, and three thumb directions."""
    relax = spec["relax"]
    for i, (a, b, c, lean) in enumerate(spec["fingers"], 1):
        flex = a - relax
        for j, angle in enumerate([flex, flex + b, flex + b + c], 1):
            u = rad(angle)
            direction = Matrix.Rotation(rad(lean), 3, "X") @ Vector((-np.cos(u), 0, -np.sin(u)))
            point(bones, i, j, direction)
    for j, direction in enumerate(spec["thumb"], 1):
        point(bones, 5, j, Vector(direction))
        if j == 1:
            b = bones["finger5joint1"]
            b.rotation_quaternion = b.rotation_quaternion @ Matrix.Rotation(rad(30), 3, "Y").to_quaternion()
    bpy.context.view_layer.update()


def aim(camera, rig, yaw, pitch):
    eye = Vector((-np.sin(rad(pitch)),
                  -np.sin(rad(yaw)) * np.cos(rad(pitch)),
                  -np.cos(rad(yaw)) * np.cos(rad(pitch))))
    right = Vector((-1, 0, 0)).cross(eye).normalized()
    up = eye.cross(right)
    camera.rotation_euler = Matrix([right, up, eye]).transposed().to_euler()
    pivot = Vector((1.53, 0, -.07)) + rig.matrix_world.translation
    camera.location = pivot + eye * (240 / 48 * 85 / 36)
    camera.data.shift_y = .125
    bpy.context.view_layer.update()
    return pivot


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
    scene, rig, hand, camera, links, emission, combine, bind = load(model)
    bones = rig.pose.bones
    for job in jobs:
        pose(bones, job)
        pivot = aim(camera, rig, job["yaw"], job["pitch"])
        project = lambda p: np.array(world_to_camera_view(scene, camera, p)[:2]) * [SIZE, -SIZE] + [0, SIZE]
        joints = np.array([[project(rig.matrix_world @ bones[f"finger{i}joint{j}"].head if j == 1 else
                                    rig.matrix_world @ bones[f"finger{i}joint{j - 1}"].tail)
                            for j in range(1, 4)] +
                           [project(rig.matrix_world @ bones[f"finger{i}joint3"].tail)]
                           for i in range(1, 6)])
        links.new(combine.outputs[0], emission.inputs[0])
        scene.render.filepath = str(out / "beauty.exr")
        bpy.ops.render.render(write_still=True)
        beauty = grab(out / "beauty.exr")
        scene.cycles.samples = 2
        links.new(bind.outputs["Fac"], emission.inputs[0])
        scene.render.filepath = str(out / "bind.exr")
        bpy.ops.render.render(write_still=True)
        scene.cycles.samples = 4
        wrist = grab(out / "bind.exr")
        np.savez_compressed(out / f"{job['key']}.npz", beauty=beauty, bind=wrist[:, :, 0], alpha=wrist[:, :, 3],
                            joints=joints, pivot=project(pivot), collisions=collisions(hand))


if __name__ == "__main__":
    main(Path(sys.argv[1]), json.loads(Path(sys.argv[2]).read_text()), Path(sys.argv[3]))
