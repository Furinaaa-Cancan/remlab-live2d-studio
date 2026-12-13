"""Check Facecap head motion in the rendered scene, including the body's rotation."""

from math import isclose

from playwright.sync_api import sync_playwright

from face_browser import face_page, launch


def check(page, frame, dance_roll):
    poses = page.evaluate("""async frame => {
        const gl = document.querySelector('#stage canvas').getContext('webgl2');
        function read() {
            const program = gl.getParameter(gl.CURRENT_PROGRAM);
            const uniform = name => gl.getUniform(program, gl.getUniformLocation(program, name));
            const root = [...uniform('root')];
            const [c, s, tx, ty] = uniform('head');
            // The vertex shader rotates the local X axis by head, then applies root.
            const x = root[0] * c + root[3] * s;
            const y = root[1] * c + root[4] * s;
            return {root, roll: Math.atan2(y, x) * 180 / Math.PI, tx, ty,
                    factor: [...uniform('factor')]};
        }
        async function track(roll, yaw = 0, pitch = 0) {
            Sand.track({yaw, pitch, roll, gazeX: 0, gazeY: 0, face: {}});
            await new Promise(requestAnimationFrame);
            return read();
        }
        Sand.pose(frame);
        const before = read();
        const neutral = await track(0);
        const right = await track(9, 9, -6);
        const left = await track(-8);
        Sand.set('roll', 3);
        const trimmed = await track(-8);
        Sand.set('roll', 0);
        Sand.track(null);
        return {before, neutral, right, left, trimmed, after: read()};
    }""", frame)

    assert poses["after"] == poses["before"], (frame, poses["before"], poses["after"])
    for name, angle in (("before", dance_roll), ("neutral", 0), ("right", 9),
                        ("left", -8), ("trimmed", -5)):
        pose = poses[name]
        assert isclose(pose["roll"], angle, abs_tol=0.01), (frame, name, pose["roll"], angle)
        if name == "before":
            continue
        assert pose["root"] == poses["before"]["root"], (frame, name, pose)
        assert pose["tx"] == pose["ty"] == 0, (frame, name, pose)
        # The central cell spans yaw 0..30 and pitch 0..-30 degrees.
        expected = (0.3, 0.2) if name == "right" else (0, 0)
        assert all(isclose(a, b, abs_tol=1e-6) for a, b in zip(pose["factor"], expected)), (
            frame, name, pose["factor"])


if __name__ == "__main__":
    with sync_playwright() as pw, launch(pw) as browser, face_page(browser, "Facecap") as page:
        check(page, 634, 4.05)  # Facecap's standing pose
        check(page, 132, 2.55)  # A different body tilt
    print("World-space head angles, translation, trim and dance pose restoration passed.")
