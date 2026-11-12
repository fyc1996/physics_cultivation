# Isolated Windows AMD GPU experiment

This directory and `../.venv-gpu` are the only locations used for GPU setup and
validation. The original `policy_learning/.venv`, v1 source/artifacts, drivers,
and system packages are not changed.

## Reproduce

From PowerShell:

```powershell
powershell -ExecutionPolicy Bypass -File .\prototype\policy_learning\round2\gpu\bootstrap.ps1 -RunProbe
```

The base interpreter is `D:\anaconda3\python.exe` (Python 3.12.4). `venv
--without-pip` avoids the base distribution's ensurepip problem; the base pip's
`--python` option installs only into the new environment. The installed interpreter
is `prototype\policy_learning\round2\.venv-gpu\Scripts\python.exe`.

## Evidence

- `hardware.json`: only the AMD adapter name, PCI matching ID and existing driver.
- `install.log` / `install-report.json`: actual package install and source hashes.
- `requirements.lock`: exact complete installed dependency versions.
- `probe.json`: actual CPU/GPU training comparison and warnings (`bootstrap -RunProbe` also writes `probe.log`).

The probe uses seeded CPU-generated data and exactly the same initial model
weights on both devices. It runs forward, backward and tensor-equivalent AdamW
with float32 Linear/Tanh, a boolean candidate mask, masked fill, log-softmax and
soft-label cross entropy. Both a single update and multiple updates are compared.
The original stock AdamW probe found an unsupported `lerp_` CPU fallback and is
preserved in `probe_stock_adamw.json`. The final probe uses `optimizer.py`'s
tensor-equivalent AdamW (CPU parity test in `test_optimizer.py`) and fixes the
unidentifiable shared output bias on both CPU/GPU. See the parent README for why.
Warmup uses separate disposable models. Timed training synchronizes via blocking
copies of every parameter only at the boundaries; it does not read loss each step.
The final boundary copy is included in the elapsed time. Parameter and gradient
devices, finiteness, numeric differences and fallback warnings are recorded.

This verifies that specific operator/model path. A newly introduced operator,
dtype, indexing mode or optimizer option needs its own compatibility check.
DirectML uses `privateuseone`, not `cuda`; `torch.cuda.is_available()` is not an
availability check for this backend. CPU scalar AdamW step counters are normal;
model parameters, gradients and tensor moment states should be on DirectML.
The final custom optimizer uses Python integer step counters; its tensor moment
states remain on DirectML. `training.json` records the complete 2400-update run;
`selected.pt` is its actual checkpoint. The 512-update resident-batch benchmark
does not imply identical long-run weights, nor include data transfer cost.

## Sources checked on 2026-10-30

- [Microsoft native Windows setup](https://learn.microsoft.com/en-us/windows/ai/directml/pytorch-windows):
  training/inference on DirectX 12 GPUs and `torch_directml.device()` usage.
- [Microsoft package on PyPI](https://pypi.org/project/torch-directml/):
  `0.2.5.dev240914` includes CPython 3.12 Windows x86-64 wheels.
- [Package metadata](https://pypi.org/pypi/torch-directml/json):
  dependency resolution is additionally preserved in `install-report.json`.
- [Microsoft DirectML repository](https://github.com/microsoft/DirectML):
  the project currently states it is in maintenance mode.
- [Official operator roadmap](https://github.com/microsoft/DirectML/wiki/PyTorch-DirectML-Operator-Roadmap).

The hardware was identified from the existing Windows display-adapter registry:
`AMD Radeon RX 6750 GRE 12GB`, `PCI\VEN_1002&DEV_73DF&REV_E5`, existing driver
`32.0.21045.16010`. The 32-bit legacy AdapterRAM registry/CIM property is not used
to infer VRAM capacity. No ROCm architecture target is assumed from the card name.
