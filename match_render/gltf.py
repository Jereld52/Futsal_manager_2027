# -*- coding: utf-8 -*-
"""Pipeline glTF 2.0 (GLB) minimal pour personnages squelettés.

- `write_character_glb` exporte un maillage skinné (POSITION, NORMAL,
  TEXCOORD_0 = id de matière, JOINTS_0, WEIGHTS_0, indices) avec sa peau
  (`skin`, 17 os, matrices inverses de bind) au format GLB binaire.
- `load_character_glb` relit ce GLB (ou tout GLB conforme portant le même
  squelette canonique) et reconstruit les tableaux GPU prêts à l'emploi.

Aucune dépendance externe : parsing JSON + buffer binaire avec numpy.
"""
import json
import os
import struct
from dataclasses import dataclass

import numpy as np

GLB_MAGIC = 0x46546C67
GLB_VERSION = 2
CHUNK_JSON = 0x4E4F534A
CHUNK_BIN = 0x004E4942

_COMPONENT_DTYPES = {
    5120: "i1", 5121: "u1", 5122: "i2", 5123: "u2", 5125: "u4", 5126: "f4",
}
_TYPE_COUNTS = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}


@dataclass
class CharacterMeshData:
    """Maillage de personnage skinné + squelette canonique."""
    positions: np.ndarray      # (N, 3) float32
    normals: np.ndarray        # (N, 3) float32
    mats: np.ndarray           # (N,) float32 (id de matière)
    joints: np.ndarray         # (N, 4) float32 (indices d'os)
    weights: np.ndarray        # (N, 4) float32 (poids normalisés)
    indices: np.ndarray        # (M,) uint32
    bone_names: tuple
    source: str = "procedural"

    @property
    def vertex_count(self):
        return int(self.positions.shape[0])

    @property
    def triangle_count(self):
        return int(self.indices.shape[0] // 3)

    def interleaved(self):
        """Buffer GPU : pos3 + normal3 + mat1 + joints4 + weights4 = 15 floats."""
        out = np.zeros((self.vertex_count, 15), dtype="f4")
        out[:, 0:3] = self.positions
        out[:, 3:6] = self.normals
        out[:, 6] = self.mats
        out[:, 7:11] = self.joints
        out[:, 11:15] = self.weights
        return out.astype("f4").tobytes()


def _pad4(data, pad_byte=b"\x00"):
    extra = (-len(data)) % 4
    return data + pad_byte * extra


def _column_major_translation(tx, ty, tz):
    # Matrice 4x4 identité + translation, colonne-majeur (convention glTF).
    m = np.eye(4, dtype="f4")
    m[0, 3] = tx; m[1, 3] = ty; m[2, 3] = tz
    return m.T.astype("f4").reshape(-1)


def write_character_glb(path, mesh, bone_names, bone_parents, bone_pivots,
                        generator="FM2027V2 humanoid exporter"):
    """Écrit un GLB 2.0 skinné à partir d'un `CharacterMeshData` et du squelette."""
    names = list(bone_names)
    parents = list(bone_parents)
    pivots = np.asarray(bone_pivots, dtype="f4")
    if len(names) != pivots.shape[0] or len(parents) != len(names):
        raise ValueError("squelette incohérent")
    n_bones = len(names)
    verts = mesh.vertex_count
    bin_parts = []
    views = []
    accessors = []
    offset = [0]

    def add_view(raw, target=None):
        raw = bytes(raw)
        pad = (-offset[0]) % 4
        if pad:
            bin_parts.append(b"\x00" * pad)
            offset[0] += pad
        start = offset[0]
        bin_parts.append(raw)
        offset[0] += len(raw)
        view = {"buffer": 0, "byteOffset": start, "byteLength": len(raw)}
        if target is not None:
            view["target"] = target
        views.append(view)
        return len(views) - 1

    def add_accessor(view, comp_type, count, typ, **extra):
        acc = {"bufferView": view, "componentType": comp_type, "count": int(count), "type": typ}
        acc.update(extra)
        accessors.append(acc)
        return len(accessors) - 1

    pos = np.asarray(mesh.positions, dtype="f4")
    nrm = np.asarray(mesh.normals, dtype="f4")
    uv = np.zeros((verts, 2), dtype="f4")
    uv[:, 0] = np.asarray(mesh.mats, dtype="f4")
    joints = np.clip(np.asarray(mesh.joints, dtype="f4"), 0, n_bones - 1)
    weights = np.asarray(mesh.weights, dtype="f4")
    indices = np.asarray(mesh.indices, dtype="u4").reshape(-1)

    v_pos = add_view(pos.tobytes(), 34962)
    a_pos = add_accessor(v_pos, 5126, verts, "VEC3",
                         min=[float(x) for x in pos.min(axis=0)],
                         max=[float(x) for x in pos.max(axis=0)])
    v_nrm = add_view(nrm.tobytes(), 34962)
    a_nrm = add_accessor(v_nrm, 5126, verts, "VEC3")
    v_uv = add_view(uv.tobytes(), 34962)
    a_uv = add_accessor(v_uv, 5126, verts, "VEC2")
    jbytes = np.round(joints).astype("u1").tobytes()
    v_jnt = add_view(jbytes, 34962)
    a_jnt = add_accessor(v_jnt, 5121, verts, "VEC4")
    v_wgt = add_view(weights.tobytes(), 34962)
    a_wgt = add_accessor(v_wgt, 5126, verts, "VEC4")
    if verts <= 65535:
        idx_bytes = indices.astype("u2").tobytes()
        idx_comp = 5123
    else:
        idx_bytes = indices.astype("u4").tobytes()
        idx_comp = 5125
    v_idx = add_view(idx_bytes, 34963)
    a_idx = add_accessor(v_idx, idx_comp, indices.size, "SCALAR")
    # matrices inverses de bind : repos = translation(pivot) => inverse = -pivot
    ibm = np.zeros((n_bones, 16), dtype="f4")
    for b in range(n_bones):
        ibm[b] = _column_major_translation(-pivots[b, 0], -pivots[b, 1], -pivots[b, 2])
    v_ibm = add_view(ibm.tobytes())
    a_ibm = add_accessor(v_ibm, 5126, n_bones, "MAT4")

    nodes = []
    bone_node_idx = []
    for b, name in enumerate(names):
        parent = int(parents[b])
        parent_pivot = pivots[parent] if parent >= 0 else np.zeros(3, dtype="f4")
        rel = pivots[b] - parent_pivot
        node = {"name": str(name), "translation": [float(rel[0]), float(rel[1]), float(rel[2])]}
        children = [j for j in range(n_bones) if int(parents[j]) == b]
        if children:
            node["children"] = children
        bone_node_idx.append(len(nodes))
        nodes.append(node)
    mesh_node = len(nodes)
    nodes.append({"name": "CharacterMesh", "mesh": 0, "skin": 0})
    roots = [j for j in range(n_bones) if int(parents[j]) < 0]
    scene_nodes = [mesh_node] + [bone_node_idx[r] for r in roots]

    gltf = {
        "asset": {"version": "2.0", "generator": generator},
        "scene": 0,
        "scenes": [{"name": "HumanoidScene", "nodes": scene_nodes}],
        "nodes": nodes,
        "meshes": [{
            "name": "HumanoidMesh",
            "primitives": [{
                "attributes": {
                    "POSITION": a_pos, "NORMAL": a_nrm, "TEXCOORD_0": a_uv,
                    "JOINTS_0": a_jnt, "WEIGHTS_0": a_wgt,
                },
                "indices": a_idx, "material": 0, "mode": 4,
            }],
        }],
        "materials": [{
            "name": "HumanoidKit",
            "pbrMetallicRoughness": {
                "baseColorFactor": [1.0, 1.0, 1.0, 1.0],
                "metallicFactor": 0.0, "roughnessFactor": 0.65,
            },
        }],
        "skins": [{
            "name": "HumanoidRig",
            "joints": bone_node_idx,
            "skeleton": bone_node_idx[roots[0]] if roots else 0,
            "inverseBindMatrices": a_ibm,
        }],
        "buffers": [{"byteLength": 0}],
        "bufferViews": views,
        "accessors": accessors,
    }
    bin_data = b"".join(bin_parts)
    gltf["buffers"][0]["byteLength"] = len(bin_data)
    json_bytes = _pad4(json.dumps(gltf, separators=(",", ":")).encode("utf-8"), b" ")
    bin_bytes = _pad4(bin_data, b"\x00")
    total = 12 + 8 + len(json_bytes) + 8 + len(bin_bytes)
    with open(path, "wb") as fh:
        fh.write(struct.pack("<III", GLB_MAGIC, GLB_VERSION, total))
        fh.write(struct.pack("<II", len(json_bytes), CHUNK_JSON))
        fh.write(json_bytes)
        fh.write(struct.pack("<II", len(bin_bytes), CHUNK_BIN))
        fh.write(bin_bytes)
    return path


def _read_glb(path):
    with open(path, "rb") as fh:
        raw = fh.read()
    if len(raw) < 20:
        raise ValueError("GLB trop court")
    magic, version, total = struct.unpack_from("<III", raw, 0)
    if magic != GLB_MAGIC or version != GLB_VERSION:
        raise ValueError("en-tête GLB invalide")
    if total > len(raw):
        raise ValueError("GLB tronqué")
    pos = 12
    gltf = None
    bin_data = b""
    while pos + 8 <= total:
        clen, ctype = struct.unpack_from("<II", raw, pos)
        pos += 8
        chunk = raw[pos:pos + clen]
        pos += clen
        if ctype == CHUNK_JSON:
            gltf = json.loads(chunk.decode("utf-8").rstrip("\x00 "))
        elif ctype == CHUNK_BIN:
            bin_data = chunk
    if gltf is None:
        raise ValueError("chunk JSON manquant")
    return gltf, bin_data


def _read_accessor(gltf, bin_data, accessor_idx):
    acc = gltf["accessors"][accessor_idx]
    bv = gltf["bufferViews"][acc["bufferView"]]
    comp = int(acc["componentType"])
    typ = acc["type"]
    count = int(acc["count"])
    ncomp = _TYPE_COUNTS[typ]
    dtype = np.dtype(_COMPONENT_DTYPES[comp])
    itemsize = dtype.itemsize
    stride = int(bv.get("byteStride") or (ncomp * itemsize))
    start = int(bv.get("byteOffset", 0)) + int(acc.get("byteOffset", 0))
    end = start + stride * (count - 1) + ncomp * itemsize
    if end > len(bin_data):
        raise ValueError("accesseur hors du buffer binaire")
    if stride == ncomp * itemsize:
        arr = np.frombuffer(bin_data, dtype=dtype, count=count * ncomp, offset=start)
        arr = arr.reshape(count, ncomp)
    else:
        rows = np.empty((count, ncomp), dtype=dtype)
        for i in range(count):
            off = start + i * stride
            rows[i] = np.frombuffer(bin_data, dtype=dtype, count=ncomp, offset=off)
        arr = rows
    return arr


def load_character_glb(path, bone_names=None):
    """Charge un GLB skinné et renvoie un `CharacterMeshData` pour le renderer."""
    gltf, bin_data = _read_glb(path)
    meshes = gltf.get("meshes") or []
    skins = gltf.get("skins") or []
    nodes = gltf.get("nodes") or []
    if not meshes or not skins or not nodes:
        raise ValueError("GLB sans maillage, peau ou nœuds")
    skin = skins[0]
    joint_nodes = [int(x) for x in skin.get("joints", [])]
    if not joint_nodes:
        raise ValueError("peau sans articulations")
    node_names = [str(nodes[j].get("name") or "") for j in joint_nodes]
    if bone_names is None:
        bone_names = tuple(node_names)
    else:
        bone_names = tuple(bone_names)
    by_name = {name: i for i, name in enumerate(bone_names)}
    remap = []
    matched = set()
    for idx, name in enumerate(node_names):
        if name not in by_name:
            raise ValueError("os inconnu dans le GLB : %s" % name)
        remap.append(by_name[name])
        matched.add(name)
    if len(matched) != len(bone_names):
        missing = [n for n in bone_names if n not in matched]
        raise ValueError("os manquants dans le GLB : %s" % ", ".join(missing))
    remap = np.asarray(remap, dtype="i4")

    prim = None
    for mesh in meshes:
        for candidate in mesh.get("primitives", []):
            attrs = candidate.get("attributes", {})
            if "JOINTS_0" in attrs and "WEIGHTS_0" in attrs and "POSITION" in attrs:
                prim = candidate
                break
        if prim is not None:
            break
    if prim is None:
        raise ValueError("aucun primitif skinné dans le GLB")
    attrs = prim["attributes"]
    pos = _read_accessor(gltf, bin_data, attrs["POSITION"]).astype("f4")
    nrm = (_read_accessor(gltf, bin_data, attrs["NORMAL"]).astype("f4")
           if "NORMAL" in attrs else np.zeros_like(pos))
    if "TEXCOORD_0" in attrs:
        uv = _read_accessor(gltf, bin_data, attrs["TEXCOORD_0"]).astype("f4")
        mats = np.round(uv[:, 0]).astype("f4")
    else:
        mats = np.zeros(pos.shape[0], dtype="f4")
    j_raw = _read_accessor(gltf, bin_data, attrs["JOINTS_0"]).astype("i4")
    w_raw = _read_accessor(gltf, bin_data, attrs["WEIGHTS_0"]).astype("f4")
    if j_raw.shape[1] != 4 or w_raw.shape[1] != 4:
        raise ValueError("JOINTS_0 / WEIGHTS_0 doivent être des VEC4")
    if j_raw.min() < 0 or j_raw.max() >= len(remap):
        raise ValueError("index d'articulation hors limites")
    joints = remap[j_raw].astype("f4")
    weights = np.maximum(w_raw, 0.0)
    wsum = weights.sum(axis=1, keepdims=True)
    wsum[wsum < 1e-6] = 1.0
    weights = (weights / wsum).astype("f4")
    if "indices" in prim:
        idx = _read_accessor(gltf, bin_data, prim["indices"]).reshape(-1).astype("u4")
    else:
        idx = np.arange(pos.shape[0], dtype="u4")
    if idx.size % 3 != 0 or idx.max(initial=0) >= pos.shape[0]:
        raise ValueError("indices invalides")
    if not np.isfinite(pos).all() or not np.isfinite(nrm).all():
        raise ValueError("géométrie non finie")
    return CharacterMeshData(
        positions=pos, normals=nrm, mats=mats, joints=joints, weights=weights,
        indices=idx, bone_names=bone_names,
        source="gltf:%s" % os.path.basename(str(path)),
    )
