"""Profile CUDA allocator peaks inside the same memory-limited FP32 reference."""

import json
import os
import runpy
from pathlib import Path

import windows_limits
from specialized_reference import memory


def main():
    job = windows_limits.apply()
    # The reference reuses the already active job that covered import and device setup.
    windows_limits.apply = lambda: job
    os.environ.update(OMP_NUM_THREADS="2", MKL_NUM_THREADS="2", OPENBLAS_NUM_THREADS="1")
    print(json.dumps({"stage": "cuda-import", **memory()}), flush=True)
    import torch

    if not torch.cuda.is_available():
        raise RuntimeError("CUDA unavailable under the worker limit")
    torch.cuda.reset_peak_memory_stats()
    try:
        runpy.run_path(str(Path(__file__).with_name("specialized_reference.py")), run_name="__main__")
    finally:
        print(
            json.dumps(
                {
                    "stage": "gpu",
                    "name": torch.cuda.get_device_name(),
                    "cudaVersion": torch.version.cuda,
                    "allocated": torch.cuda.max_memory_allocated(),
                    "reserved": torch.cuda.max_memory_reserved(),
                    **memory(),
                }
            ),
            flush=True,
        )


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(json.dumps({"stage": "cuda-failed", "error": repr(exc), **memory()}), flush=True)
        raise
