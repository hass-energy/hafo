"""A Chronos-3 network small enough for tests, with random weights."""

import json
from pathlib import Path

import numpy as np

from custom_components.hafo.forecasters.network import LEVELS, PATCH

SIZE, HIDDEN, HEADS, HEAD_SIZE, BLOCKS = 16, 24, 2, 8, 2


def write_tiny_network(path: Path) -> None:
    """Write the network's weights as a safetensors file."""
    shapes: dict[str, tuple[int, ...]] = {
        "encoder.final_layer_norm.weight": (SIZE,),
        "shared.weight": (2, SIZE),
        "text.sentinel.weight": (1, SIZE),
    }
    blocks = {"frame.mlp": (11, SIZE), "input_patch_embedding": (3 * PATCH, SIZE)}
    for name, (inputs, outputs) in {**blocks, "output_patch_embedding": (SIZE, len(LEVELS) * PATCH)}.items():
        layers = {
            "hidden_layer": (HIDDEN, inputs),
            "output_layer": (outputs, HIDDEN),
            "residual_layer": (outputs, inputs),
        }
        for layer, shape in layers.items():
            shapes[f"{name}.{layer}.weight"], shapes[f"{name}.{layer}.bias"] = shape, shape[:1]
    for block in range(BLOCKS):
        name = f"encoder.block.{block}.layer"
        for layer in range(3):
            shapes[f"{name}.{layer}.layer_norm.weight"] = (SIZE,)
        for layer in range(2):
            attention = f"{name}.{layer}.self_attention"
            shapes |= {f"{attention}.{part}.weight": (HEADS * HEAD_SIZE, SIZE) for part in "qkv"}
            shapes |= {f"{attention}.{part}_norm.weight": (HEAD_SIZE,) for part in "qk"}
            shapes |= {f"{attention}.o.weight": (SIZE, HEADS * HEAD_SIZE), f"{attention}.logn_gain": (HEADS,)}
        shapes[f"{name}.1.series_rope.signal"] = (HEADS, SIZE)
        shapes |= {f"{name}.2.mlp.wi.weight": (HIDDEN, SIZE), f"{name}.2.mlp.wo.weight": (SIZE, HIDDEN)}

    random = np.random.default_rng(0)
    entries, data = {}, b""
    for name, shape in shapes.items():
        weights = random.normal(1.0 if name.endswith(("norm.weight", "gain")) else 0.0, 0.3, shape)
        part = weights.astype(np.float16).tobytes()
        entries[name] = {"dtype": "F16", "shape": shape, "data_offsets": [len(data), len(data) + len(part)]}
        data += part
    header = json.dumps(entries).encode()
    path.write_bytes(len(header).to_bytes(8, "little") + header + data)
