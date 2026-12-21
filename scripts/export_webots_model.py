"""Run with the Simulation-Xerxes checkout as argument to rebuild Studio's v.72 assets."""

import json
import re
import sys
from array import array
from pathlib import Path

source = Path(sys.argv[1]) / "protos"
target = Path(__file__).resolve().parent.parent / "apps/studio"
proto = (source / "xerxes.proto").read_text()
parts = []
links = []
parents = ["pelvis"]
binary = bytearray()


def append(values, kind):
    data = array(kind, values)
    if sys.byteorder != "little":
        data.byteswap()
    binary.extend(data.tobytes())


def pack(name, vertices, faces, light):
    used = sorted(set(faces))
    ids = {v: i for i, v in enumerate(used)}
    assert len(ids) < 65536
    parts.append(
        {
            "name": name,
            "light": light,
            "offset": len(binary),
            "vertices": len(ids),
            "indices": len(faces),
        }
    )
    append((c for i in used for c in vertices[i]), "f")
    append((ids[i] for i in faces), "H")
    binary.extend(bytes(-len(binary) % 4))


for line in proto.splitlines():
    if "HingeJointParameters {" in line:
        depth = (len(line) - len(line.lstrip()) - 8) // 6
        axis, pivot = re.search(r"axis (.*?) anchor (.*?) damping", line).groups()
    if "RotationalMotor {" in line:
        name = line.split('"')[1]
        parents = parents[: depth + 1]
        links.append(
            {
                "name": name,
                "parent": parents[-1],
                "axis": list(map(float, axis.split())),
                "pivot": list(map(float, pivot.split())),
            }
        )
        parents.append(name)
    if "geometry Mesh" not in line:
        continue
    path = source / line.split('"')[1]
    name, material = path.stem.rsplit("_", 1)
    vertices, faces, head = [], [], []
    for row in path.read_text().splitlines():
        if row.startswith("v "):
            vertices.append(tuple(map(float, row.split()[1:])))
        if row.startswith("f "):
            tri = [int(i) - 1 for i in row.split()[1:]]
            assert len(tri) == 3
            # v.72 contains a fixed head cube in the light torso mesh.
            is_head = name == "c_wst_yaw" and all(
                vertices[i][2] >= 0.153 and max(map(abs, vertices[i][:2])) < 0.03 for i in tri
            )
            (head if is_head else faces).extend(tri)
    if head:
        pack("head", vertices, head, True)
    pack(name, vertices, faces, material == "light")

assert len(links) == 19 and len(parts) == 37
(target / "public").mkdir(exist_ok=True)
(target / "public/xerxes-v72.bin").write_bytes(binary)
(target / "src/pages/rig.json").write_text(json.dumps({"links": links, "parts": parts}, indent=2))
print(len(binary), [(link["name"], link["parent"]) for link in links])
