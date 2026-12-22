"""Tải LaMa ONNX (Carve/LaMa-ONNX, Apache-2.0) và viết lại để chạy được trên DirectML.

    python tools/get_model.py          # cần thêm gói onnx (requirements-dev.txt)

Bản gốc có các MatMul rank-5 mà DirectML không chạy được. Mỗi phép được viết lại:
    M[N,N] @ x[...,N,1]  ==  unsqueeze( squeeze(x)[...,N] @ M^T )
Kết quả toán học không đổi, trọng số giữ nguyên.
"""
import hashlib
import sys
import urllib.request
from pathlib import Path

URL = "https://huggingface.co/Carve/LaMa-ONNX/resolve/main/lama_fp32.onnx"
SHA256 = "1faef5301d78db7dda502fe59966957ec4b79dd64e16f03ed96913c7a4eb68d6"
MODELS = Path(__file__).resolve().parent.parent / "models"


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while block := f.read(1 << 20):
            h.update(block)
    return h.hexdigest()


def download(target):
    if target.is_file() and sha256(target) == SHA256:
        return
    print("Đang tải", URL)
    part = target.with_suffix(".part")
    urllib.request.urlretrieve(URL, part)
    if sha256(part) != SHA256:
        part.unlink()
        sys.exit("Tệp tải về sai SHA-256, hãy thử lại")
    part.replace(target)


def convert(source, target):
    import numpy as np
    import onnx
    from onnx import helper, numpy_helper, shape_inference

    model = onnx.load(str(source))
    inferred = shape_inference.infer_shapes(model, data_prop=True)
    rank = {v.name: len(v.type.tensor_type.shape.dim) for v in inferred.graph.value_info}
    graph = model.graph
    graph.initializer.append(numpy_helper.from_array(np.array([-1], np.int64), "dml_axis_last"))

    nodes, count = [], 0
    for node in graph.node:
        if node.op_type != "MatMul" or rank.get(node.input[1]) != 5:
            nodes.append(node)
            continue
        mat, x = node.input
        p = f"dml{count}"
        nodes += [
            helper.make_node("Squeeze", [x, "dml_axis_last"], [p + "_x"], name=p + "_sq"),
            helper.make_node("Transpose", [mat], [p + "_mt"], perm=[1, 0], name=p + "_tr"),
            helper.make_node("MatMul", [p + "_x", p + "_mt"], [p + "_y"], name=p + "_mm"),
            helper.make_node("Unsqueeze", [p + "_y", "dml_axis_last"], [node.output[0]], name=p + "_un"),
        ]
        count += 1
    del graph.node[:]
    graph.node.extend(nodes)
    onnx.save(model, str(target))
    print(f"Đã viết lại {count} MatMul -> {target.name}")


if __name__ == "__main__":
    MODELS.mkdir(exist_ok=True)
    source, target = MODELS / "lama_fp32.onnx", MODELS / "lama_fp32_dml.onnx"
    download(source)
    convert(source, target)
