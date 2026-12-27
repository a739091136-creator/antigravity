# KK / KKS Studio Agent — RPC Reference, Verified NPR Recipes & Pitfalls

## 1. All 36 FastMCP Tools & 30 Live Studio HTTP RPCs

HTTP RPC endpoint: `POST http://127.0.0.1:17890/rpc` with `{"method": "<name>", "params": {...}}` (`httpx.Client(trust_env=False)`).

### Core, Scene, Catalog & Wardrobe
| MCP Tool / RPC | Purpose & Key Parameters |
| :--- | :--- |
| `ping` | Health check (`bridge_alive`, `studio_ready`, `assembly_name`, `fps`, `object_count`, `character_count`) |
| `get_scene_state` | Full tree (`id`, `name`, `type`, `visible`, `pos`, `rot`), `camera`, and characters (`17` world bones, `face_forward`, `body_forward`, `expression`) |
| `list_assets` / `search_assets` / `get_asset_db_stats` | Local Python-only tools querying `E:\KK_Agent\data\assets.sqlite` (`13,653` assets, sub-3ms Chinese FTS5; filter `asset_type`, `kk_compatible`, `min_charas`, `max_charas`) |
| `load_or_replace_chara` | Load KK female card (`card_path`, `chara_id`, `replace`, timeout >= `120s`) |
| `load_scene_and_swap_chara` | Load Studio scene (`scene_path`) & swap character(s) (`card_path`, `preserve_pose_and_state`, `keep_scene_outfit`, `auto_show_swapped=True`, timeout >= `180s`) |
| `save_scene` / `reset_scene` | Save current Studio scene PNG or reset workspace |
| `search_studio_catalog` | Search live Studio `30,612` items, `254` maps, and lights (bilingual JP/ZH) |
| `change_map` | Switch active Studio map by `map_no` |
| `spawn_or_update_item` | Spawn catalog item or update existing `item_id` (`visible`, `pos`, `rot`, `scale`, `color`) |
| `attach_item_to_chara` | Attach item to character bone (`left_hand`, `right_hand`, `head`, `waist`, `back`) |
| `get_chara_wardrobe` / `set_chara_outfit` | Inspect or modify outfit (`all_state`: `"wear"`/`"half"`/`"off"` or `0`/`1`/`3`, per-part states, coordinate slot/card, shoes, accessories) |
| `apply_pose_and_expression` | Apply `.dat` `pose_path`, root `pos`/`rot`/`rot_y`, `fk_bones` (`[{"bone": "head", "rot": [rx,ry,rz], "relative": true}]`), `eyes_ptn`, `eyes_open`, `blink`, `mouth_ptn`, `mouth_open`, `blush`, `eyes_look_ptn`, `neck_look_ptn`, `left_hand_ptn`, `right_hand_ptn` |
| `frame_smart_camera` | Semantic framing (`shot_type`, `azimuth_deg`, `pitch_deg`, `distance`, `target_offset`) OR direct 3D (`cam_pos`, `look_at_pos`, `fov`, `near_clip`) |
| `capture_preview` | GPU `Screencap` render (`width=2560`, `height=1440`, `supersample=2`, `hide_gizmos=True`, `auto_ultra_quality=True`, `auto_focus_dof=True`, `save_path`); auto-scales DoF `maxBlurSize` during 5K SSAA |

### Phase 2.5 5-Layer Visual Engine & NPR Shaders
| MCP Tool / RPC | Purpose & Key Parameters |
| :--- | :--- |
| `list_visual_catalogs` | Live enumeration of `133` LUTs, `45` Ramps, and `130` loaded `MaterialEditor` shaders (`query` filter supported) |
| `inspect_materials` | Dump character/item renderers, categories (`face`, `body`, `hair`, `eyes`, `clothes`, `accessories`), shaders, float/color properties, shadow flags |
| `configure_materials` | Apply `style_preset` (`hoyo_porcelain`, `kkuts_illustration`, `vanilla_plus_glossy`) + granular `edits` (`category`, `material_filter`, `shader`, `colors`, `floats`, `use_tessellation=False`) |
| `get_lighting_and_effects` | Read current `SceneInfo` lighting, PostFX, and spawned lights |
| `configure_lighting_and_effects` | Apply `preset` (`hoyo_amber_interior`, `kkuts_gacha_illustration`, `portrait_soft`, `golden_hour_sunset`, `cyberpunk_neon`, `moonlight_cool`, `dramatic_rim`, `clean_anime`), `chara_light`, `spawn_light`/`spawn_lights` (with `look_at="chara_head"`), `post_effects` (`ace_no`/`lut_name`, `lut2_name`, `ramp_g`/`ramp_name`, Bloom/DoF/AOE/Vignette/Fog/SunShafts/Outline), `deep_post_effects` (`camera_hdr`, `tonemapper`, `exposure`, `dithering`, `bloom_hdr`, `bloom_blur_iterations`, `blur_type="dx11"`, `max_blur_size`, `dx11_bokeh_intensity`, `ao_sample_count="very_high"`, `ao_intensity`, `vignette_intensity`, `chromatic_aberration`), `shadow_settings` (`shadow_custom_resolution`, `shadow_strength`, `shadow_bias`, `shadow_normal_bias`, `shadow_cascade_splits`), `near_clip` |

### Phase 3 Spatial IK, Couple/H Alignment, Quad Workbench & 3D Retargeting
| MCP Tool / RPC | Purpose & Key Parameters |
| :--- | :--- |
| `get_ik_state` | Read kinematic flags (`enable_fk`, `enable_ik`), AdvIK settings, all 13 FinalIK targets (world/local), anatomical anchors (`a_n_dan`, `a_n_kokan`, `a_n_mouth`, `waist_l/r`, etc.), foot sole clearance, active pins, and optional `include_all_fk_bones=True` |
| `configure_kinematics_and_ik` | Switch `mode` (`"fkik"` / `"ik"` / `"fk"` / `"bake_to_fk"`), tune `adv_ik` (`shoulder_rotation`, `fk_hints`, `spine_stiffness`, `auto_resize_ik`), batch-move 13 `ik_targets`, `lean_torso`, `ground_feet`, `clear_pins` |
| `apply_spatial_constraint` | Place `effector` (`right_hand`, `left_hand`, `left_foot`, `right_foot`, `pelvis`) onto `target_body_part`, `target_prop_id` + `prop_anchor`, or `world_pos` using real `BakeMesh`/`MeshFilter` outer surface & normal sampling + downward elbow pole + optional `pin=True` live follow lock |
| `align_couple_contact` | Cross-height dual-character / H alignment (`groin_to_kokan`, `groin_to_ana`, `groin_to_mouth`, `mouth_to_mouth`, `embrace_front`, `embrace_back`, `lap_sit`, or custom dict) + `limb_contacts` + `mutual_gaze` + `pin` |
| `configure_male_chara` | Male Studio appearance (`appearance_mode`: `normal` / `silhouette` / `hidden_body`, `simple_color`, `visible_son`, `son_length`, `siru_preset`: `clear`/`light`/`heavy`) |
| `search_studio_animations` | Bilingual JP/ZH search over `39,868` built-in daily & H animations (`query`, `sex_filter`: `all`/`female`/`male`/`h_only`) with automatic `paired_counterpart` lookup |
| `load_studio_animation` | Load single or paired animations (`group`, `category`, `no`, `partner_*`), freeze at `normalized_time`, and seamlessly convert to editable `KK_FKIK` (`convert_to_fkik=True`) |
| `save_pose_card` | Directly export native binary Studio `.dat` pose card (`UserData/Studio/pose/<pose_name>.dat`) via public `PauseCtrl.FileInfo` (immune to `KK_PoseFolders` CWD patch) |
| `save_couple_pose_pack` / `apply_couple_pose_pack` | Python-only tools saving/reapplying height-independent JSON couple pose packs (`E:\KK_Agent\data\couple_poses\*.json`) that auto-realign across arbitrary new character heights |
| `capture_quad_workbench` | Render 2×2 Main + wall-sliced Ortho Front/Side/Top PNG (`focus`: `full_body`, `upper_body`, `hands`, `couple_contact`, `feet`, `focus_pos`) with 2cm/5cm/10cm world ruler grids, joint crosshairs & distance telemetry |
| `audit_render_quality` | Local Python Dual-Layer QA tool (`image_path`, `ref_card_path`, `chara_id`, `pose_intent`, `fetch_live_state=True`): pixel/anatomy checks + `1920×1080` QA Inspection Board PNG (original card + full render + zoomed face/neck/hand crops) for strict visual critic review |
| `retarget_3d_pose` | Standard Phase 3.5 receiver supporting Mode 1 (`joints_3d` + `coord_system`: `unity`/`smpl`/`opencv`/`blender`) and Mode 2 (`bone_rotations` for KK `cf_j_*`, 30 finger aliases, or Japanese MMD bone names in `local_euler`/`local_quat`/`world_quat`/`mmd_local_quat`) |

---

## 2. Verified Visual Recipes (Reference Script: `E:\KK_Agent\scripts\render_hoyo_npr_showcase.py`)

### Recipe A: Luminous Porcelain Indoor (`hoyo_porcelain` — Star Rail / Goethe Hotel Look)
- **Materials**: `style_preset="hoyo_porcelain"`, `use_tessellation=False`:
  - `face`: `BaseColor="#FFF8F4"`, `1st_ShadeColor="#F3B9B3"`, `2nd_ShadeColor="#E69E9E"`, `1st_ShadeColor_Step=0.36`, `1st_ShadeColor_Feather=0.24`, `HighColor_Power=0.05`, `RimLight_Power=0.22`, `receiveShadows=false`.
  - `body`: `BaseColor="#FFF9F5"`, `1st_ShadeColor="#F4BCB6"`, `2nd_ShadeColor="#E69C9C"`, `Is_SpecularToHighColor=1.0`, `HighColor_Power=0.56`, `RimLight_Power=0.36`, `Ap_RimLight_Power=0.20`.
  - `hair`: automatically upgraded in 1-hop to `xukmi/HairPlus` + `xukmi/HairFrontPlus` (preserves `_Color/_Color2/_Color3` hair dye; tune `ShadowColor`, `SpecularColor="#FFE0D2"`, `rimV=0.34`).
- **PostFX & Deep PostFX**:
  - `ace_no=100041516` (`HS2_Bright`, `ace_blend=0.24`), `ramp_g=100013086` (`Very Slight Anime`), `aoe_color="#F0C0BC"`, `aoe_radius=0.10`, `bloom_intensity=0.68`, `bloom_blur=3.8`, `bloom_threshold=0.62`, `line_width_g=0.10`, `face_normal=True`, `face_shadow=False`.
  - `deep_post_effects`: `camera_hdr=True`, `tonemapper="disabled"` (avoids compressing bright butter-cream walls into tan), `dithering=True`, `bloom_hdr="on"`, `bloom_blur_iterations=4`, `blur_type="dx11"`, `max_blur_size=2.2`, `ao_sample_count="very_high"`, `ao_intensity=0.40`, `ao_downsample=False`.
  - `shadow_settings`: `shadow_custom_resolution=4096`, `shadow_strength=0.52`, `shadow_cascade_splits=[0.05, 0.15, 0.45]`.

### Recipe B: Official Gacha Cel-Illustration (`kkuts_illustration` — Torii / Outdoor / Dramatic Stage)
- **Materials**: `style_preset="kkuts_illustration"`, `use_tessellation=False` (sharper cel feather `0.14–0.16`, cool-rose 2nd shade `#DE96AC`).
- **Lighting & Deep PostFX**:
  - `preset="kkuts_gacha_illustration"`, `auto_spawn_rim=True`, golden directional backlight (`#FFD8A8`, `intensity=0.85`).
  - `ace_no=100041516` (`HS2_Bright`, `ace_blend=0.35`), `ramp_g=100013086`, `bloom_intensity=0.44`, `depth_aperture=0.58`, `depth_focal_size=0.38`.
  - `deep_post_effects`: `camera_hdr=True`, `tonemapper="filmic_aces"`, `exposure=1.25`, `linear_white_point=1.12`, `blur_type="dx11"`, `max_blur_size=5.5`, `near_blur=True`, `dx11_bokeh_intensity=0.72`, `ao_sample_count="very_high"`, `ao_intensity=0.55`, `vignette_intensity=0.14`, `chromatic_aberration=0.65`.
  - `shadow_settings`: `shadow_custom_resolution=8192`, `shadow_strength=0.65`, `shadow_bias=0.004`, `shadow_normal_bias=0.35`, `shadow_cascade_splits=[0.05, 0.15, 0.45]`.

### Key Verified LUT & Ramp IDs (from `list_visual_catalogs`)
- **LUTs (`133` total)**: `100027625` (`なし`), `100041516` (`HS2_Bright`), `100041520` (`HS2_Default`), `100041538` (`HS2_Warm`), `100086273` (`MOD_D`).
- **Ramps (`45` total)**: `100013086` (`Very Slight Anime`), `100027663` (`Layered Slight Sharp 1`), `100054496` (`なめらか＋リムライト`), `100086276` (`アニメ影`).

---

## 3. Verified High-Frequency Assets

- **Sparkle (星穹铁道·花火) Cards**:
  - Primary 68.24 MB KK native (exact geta sandals, ribbons, `xukmi/EyePlus`): `E:\Koikatu\UserData\chara\female\ff737ede-fc7c-44ce-ab8b-3cfe93873c94.png`
  - Zhiyuan 11.43 MB: `E:\Koikatu\UserData\chara\female\Koikatu_F_20240106001735957_花火_鸢.png`
  - Patreon 116.6 MB: `G:\Koatsueaunxcy\Koikatsu.v.1.1.4\UserData\chara\female\花火(patreon).png`
- **Verified Benchmark Scenes**:
  - Belobog Goethe Hotel Room: `G:\Koatsueaunxcy\Koikatsu.v.1.1.4\UserData\Studio\scene\2023_0821_0328_22_390.png`
  - Infinite Red Thousand-Torii Tunnel: `G:\Koatsueaunxcy\Koikatsu.v.1.1.4\UserData\Studio\scene\stage\KKSCENE_013480.png` (corridor centerline `x ≈ -1.25`, open span `x ∈ [-3.15, +0.65]`; hide stray `颜色阴影` / `扇子` when moving character).

---

## 4. 20 Verified Koikatu / Unity 5.6.2 Engine Pitfalls

1. **Clash Proxy Hijack**: Local HTTP calls to `127.0.0.1:17890` fail unless `httpx.Client(trust_env=False)` is set.
2. **Daemon Launch Required**: Launching `CharaStudio.exe` in a normal shell kills it on command exit; always use `IsDaemon: true` with `Start-Process ... -Wait`.
3. **Negative Z Camera Distance**: `Studio.CameraControl` clamps `CameraData.distance` to `[-limitDir, 0]`; always use `new Vector3(0f, 0f, -dist)`.
4. **DynamicBone Settle**: After pose/character changes, `ResetDynamicBoneAll()` + `>= 15` rendered frames prevent ribbon/twintail/skirt spikes.
5. **Eye Pattern Trap**: `eyes_ptn = 0` is open gaze; `eyes_ptn = 1` is closed smiling eyes.
6. **Outfit Off State**: `OCIChar.SetClothesStateAll` uses `0=wear, 1=half, 3=off` (`2` is invalid).
7. **Hidden Stage Placeholders**: Pure stage scenes often hide their placeholder character (`treeNodeObject.visible = false`); always pass `auto_show_swapped=True`.
8. **Never Tessellate Hair (`KKUTShair_Tess`)**: DX11 tessellation creates white sparkle dots on hair UV seams; keep hair non-tessellated.
9. **Hair Dye Preservation**: Koikatu hair colors come from `_Color/_Color2/_Color3` (not baked RGB diffuse). Always pair `KKUTS` skin/clothes with 1-hop `xukmi/HairPlus` & `xukmi/HairFrontPlus` (and `SwapMaterialShaderSafe` snapshots/restores `_Color/_Color2/_Color3/_Color4`).
10. **FK Bone Real Transform**: In `OCIChar.BoneInfo`, `bi.gameObject` is the `"Sphere"` guide gizmo; the real skeleton bone name & `localEulerAngles` live on `bi.guideObject.transformTarget`.
11. **Studio DoF Reflection**: `mainCam.GetComponent("DepthOfField")` returns `null` in KK Studio; fetch the live component via `Studio.SystemButtonCtrl.depthOfField` (`QualityUpgradeHelper.GetStudioDepthOfFieldComponent()`).
12. **Global Rim & Shadow Configs**: Keep `aa2g.kant.rim.remover.cfg` (`Disable Rim Light = false`), `keelhauled.graphicssettings.cfg` (`Optimize in background = false`), and `ShadowSettings.cfg` (`4096`, cascades `0.05/0.15/0.45`).
13. **`FK+IK` Mode Must Disable `BoneGroup.Body` in `FKCtrl`**: `FKCtrl.LateUpdate()` runs after `FullBodyBipedIK.LateUpdate()`; keeping `Body` FK enabled overwrites FinalIK arm/leg poses every frame. Only keep `Neck`, `RightHand`, `LeftHand`, `Hair`, `Breast`, `Skirt` active in FK while IK drives all 5 IK groups.
14. **Read Solved FinalIK Bones After `WaitForEndOfFrame()`**: `yield return null` resumes right after `Animator` and *before* `FullBodyBipedIK.LateUpdate()`, returning stale pre-IK coordinates (~50cm off). Always `yield return new WaitForEndOfFrame()` before reading solved bone transforms or saving poses.
15. **`OCIChar.IKInfo` Local Space & Lip Anchor**: `guideObject.changeAmount.pos` is local to `guideObject.parent` (when `nonconnect=true`) or `targetObject.parent`; always convert world positions via `InverseTransformPoint`. Use `ChaReference.RefObjKey.a_n_mouth` for facial lips (`CORRECT_MOUTH_TARGET` sits near the chest).
16. **Deterministic `.dat` Export**: `KK_PoseFolders` transpiles `PauseCtrl.Save` to a CWD-relative directory; serialize directly with public `new Studio.PauseCtrl.FileInfo(oci).Save(bw)` + `【pose】` v101 header.
17. **KKS Character Cards in KK1**: `【KoiKatuCharaSun】` cards with `Parameter 0.0.6` fail `ChaFile.LoadFile` in KK1 (spawning a bald placeholder). Rewriting the marker to `【KoiKatuChara】` and `Parameter` version in `BlockHeader` to `0.0.5` (same 5-byte length) makes them load natively in KK1 (`CharaCommandHandler.EnsureKkCompatibleCardFile` handles this automatically).
18. **Hair Accessories Swapped to `KKUTShair` Turn Olive-Green**: Upgrading `cat == "accessories"` hair pieces to `KKUTShair` with hardcoded shade overrides shifts brown/black hair dye into dirty olive-green. Always route `isHairAcc` to dye-preserving `xukmi/HairPlus` without overwriting `_Color/_Color2/_Color3`/`ShadowColor` (and use `clean_faithful` + `clean_transparent` as default baseline).
19. **Non-`Body` `fk_bones` Resetting FinalIK Limbs**: Previously `ApplyFkBoneAdjustments` disabled IK and enabled `BoneGroup.Body` FK even when adjusting only `head`/`neck`/`fingers`. Fixed in `PoseExpressionHandler.cs` so hybrid-safe non-`Body` groups update directly without touching FinalIK limbs (still good practice to frame camera & set initial gaze before pinning).
20. **A1 `L0` Pure Native Beats Blind Overrides (CRITICAL)**: High-detail scene cards (e.g. Goethe Hotel A1) ship carefully calibrated `chara_light=[0,0] @ 1.0`, `ace_no=100086273` (`MOD_D @ 0.5`), `ambient_shadow=[0.205, 0.144, 0.144]`, `ambient_shadow_g=1.0`, `ao_intensity=1.0`, `bloom=0.847` (`threshold=0.629`), and 2 room point lights. Blindly resetting LUT to `100027625`, rotating `chara_light` to `[26,-36]`, or raising `ambient_shadow` to pale pink (`#8C646C`) destroys depth/espresso hair/crimson contrast and introduces milky haze. **Always capture pure native `L0` first (zero lighting/material edits) and only apply targeted tweaks when `L0` has a real defect.** (Also avoid stacking yellow fills + `HS2_Bright` `100041516` over neutral grey `Shader Forge/main_hair`, which shifts hair olive-green.)
