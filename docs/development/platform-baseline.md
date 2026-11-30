# PLATFORM-001 — Accepted reference development platform

DOC-005 / 2026-11-29 | Master Architecture | Accepted for initial development, not production certification.

Source: Role 01 final readiness report dated 2026-11-29, supplied by the operator; summarized in [PLATFORM-001](reports/PLATFORM-001.md). Acceptance is based on reported test evidence, not independent access to BART. Role 01 is closed unless platform maintenance or regressions require reopening.

| Component | Reference baseline |
|---|---|
| Host | BART; i9-10900KF (10 cores / 20 threads), 64 GiB RAM |
| GPU | RTX 2080 Ti, 11 GiB VRAM, 250 W limit |
| OS / kernel | Ubuntu 26.04.1 LTS; 7.0.0-44-generic |
| NVIDIA | 595.99.02 signed open module; Wayland; EGL verified |
| ROS / middleware | Lyrical desktop; Fast DDS |
| Gazebo | Jetty; Sim 10.5.0; ROS–Gazebo 3.0.10; OGRE2 |
| Blender | 5.2.5 LTS, build 5f2fd03c4701; bundled Python 3.13.13 |
| System Python | 3.14.4 |
| GCC/G++ / CMake / Ninja | 15.2.0 / 4.2.3 / 1.13.2 |
| FFmpeg / FFprobe | 8.0.1-3ubuntu2 |
| Git / Git LFS | 2.53.0 / 3.7.1 |
| VS Code | 1.148.0 |

## Implementation guidance

- Gazebo is authoritative for execution. Support headless EGL; use OGRE2 for simulation visualization. Blender replay remains separate. Start cinematic benchmarking with Cycles OptiX; CUDA and CPU fallback; EEVEE for previews. H.264/AAC/MP4 is a provisional distribution choice. No hardware AV1 acceleration on this GPU; no full CUDA toolkit required initially.
- Use separate ROS/system, project virtual environment and Blender bundled Python contexts. Do not source ROS for pure-Python foundation checks. Do not install into protected system Python or mix Humble/Lyrical. Exact future runtime dependencies require justification and testing.
- For ROS: `source /opt/ros/lyrical/setup.bash`. For Blender: `~/.local/bin/blender --background`. For headless Gazebo after ROS setup: `gz sim -s -r --headless-rendering WORLD.sdf` (replace WORLD.sdf with an actual world path). No permanent ROS domain or transport partition set by setup.
- Preserve Ubuntu 22.04 coursework installation, Windows and NTFS data drives; no disk reclamation or hardware purchase authorized. Use stable disk identifiers if separately authorized storage maintenance becomes necessary. Retain recovery USB; backup is selective, not a disk image.
- 208 GiB available on Ubuntu 26.04 at last measurement. Bulk logs, caches, frames and episode exports remain outside Git. No assumed access to other drives. Benchmark real assets; do not infer production throughput from diagnostics. Role 08/09/11 establish resource limits, retention and color management before production.

## Approved shared development dependencies

| Package | Direct pin |
|---|---|
| jsonschema | 4.26.0 |
| pytest | 9.0.2 |
| Ruff | 0.11.13 |
| setuptools | 82.0.1 |

Master Architecture approves these direct pins on the supplied BART verification evidence; no separate Role 01 sign-off is claimed. They are not a complete transitive lock. Record actual versions for reproducibility. Root dependency changes remain Role 11 ownership with Master review. See [FND-01/FND-02](reports/FND-01-FND-02.md) and [Wave A handoff](wave-a-handoff.md).

## Approved dedicated mechanical environment (DOC-006)

MECH-DEP-001: `~/.venvs/mr_robot_mechanical`, Python 3.14.4; direct PyYAML 6.0.3, pytest 9.0.2, Ruff 0.11.13. See [package manifest](../../src/mr_robot_description/requirements-dev.txt). BART verification passed. No new shared dependency; do not install into shared, system, ROS or Blender Python. ART-02 decoder approval pending. See [Wave A evidence](reports/WAVE-A-001.md).
