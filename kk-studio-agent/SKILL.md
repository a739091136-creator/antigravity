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
- **Live Studio Bridge**: `http://127.0.0.1:17890` (`/ping` and `/rpc`) and global FastMCP server `kk-studio-agent` (35 tools / 30 Studio RPCs in `~/.gemini/config/mcp_config.json`).
  - **CRITICAL (Clash Proxy)**: Always pass `trust_env=False` to `httpx.Client` when calling `http://127.0.0.1:17890`.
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

## 3. Direct Creation Runbook (Phase 2.5 Visual Ceiling)

Default every render request to the **Phase 2.5 5-Layer NPR & 5K→2K Lanczos SSAA** pipeline (RTX 5090 captures `5120×2880 → 2560×1440` in `~0.38s`):

1. **Semantic Asset Search (`13,693` Indexed Assets, 100% Chinese Visual Tags)**:
   - Use MCP `search_assets` (or `E:\KK_Agent\mcp_server\asset_db.py`) to search `146` female cards, `40` KK1-converted male cards (`chara_male`), `651` `.dat` poses, and `12,856` Studio scenes (`kk_compatible=True` filters to `12,772` KK1-native scenes).
   - For built-in daily & paired H animations (`39,868` entries), call `search_studio_animations` + `load_studio_animation(freeze=True, convert_to_fkik=True)`.
   - For live Studio items/maps, call `search_studio_catalog` (`30,612` items + `254` maps, bilingual JP/ZH).
   - **NEVER full-read 100MB+ PNG cards** (`黄泉.png` 187MB, scenes up to 217MB); use `E:\KK_Agent\mcp_server\png_stream_reader.py` first-`IEND` streaming if reading thumbnails.
2. **Scene Load, Character Swap, Male Controls, Spatial IK & Couple/H Alignment (Phase 3)**:
   - Load scene + swap character: `load_scene_and_swap_chara(scene_path=..., card_path=..., auto_show_swapped=True)` (`timeout >= 180s`), or standalone `load_or_replace_chara` (`card_path="default_male"` auto-picks a male card when `sex="male"`).
   - Male appearance controls: `configure_male_chara(appearance_mode="normal"|"silhouette"|"hidden_body", simple_color=..., visible_son=..., son_length=..., siru_preset=...)`.
   - Wear/adjust outfit: `set_chara_outfit(chara_id=cid, all_state="wear")` (`0=wear, 1=half, 3=off`).
   - Spatial surface contact & simultaneous `KK_FKIK + AdvIK`: `configure_kinematics_and_ik(mode="fkik", ground_feet=True)` + `apply_spatial_constraint(effector="right_hand", target_body_part="cheek_r"|"waist_l"|..., target_prop_id=..., sample_mesh_surface=True, pin=True)` (sub-millimeter `0.04–0.05 cm` residual).
   - Cross-height couple/H alignment & reusable packs: `align_couple_contact(primary_contact="groin_to_kokan"|"embrace_front"|"mouth_to_mouth"|..., limb_contacts=[...], mutual_gaze=True, pin=True)` + `save_couple_pose_pack` / `apply_couple_pose_pack` + `save_pose_card` (native `.dat` export) + `retarget_3d_pose` (Phase 3.5 dual-mode 3D receiver).
   - Self-check clipping before 2K capture: `capture_quad_workbench(focus="upper_body"|"couple_contact"|"full_body")` renders a 2×2 Main + wall-sliced Ortho Front/Side/Top PNG with 5cm/10cm ruler grids & joint markers.
3. **5-Layer NPR Material & Lighting Upgrade**:
   - **Materials**: Call `configure_materials(chara_id=cid, style_preset=..., use_tessellation=False)`:
     - `hoyo_porcelain`: luminous Star Rail / Genshin indoor porcelain (`KKUTS` 2-step cel skin/clothes + `xukmi/HairPlus` & `HairFrontPlus` dye-preserving hair + `xukmi/EyePlus` + face/eye `receiveShadows=false`).
     - `kkuts_illustration`: crisp gacha splash-art cel contrast (same safe `xukmi/HairPlus` pairing; never use `KKUTShair_Tess`).
     - `vanilla_plus_glossy`: glossy `xukmi/SkinPlus` + `HairPlus` alternative.
   - **Lighting & Deep PostFX**: Call `configure_lighting_and_effects` (or inspect live `133` LUTs / `45` Ramps / `130` shaders via `list_visual_catalogs`):
     - **High-key warm interiors** (Goethe Hotel / rooms): `tonemapper="disabled"`, `ace_no=100041516` (`HS2_Bright`, blend `0.24`), `ramp_g=100013086` (`Very Slight Anime`), coral-rose AO `#F0C0BC` (`VeryHigh`), 4-pass HDR Bloom, `4096` shadows.
     - **Dramatic outdoor / stage key-visuals** (Torii / sunset / neon): `preset="kkuts_gacha_illustration"`, `tonemapper="filmic_aces"`, `exposure=1.25`, `8192` shadows, `DX11` high-res bokeh (`max_blur_size=5.5`, auto-scaled on 5K capture), golden sun rim backlight.
4. **Camera Framing, 2K SSAA Capture & Mandatory Visual QA**:
   - Frame with `frame_smart_camera` (either semantic `shot_type`/`azimuth_deg`/`distance` or exact 3D `cam_pos` + `look_at_pos` + `fov` + `near_clip=0.03..0.04`).
   - Capture: `capture_preview(width=2560, height=1440, supersample=2, hide_gizmos=True, auto_ultra_quality=True, auto_focus_dof=True, save_path=r"E:\KK_Agent\captures\<name>.png")`.
   - **Mandatory Visual QA**: Always inspect every output PNG via `read_file` before delivering to the user. Check: (a) unobstructed sightline (no foreground pillar/prop blocking face or body), (b) clean porcelain face with zero polygon shadow acne, (c) accurate hair dye with zero green tint or bang sparkle dots, (d) crisp eye focus and natural pose/hand placement.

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
   E:\KK_Agent\.venv\Scripts\pytest.exe -v E:\KK_Agent\tests\test_offline_units.py E:\KK_Agent\tests\test_phase2_units.py E:\KK_Agent\tests\test_phase3_units.py
   ```
5. **Living State Maintenance (Zero Manual Handovers)**: Whenever you add RPCs/MCP tools, fix engine bugs, or complete a phase, automatically update `E:\KK_Agent\HANDOFF.md` and `E:\KK_Agent\README.md` in place, and distill new reusable recipes/pitfalls into this skill (`~/.gemini/config/skills/kk-studio-agent/`).
