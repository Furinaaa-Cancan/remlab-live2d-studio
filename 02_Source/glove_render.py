"""Optional Cycles pass. Only the isolated worker imports bpy."""

from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np


def render(python, rasters):
    """One subprocess per batch. Return the visible material and depth planes."""
    import cv2

    with TemporaryDirectory(prefix="hand-render-") as tmp:
        folder = Path(tmp)
        for i, (pts, faces, materials, h, w, *_) in enumerate(rasters):
            np.savez(folder / f"{i}.npz", points=pts, faces=faces,
                     materials=materials, size=[int(w), int(h)])
        run = subprocess.run([Path(python).absolute(), Path(__file__).resolve(), folder], cwd=tmp,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        if run.returncode:
            raise RuntimeError(run.stdout[-1800:].decode(errors="replace"))
        for i, (pts, _, _, h, w, *_) in enumerate(rasters):
            image = cv2.imread(str(folder / f"{i}.png"), cv2.IMREAD_UNCHANGED)
            if image is None or image.shape != (h, w, 4) or image.dtype != np.uint16:
                raise ValueError(f"Invalid Cycles frame {i}")
            _, gold, red, alpha = cv2.split(image)
            fill = np.where(alpha > 32767, 1 + (gold > 32767), 0).astype("uint8")
            z = pts[:, 2]
            depth = red.astype("float32") / 65535 * np.ptp(z) + z.min()
            yield fill, depth


def worker(folder):
    import bpy

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 1
    scene.cycles.use_denoising = False
    scene.cycles.filter_width = .01
    scene.cycles.max_bounces = 0
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = True
    scene.render.dither_intensity = 0
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.image_settings.color_depth = "16"
    scene.view_settings.view_transform = "Raw"
    cam = bpy.data.cameras.new("Projection")
    cam.type = "ORTHO"
    camera = bpy.data.objects.new("Projection", cam)
    scene.collection.objects.link(camera)
    scene.camera = camera

    # Emit linear depth in R and the trim ID in G. This carries occlusion
    # information through Cycles without baking lighting into the 2D ink.
    mat = bpy.data.materials.new("Hand passes")
    mat.use_nodes = True
    tree = mat.node_tree
    attr = tree.nodes.new("ShaderNodeVertexColor")
    attr.layer_name = "Passes"
    shader = tree.nodes.new("ShaderNodeEmission")
    tree.links.new(attr.outputs["Color"], shader.inputs["Color"])
    tree.links.new(shader.outputs[0], tree.nodes["Material Output"].inputs["Surface"])
    for source in sorted(folder.glob("*.npz")):
        with np.load(source) as data:
            p, faces, kinds = data["points"], data["faces"], data["materials"]
            width, height = map(int, data["size"])
        scene.render.resolution_x, scene.render.resolution_y = width, height
        cam.ortho_scale = max(width, height)
        camera.location = ((width - 1) / 2, -(height - 1) / 2, 500)
        z = p[:, 2]
        mesh = bpy.data.meshes.new("Imported glove")
        mesh.from_pydata((p * [1, -1, -1]).tolist(), [], faces.tolist())
        mesh.materials.append(mat)
        colors = mesh.color_attributes.new(name="Passes", type="FLOAT_COLOR", domain="CORNER")
        rgba = np.ones((faces.size, 4), dtype=np.float32)
        rgba[:, 0] = ((z - z.min()) / np.ptp(z))[faces.ravel()]
        rgba[:, 1] = np.repeat(kinds == 2, 3)
        colors.data.foreach_set("color", rgba.ravel())
        obj = bpy.data.objects.new("Glove", mesh)
        scene.collection.objects.link(obj)
        scene.render.filepath = str(source.with_suffix(".png"))
        bpy.ops.render.render(write_still=True)
        bpy.data.objects.remove(obj, do_unlink=True)
        bpy.data.meshes.remove(mesh)


if __name__ == "__main__":
    worker(Path(sys.argv[1]))
