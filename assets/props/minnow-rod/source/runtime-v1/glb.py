"""Minimal GLB 2 read/write helper. Blender supplies all static glTF data."""
import json
import struct

import numpy as np

HEADER = struct.Struct("<4sII")
CHUNK = struct.Struct("<I4s")


class GLB:
    def __init__(self, path):
        with open(path,"rb") as src:
            magic, version, length = HEADER.unpack(src.read(HEADER.size))
            assert (magic,version) == (b"glTF",2)
            n, t = CHUNK.unpack(src.read(CHUNK.size))
            assert t == b"JSON"
            self.doc = json.loads(src.read(n))
            n, t = CHUNK.unpack(src.read(CHUNK.size))
            assert t == b"BIN\0"
            self.bin = bytearray(src.read(n))
            assert src.tell() == length and not src.read(1)

    def add(self, values, fmt, bounds=False):
        values = np.array(values, dtype="<f4")
        assert np.isfinite(values).all()
        self.bin += b"\0"*((-len(self.bin))%4)
        offset = len(self.bin)
        blob = values.tobytes()
        self.bin += blob
        d = self.doc
        index = len(d["accessors"])
        item = {"bufferView": len(d["bufferViews"]), "componentType": 5126,
                "type":fmt, "count":len(values)}
        if bounds:
            item["min"], item["max"] = [float(values.min())], [float(values.max())]
        d["accessors"].append(item)
        d["bufferViews"].append({"buffer":0,"byteOffset":offset,"byteLength":len(blob)})
        return index

    def view(self, index):
        view = self.doc["bufferViews"][index]
        offset = view.get("byteOffset",0)
        return self.bin[offset:offset+view["byteLength"]]

    def array(self, index):
        src = self.doc["accessors"][index]
        info = self.doc["bufferViews"][src["bufferView"]] if "bufferView" in src else {}
        dims = {"SCALAR":1,"VEC2":2,"VEC3":3,"VEC4":4,"MAT4":16}[src["type"]]
        ty = np.dtype({5120:"i1",5121:"u1",5122:"<i2",5123:"<u2",5125:"<u4",5126:"<f4"}[src["componentType"]])
        if not info:
            a = np.zeros((src["count"],dims), dtype=ty)
        else:
            start = info.get("byteOffset",0)+src.get("byteOffset",0)
            stride = info.get("byteStride",dims*ty.itemsize)
            a = np.ndarray((src["count"],dims), dtype=ty, buffer=self.bin,
                           offset=start, strides=(stride,ty.itemsize)).copy()
        if merged := src.get("sparse"):
            ind, val = merged["indices"],merged["values"]
            sp = np.frombuffer(self.view(ind["bufferView"]), count=merged["count"],
                               dtype={5121:"u1",5123:"<u2",5125:"<u4"}[ind["componentType"]],
                               offset=ind.get("byteOffset",0))
            a[sp] = np.frombuffer(self.view(val["bufferView"]), count=merged["count"]*dims,
                                  dtype=ty, offset=val.get("byteOffset",0)).reshape(-1,dims)
        if src.get("normalized"):
            return np.maximum(-1, a.astype(np.float32)/np.iinfo(ty).max)
        return a

    def write(self, path):
        assert len(self.doc["buffers"]) == 1
        self.doc["buffers"][0]["byteLength"] = len(self.bin)
        self.bin += b"\0"*((-len(self.bin))%4)
        meta = json.dumps(self.doc, separators=(",",":"), ensure_ascii=False,
                          allow_nan=False).encode("utf-8")
        meta += b" "*((-len(meta))%4)
        total = HEADER.size + CHUNK.size*2 + len(meta) + len(self.bin)
        with open(path,"xb") as out:
            out.write(HEADER.pack(b"glTF",2,total))
            out.write(CHUNK.pack(len(meta),b"JSON")); out.write(meta)
            out.write(CHUNK.pack(len(self.bin),b"BIN\0")); out.write(self.bin)
