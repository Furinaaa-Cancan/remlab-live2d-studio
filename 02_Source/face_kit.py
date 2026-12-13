"""Bundle the same dependency-free numerical modules used in the offline pages."""

from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

SOURCE = Path(__file__).resolve().parent
START = SOURCE.parent / "00_Start"
MODULES = ("tracking.js", "face_calibration.js", "face_profile.js", "face_surface.js")


def build():
    code = "\n".join((SOURCE / name).read_text(encoding="utf-8") for name in MODULES)
    code += "\nexport {Tracking, FaceCalibration, FaceProfile, FaceSurface};\n"
    target = START / "FaceTrackingKit.zip"
    with ZipFile(target, "w") as kit:
        for name, data in [
            ("face-tracking.mjs", code),
            ("README.md", (START / "FaceTrackingKit.md").read_text(encoding="utf-8")),
        ]:
            info = ZipInfo(name)
            info.external_attr = 0o644 << 16
            kit.writestr(info, data, compress_type=ZIP_DEFLATED)
    print(target.name, target.stat().st_size)


if __name__ == "__main__":
    build()
