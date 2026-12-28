---
name: kk-studio-agent
description: >-
  Use this skill whenever the user asks to render anime/cel-shaded illustrations, scenes, portraits, or storyboards in Koikatu / Koikatsu Sunshine (恋活 / KK / KKS / CharaStudio), search the 13,653-asset visual semantic library (characters, Studio scenes, poses, 30,612 props/maps), swap characters/outfits/poses, tune KKUTS / Vanilla Plus NPR shaders, lighting, LUTs, ACES tonemapping, or DX11 bokeh, or develop/extend the E:\KK_Agent C# hot-reload bridge, FinalIK/pose tools, ComfyUI pipeline, and FastMCP server.
---

# KK / KKS Conversational AI Studio Agent

Execute Koikatu (`KK`, primary) and Koikatsu Sunshine (`KKS`, compatible) conversational creation and engineering tasks directly without requiring any session handover prompt.

## 1. Core Paths & Hard Red Lines

- **Engineering Project Root**: `E:\KK_Agent` (IDE entry workspace `e:\KKS_Agent` routes here).
- **Live Game Install**: `E:\Koikatu` (`CharaStudio.exe`, `123.1 GB` / `10,289` zipmods loaded via `ForStudioScenesLoading`).
- **Secondary Asset Library**: `G:\Koatsueaunxcy\Koikatsu.v.1.1.4\UserData\Studio\scene` & `chara\female` (indexed alongside `E:\Koikatu` in `E:\KK_Agent\data\assets.sqlite`).
- **Python Environment**: `E:\KK_Agent\.venv\Scripts\python.exe` (Python 3.12, `mcp`, `httpx`, `pillow`, `pytest`).
- **Live Studio Bridge**: `http://127.0.0.1:17890` (`/ping` and `/rpc`) and global FastMCP server `kk-studio-agent` (50 tools / 36 Studio RPCs in `~/.gemini/config/mcp_config.json`), plus on-demand RTX 5090 Pose Arena GPU Worker on `http://127.0.0.1:17891` (`workers/pose_arena_worker.py` via ComfyUI Python 3.13 CUDA 13, 90s idle VRAM auto-unload).
  - **CRITICAL (Clash Proxy)**: Always pass `trust_env=False` to `httpx.Client` when calling `http://127.0.0.1:17890` or `http://127.0.0.1:17891`.
- **HARD ISOLATION RED LINE**: **NEVER read, write, edit, or touch `f:\GTA6`**.

## 2. Zero-Handover Startup & Studio Auto-Boot

1. Check bridge health first (via MCP `ping` or Python):
   ```powershell
   E:\KK_Agent\.venv\Scripts\python.exe -c "import httpx; print(httpx.get('http://127.0.0.1:17890/ping', trust_env=False, timeout=3).text)"
   ```
2. If Studio is offline (connection refused), start `CharaStudio.exe` in **daemon mode** (`IsDaemon: true`, otherwise Windows Job Object terminates it when the shell exits):
   ```powershell
   Start-Process -FilePath "E:\Koikatu\CharaStudio.exe" -WorkingDirectory "E:\Koikatu" -Wait
   ```
   Then wait for `studio_ready=true` (~55–75s cold boot for 123 GB mods):
   ```powershell
   E:\KK_Agent\.venv\Scripts\python.exe E:\KK_Agent\scripts\wait_studio_ready.py 180
   ```

## 3. Direct Creation Runbook (Minimalist Clean Baseline + Dual-Layer Strict QA)

Default every render request to the **Phase 3.2 Minimalist Clean Baseline** (`clean_faithful` + `clean_transparent`, matte porcelain skin, faithful original hair dye, zero heavy PostFX bloat; escalate to heavy `hoyo_porcelain` / `kkuts_gacha_illustration` / DX11 bokeh only when the user explicitly requests dramatic/cinematic styling).

1. **Semantic Asset Search & Curated Pool (`13,693` Assets + Top-20 `curated_scenes.json`)**:
   - Check `E:\KK_Agent\data\curated_scenes.json` first for pre-vetted high-detail scenes (`A1–A5` Vintage Euro, `B1–B5` Japanese Courtyard, `C1–C5` Modern Daily, `D1–D5` Intimate/H Suites).
   - Use MCP `search_assets` (or `E:\KK_Agent\mcp_server\asset_db.py`) to search `146` female cards, `40` KK1-converted male cards (`chara_male`), `651` `.dat` poses, and `12,856` Studio scenes (`kk_compatible=True` filters to `12,772` KK1-native scenes).
   - For built-in daily & paired H animations (`39,868` entries), call `search_studio_animations` + `load_studio_animation(freeze=True, convert_to_fkik=True)`.
   - For live Studio items/maps, call `search_studio_catalog` (`30,612` items + `254` maps, bilingual JP/ZH).
   - **NEVER full-read 100MB+ PNG cards** (`黄泉.png` 187MB, scenes up to 217MB); use `E:\KK_Agent\mcp_server\png_stream_reader.py` first-`IEND` streaming if reading thumbnails.
2. **Scene Load, Character Swap, Male Controls, Biomechanical IK & Couple/H Alignment (Phase 3 / 3.2)**:
   - Load scene + swap character: `load_scene_and_swap_chara(scene_path=..., card_path=..., auto_show_swapped=True)` (`timeout >= 180s`), or standalone `load_or_replace_chara` (`card_path="default_male"` auto-picks a male card when `sex="male"`).
   - Male appearance controls: `configure_male_chara(appearance_mode="normal"|"silhouette"|"hidden_body", simple_color=..., visible_son=..., son_length=..., siru_preset=...)`.
   - Wear/adjust outfit: `set_chara_outfit(chara_id=cid, coordinate_slot=0, all_state="wear")` (`0=wear, 1=half, 3=off`; always reset `coordinate_slot=0` when `preserve_pose_and_state=True` might inherit scene slot 5!).
   - Spatial surface contact & simultaneous `KK_FKIK + AdvIK`: `configure_kinematics_and_ik(mode="fkik", ground_feet=True)` + `apply_spatial_constraint(effector="right_hand", target_body_part="cheek_r"|"waist_l"|..., target_prop_id=..., contact_style="rail_palm"|"table_palm"|"chin_prop"|"cheek_caress"|"waist_hug"|"relaxed_hold", elbow_prop_id=..., sample_mesh_surface=True, pin=True)` (anatomical `55°` wrist clamp + `anatomy_audit`).
   - Cross-height couple/H alignment & reusable packs: `align_couple_contact(primary_contact="groin_to_kokan"|"embrace_front"|"mouth_to_mouth"|..., limb_contacts=[...], mutual_gaze=True, pin=True)` + `save_couple_pose_pack` / `apply_couple_pose_pack` + `save_pose_card` (native `.dat` export) + `retarget_3d_pose` / `get_rig_bind_pose`.
   - **Image-to-3D Pose (Standing, Seated/Furniture & Couple) & MMD VMD/VPD Import (Phase 3.5A/B + Adv)**:
     - Replicate any single-person anime illustration or real photo (standing, chair-sitting, cross-legged bed-sitting, or lying): `apply_pose_from_image(image_path=..., chara_id=cid, engine="fusion", seat_on_furniture="auto", furniture_category="auto", fit_fingers=True)` (`engine="fusion"|"multihmr_anny"|"sam3d_body"|"sdpose_ood"|"rtmw3d"`). Automatically detects `standing` vs `seated_chair` vs `seated_surface` vs `lying`, scans horizontal triangle plateaus across composite room `OCIItem`s (`scan_scene_surfaces` -> beds, benches, sofas, chairs with shin-clearance sit-edge scoring), and seats the character flush on furniture (`seat_on_surface`) with floor/mattress foot clamping & lateral/posterior palm-to-surface IK planting.
     - Replicate any two-person / couple interaction photo or illustration: `apply_couple_pose_from_image(image_path=..., primary_chara_id=fid, secondary_chara_id=mid, engine="couple_fusion", auto_spawn_partner=True)` — runs Naver `Multi-HMR Anny` (`multiHMR_672_L_anny.pt`, 163-bone Apache-2.0 body model, ~49ms warm) + `SAM 3D Body` + `SDPose-OOD` in shared 3D camera space, auto-infers interaction type (`embrace_front`, `embrace_back`, `side_by_side` non-cyclic `relaxed_hold` hand-holding, `kiss`, `lap_sit`) and 4-hand outer-mesh contacts, and runs cross-height `align_couple_contact` (`preserve_y=True` for standing height differences). Note: for KK1 male partners, prefer KK1-native head cards like `KK_361383.png` over KKS custom-head cards that lack KK1 head zipmods.
     - Import MMD motions/poses in `<15ms`: `inspect_vmd_timeline` + `import_vmd_pose(vmd_path=..., frame=...)` / `import_vpd_pose(vpd_path=...)`.
     - **Rig & Unity Execution-Order Pitfalls Verified Live**: (1) Never zero right-hand fingers to `Quaternion.identity` (`cf_j_index01_R..little01_R` require native `(0, 180, 180)` pre-rotation and `thumb01_R/L` `(280,90,235)`/`(80,90,55)`), and in T-Pose (`world_quat=identity`) **left-hand fingers point along `-X` local while right-hand fingers point along `+X` local** (`localX = isLeft ? -fingerDir : fingerDir` in `ComputeNaturalHandRotation`, otherwise wrists fold 180° backward); (2) `oci.listBones` skips `cf_j_spine03` and requires `neck_look_ptn=3` (keep `preserve_head_fk=true` during `mutual_gaze` on 3D-retargeted couples); (3) Decouple Stage-1 20-bone body IK from Stage-3 30-finger IK; (4) `KK_FKIK` Harmony patches keep `oci.finalIK.enabled=true` after `ActiveKinematicMode(IK, false)` and `oci.IsFKGroup(Body)` returns `true` even when inactive — use `PoseRetargetHandler.ForcePureFkMode(oci, clearPins)` (`clearPins=false` inside read-only `get_rig_bind_pose`); (5) Unity `Animator.Update()` resets skeleton bones to T-Pose before `AgentBridgeRunner.Update()` / `LateUpdate()` runs — every IK coroutine (`AlignCoupleContact`, `ApplySpatialConstraint`, `ConfigureKinematicsAndIk`) must `yield return new WaitForEndOfFrame()` before `EnsureHybridFkIk`/`ExtractBones`, anchor inter-character `PinConstraint`s to `targetOci.guideObject.transformTarget`, compute `BodyForward` via SO(3)-invariant `Vector3.Cross(RightShoulder - LeftShoulder, (Neck - Pelvis).normalized)`, and preserve custom 30-finger FK (`preserve_finger_fk=true`); (6) For close-overlap couple embraces (`pelv_3d_dist < 0.54m` or `2D IoU >= 0.20`), drive 4-limb poses from `Multi-HMR Anny` (preventing single-person `SAM 3D Body` crop limb-swapping), keep `embrace_front` outer-chest clearance at `5.5–11.5 cm`, clamp `SampleCharaOuterSurface` vertical drift (`±5.5 cm`, excluding head/face/glasses on torso anchors), and route cross-body embrace wraps to `waist_back` so arms pass cleanly under the partner's near armpit; (7) **Asymmetric standing-vs-seated `foot_step`, Penacony room card & Studio cube unit scale**: `apply_couple_pose_from_image(seat_prop_id=...)` supports mixed standing-vs-seated anchors (`preserve_y=True` for standing primary), `contact_style="foot_step"` uses top-down `"lap"` surface raycasting + dynamic ankle-to-sole thickness offset + high-knee pole + `HasActivePin` guard in `GroundCharacterFeet`; pass explicit `seat_world_pos` + `outward_forward` to `seat_on_surface` so the chair's yaw is never overwritten; Studio primitive cube `0/0/1` (`キューブ(通常）`) has base size **`0.1 m`** (not `1.0 m` — scale custom slats/ribbons 10×); for Penacony Dreamscape Hotel VIP Room use **`2024_0301_1330_03_763.png` (86.09 MB)** because `2024_0303_0518_45_218.png` (6.5 MB) lacks the embedded room mesh (`map: None`); `男主.png` needs unmounted `G:\...\男主PlayerBoy.zipmod` (`SrPlayerBoy`), whereas `原神 - 枫原万叶.png`, `原神 - 达达利亚.png`, and `原神 - 迪卢克.png` load cleanly in KK1 (prefer slim-jacket Kazuha/Childe for slatted-chair scenes).
   - Self-check clipping before 2K capture: `capture_quad_workbench(focus="upper_body"|"couple_contact"|"full_body", chara_id=..., partner_chara_id=...)` renders a 2×2 Main + wall-sliced Ortho Front/Side/Top PNG with 5cm/10cm ruler grids & joint markers (automatically excluding hidden characters unless `include_hidden_charas=True`).
3. **PURE NATIVE SCENE & CHARACTER FIRST (GOLDEN RULE — Verified by A1 `L0` vs `L1/L2/L3`)**:
   - **Rule #1 — Do NOT Touch Scene Lighting/PostFX OR Character Materials by Default!** High-detail custom Studio scene cards (like Goethe Hotel A1) already ship with author-tuned lighting, LUTs (e.g. `MOD_D @ 0.5`), `ambient_shadow` (`[0.205, 0.144, 0.144]`), `bloom`, and dead-center front `chara_light=[0, 0] @ 1.0`. Overriding them blindly with `clean_transparent` / `neutral LUT` / high `ambient_shadow` washes out black levels into milky haze and tints cool-grey native hair olive-green!
   - **Default Workflow**: Load scene + swap character (`set_chara_outfit(coordinate_slot=0, all_state="wear")`) → frame & pose → **capture `L0` pure native first** (`auto_ultra_quality=False`, zero `configure_lighting_and_effects`, zero `configure_materials`) → visually inspect!
   - **When to intervene**: ONLY tweak lighting (nudging `chara_light` toward `[0..10, 0]` or adding a subtle fill) or materials (`clean_faithful` / `xukmi/HairPlus`) if the pure native `L0` screenshot actually exhibits a concrete defect (dark face, green hair, broken shader, missing rim) or the user explicitly asks for a different mood.
4. **Camera Framing, 2K SSAA Capture & Dual-Layer Strict Visual QA (MANDATORY)**:
   - Frame with `frame_smart_camera` (either semantic `shot_type`/`azimuth_deg`/`distance` or exact 3D `cam_pos` + `look_at_pos` + `fov` + `near_clip=0.03..0.04`).
   - Capture: `capture_preview(width=2560, height=1440, supersample=2, hide_gizmos=True, auto_ultra_quality=True, auto_focus_dof=False, save_path=r"E:\KK_Agent\captures\<name>.png")`.
   - **Mandatory Dual-Layer QA**:
     1. Run `audit_render_quality(image_path=..., ref_card_path=..., chara_id=cid, pose_intent=..., fetch_live_state=True)` to run deterministic pixel/anatomy checks and generate a `1920×1080` QA Inspection Board PNG (ref card + full render + zoomed face/neck/left-hand/right-hand crops).
     2. For deliverable showcase renders, send the QA Inspection Board to a **fresh independent `research` subagent (`Strict Visual Critic`)** with zero optimistic bias. Rework up to 2–3 rounds if rejected. **Scene auto-upgrade is allowed** when a scene looks cheap; **NEVER silently downgrade/replace a user-named character** — ask the user first.

See [references/rpc-and-visual-recipes.md](./references/rpc-and-visual-recipes.md) for all 23 MCP tool signatures, verified LUT/Ramp IDs, exact showcase recipes (`render_hoyo_npr_showcase.py`), and 12 Koikatu engine pitfalls.

## 4. Zero-Restart C# & MCP Development Runbook

1. **Architecture & Roadmap State**: Before extending C# (`E:\KK_Agent\src\AgentBridge.Shared\`), Python MCP (`E:\KK_Agent\mcp_server\server.py`), or advancing Phase 3 (FinalIK spatial constraints + quad-view cm-ruler workbench) / Phase 4 (MultiPass `ReplacementShader` + ComfyUI), read `E:\KK_Agent\HANDOFF.md`.
2. **`.NET 3.5` (`net35`) Strict Compatibility**: `AgentBridge.Shared` dual-compiles to `KK_AgentBridge.dll` (`net35`, Unity 5.6.2) and `KKS_AgentBridge.dll` (`net46`, Unity 2019.4). NEVER use `string.IsNullOrWhiteSpace` (use `MiniJson.IsBlank`), `Task`, `async/await`, `ConcurrentQueue`, `HttpClient`, `ValueTuple`, or `dynamic`.
3. **Compile & Hot-Reload (~0.2s zero-restart)**:
   ```powershell
   powershell -ExecutionPolicy Bypass -File "E:\KK_Agent\build.ps1"
   ```
   NEVER run `dotnet build` (machine uses VS 2022 BuildTools `MSBuild.exe` with `<FrameworkPathOverride>`).
4. **Unit Tests**:
   ```powershell
   E:\KK_Agent\.venv\Scripts\pytest.exe -v E:\KK_Agent\tests\test_offline_units.py E:\KK_Agent\tests\test_phase2_units.py E:\KK_Agent\tests\test_phase3_units.py E:\KK_Agent\tests\test_phase35_units.py E:\KK_Agent\tests\test_perf_and_memory_units.py
   ```
5. **Living State Maintenance (Zero Manual Handovers)**: Whenever you add RPCs/MCP tools, fix engine bugs, or complete a phase, automatically update `E:\KK_Agent\HANDOFF.md` and `E:\KK_Agent\README.md` in place, and distill new reusable recipes/pitfalls into this skill (`~/.gemini/config/skills/kk-studio-agent/`).
6. **Unity 5.6 `CharaStudio` Tiny-Window / 5K Registry Corruption & Fixed 2K/30FPS Lock**: `CharaStudio` ignores `UserData/setup.xml` and persists whatever client size Windows reports on exit into `HKCU\Software\illusion\Koikatu\CharaStudio`. `KK_AgentBridge` locks `2560×1440` windowed + `30 FPS` (`vSyncCount=0` + `Application.targetFrameRate=30`, enforced **after** any `QualitySettings.SetQualityLevel` call and every 2s via `TickPerformanceWatchdog`), backed by `E:\KK_Agent\scripts\apply_perf_profile.ps1` and Desktop shortcut args `-screen-width 2560 -screen-height 1440 -screen-fullscreen 0`.
7. **Massive VRAM Leaks Fixed (Must Preserve)**:
   - **`KK_Fix_ResourceUnloadOptimizations` 128 GB RAM Trap**: With `Optimize Memory Usage = true` (default threshold 75%), `PlentyOfMemory()` only checks System RAM/Pagefile (23–26% < 75%), completely skipping GPU VRAM reclamation (537 skipped vs 1 executed!). Keep `Optimize Memory Usage = false` on disk and enforced at runtime (static properties on `IllusionFixes.ResourceUnloadOptimizations`).
   - **`KK_MaterialEditor.dll` v3.5.0.2 RenderTexture Leak**: `TextureContainerManager.TextureFromBytes()` converts custom textures into uncompressed `ARGB32` `RenderTexture`s (up to `8192×4096` / 128 MB each) pinned in static `_textureHolder`, while `SceneController.OnSceneLoad` and `MapController.ResetAllList` call `TextureDictionary.Clear()` without `Dispose()` and `MaterialEditorCharaController` lacks `OnDestroy()`. `QualityUpgradeHelper.PurgeOrphanedMaterialEditorTextures()` cross-checks all 3 live `TextureDictionary` owners + active `Renderer.sharedMaterials` before releasing & destroying orphaned RTs (frees ~1.1–1.7 GB per reset!).
   - **Two-Tier Interactive vs. Capture Quality & Read-Only Materials**: Keep interactive viewport lean (`2x MSAA`, `2048` 2-cascade shadows; `ReapplyInteractiveCaps()` after scene loads so embedded `KK_ShadowSettings` extData doesn't restore 4 cascades), boost transiently inside `capture_preview` (`BeginCaptureQualityBoost` / `EndCaptureQualityBoost` in `finally`), and always use `r.sharedMaterials` in read-only inspection (`InspectMaterials`).
   - **Unity 5.6 Mono 2.0 Telemetry Quirks**: `Process.GetCurrentProcess().WorkingSet64` returns `0` (use Win32 `psapi.dll!GetProcessMemoryInfo` P/Invoke) and `Profiler.GetRuntimeMemorySizeLong` returns `0` in non-dev players (fall back to format-based `w*h*bpp*mipmap`).
