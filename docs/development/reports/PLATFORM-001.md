# PLATFORM-001 — Platform readiness evidence summary and disposition

2026-11-29 | Reporting role 01 | Receiving role 00 | Accepted — GO for initial development.

This is a condensed record of the operator-supplied final readiness report, not a verbatim transcript or independently captured terminal log. See [reference platform](../platform-baseline.md) for approved toolchain versions and operating decisions. No application code, geometry, schema or architecture changes were made by platform setup.

## Installation and recovery

Ubuntu 26.04.1 LTS installed alongside Ubuntu 22.04.5 LTS and Windows. All three reported bootable; Windows boot and final return to 26.04 operator-confirmed. Samsung PM981a 512 GB Linux SSD: shared EFI 512 MiB, older root 226.44 GiB, new root 250 GiB. New root filesystem measured 246 GiB capacity, 26 GiB used, 208 GiB available; older root 222/169/42 GiB. New swapfile 8 GiB. Windows Samsung 990 PRO 2 TB and Toshiba 2 TB NTFS data disk excluded from partitioning/formatting. Secure Boot enabled, UEFI. Device numbering changes across boots. No hardware upgrade.

Selective encrypted recovery archive on Ventoy USB (`BART_Backup/BART-recovery.tar.gpg`); report records checksum/decryption/recovery checks, coursework comparison, EFI/configuration/partition metadata and package inventory. Docker images inventoried, not exported. Pre-resize partition table must not be blindly restored; no full disk image. Ventoy 1.1.18, verified Ubuntu 26.04.1/22.04.5 and GParted images. Installer storage probe workaround removed unused temporary VentoyPart mapping in live environment only. Preserve old OS until coursework complete and explicit authorization; new backup and verified storage plan required before reclaiming space.

## Functional evidence (reported)

C++/CMake/Ninja, Python venv, ROS C++ package and publisher, ROS Python runtime, RViz NVIDIA context, Gazebo world/physics/interactive renderer/headless EGL/camera/clock, ROS camera and lidar bridges, simulated time, image consumption/inspection, ROS pause/resume, SDFormat validation, native Gazebo C++ linking, Blender Python/EEVEE/Cycles CPU/CUDA/OptiX/headless scripted 1080p animation, CPU/NVENC H.264, NVENC HEVC, NVDEC H.264/HEVC, AAC/MP4, Git/LFS restoration and concurrent ROS/Gazebo were reported PASS. No NVIDIA kernel errors or failed Ubuntu 26.04 services in captured workload checks.

Operator-confirmed rather than captured evidence: final VS Code update setup, documentation/interface acceptance, concurrent rendering completion, final repo cleanup, coursework functionality, Windows boot and return to Ubuntu 26.04. Blender install checksum transcript not retained. Native Gazebo Python bindings not fully verified. CUDA driver compatibility 13.2 does not mean CUDA toolkit installed. Repo restored at CDR commit `d4adf4793fc6e64bcb22f74cd9ec4c7a45c82485` on `initial-design`; no setup commits.

## Diagnostic performance, not production benchmarks

| Test | Reported measurement |
|---|---|
| Simple Gazebo world | 1 ms physics step, ~1,000 Hz, real-time factor ~1.0; ~15 min simulated time (not endurance test) |
| Headless camera / lidar | 320×240 RGB8, ~30.3 Hz, 230,400 bytes/image; 640 lidar measurements |
| Cycles CPU / CUDA / OptiX, 960×540, 64 samples | End-to-end 3.708 / 1.373 / 1.352 s; internal 3.128 / 0.393 / 0.360 s; no adaptive sampling or denoising |
| OptiX animation | 24 frames, 1080p/24 FPS, 32 samples, 29 s (~1.21 s/frame), 36 MiB PNGs, 51°C after render |
| 1-second video encoding | CPU H.264 0.384 s/343 KiB; NVENC H.264 0.673 s/987 KiB; NVENC HEVC 0.616 s/781 KiB; quality settings not equivalent |
| Concurrent GPU workload | average/max temp 45.26/55°C; utilization 48.35/79%; allocation 1,261/1,867 MiB; power 117.01/198.94 W; camera ~30.14 Hz; real-time factor ~1.0 |

At diagnostic PNG sizes, 15 minutes at 24 FPS would occupy ~31.6 GiB for one frame sequence. This is an illustrative extrapolation, not a production storage estimate. No final rendering resolution, frame rate, encoding quality, endurance or simultaneous GPU workload limits established.

## Open issues and ownership

| ID | Finding | Owner / disposition |
|---|---|---|
| PLAT-ISSUE-001 | Pre-existing Ubuntu 22.04 Discord AppArmor ABI/profile failure; AppArmor enabled | 01; deferred, no security profiles disabled |
| PLAT-ISSUE-002 | EGL alternate-device probing warnings; NVIDIA output works | 01/11 monitor |
| PLAT-ISSUE-003 | Interactive Gazebo fixed-function material exceptions | 06 test actual assets |
| PLAT-ISSUE-004 | Demo image and calibration frame IDs differ | 06/11 check actual cameras against ICD-001 |
| PLAT-ISSUE-005 | Native Gazebo Python bindings not verified | 03 investigate only if needed |
| PLAT-ISSUE-006 | Full model, long render, storage and concurrent production scale untested | 08/09/11 benchmark |
| PLAT-ISSUE-007 | Evidence completeness / operator-confirmed checks | 11 preserve distinction |
| PLAT-ISSUE-008 | Production color and audio/encoding standards not established | 08/09 define and verify |

Master Architecture accepts the platform for initial implementation, with these issues non-blocking at this phase. This is not V1 release acceptance or a validation of Mr. Robot itself. No upgrade or storage operation authorized. Role 01 can remain dormant.
