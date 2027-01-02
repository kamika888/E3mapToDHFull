# Darkest Hour Engine Modifications & Patch Plans Index

This directory contains architectural documentation, reverse engineering specifications, and binary patch plans for all custom engine modifications introduced compared to the retail release of **Darkest Hour 1.05.2 (checksum TENE)**.

## Folder Layout

| Folder | Contents |
|---|---|
| [`implemented/`](implemented/) | Plans whose binary patches are implemented and bundled in the patcher (Patches 1-59). |
| [`pending/`](pending/) | Planned or proposed changes that are **not** implemented yet. |
| [`archive/`](archive/) | Shelved plans and historical feasibility studies (not part of the patcher). |

All implemented patches are bundled into the automated deployment script [`tools/patch_darkest_hour.bat`](../../tools/patch_darkest_hour.bat). On its first run, the patcher auto-applies patches when `Darkest Hour.exe` matches the pristine v1.05.2 SHA256; later runs show a menu. Runtime toggles live in `db/mod_settings.ini`; patches marked **Automatic** have no configuration key.

Implemented plan documents are named `patch<id>_<name>.md`. A document that covers more than one patch lists each patch id in its name (for example `patch11-12-19-21-22_allied_garrison_ai.md`). Patch extensions use an `ext` suffix (for example `patch46ext_support_defense_division_level.md`).

**Patch 18 Ext** is a graphics feature, not part of STEM. Its hooks are stored in `$PATCH18_CHUNKS` and are applied together with Patch 18.

---

## Implemented Patch Catalog (Patches 1-59)

| Patch # | Feature Name | Configuration / Trigger | Plan Document |
|---|---|---|---|
| **Patch 1** | Peacetime Front Leader Recognition for Human Allies | `[Diplomacy] AllowExpForcesToPlayers` | [`implemented/patch01_unit_control_transfer.md`](implemented/patch01_unit_control_transfer.md) |
| **Patch 2** | Garrison AI Dispatch Hook (`CGarrisonAI::FindAlliedFrontNeedingTroops`) | `AllowExpForcesToPlayers`, `dont_want_exp_forces` | [`implemented/patch02-03_garrison_overseas_dispatch.md`](implemented/patch02-03_garrison_overseas_dispatch.md) |
| **Patch 3** | Garrison AI `dont_want_exp_forces` Check Cave (baseline restore) | Automatic | [`implemented/patch02-03_garrison_overseas_dispatch.md`](implemented/patch02-03_garrison_overseas_dispatch.md) |
| **Patch 4** | Configurable Puppet Trade & Master Veto / Dual Embargo System | `[Diplomacy] AllowPuppetTrade` (0/1/2) | [`implemented/patch04_puppet_trade.md`](implemented/patch04_puppet_trade.md) |
| **Patch 5** | Checksum Sync for `db\mod_settings.ini` | Automatic | [`implemented/patch05_checksum_sync.md`](implemented/patch05_checksum_sync.md) |
| **Patch 6** | Configurable Dynamic Straits System (`db\straits.csv`, `strait` event command) | `[Map] EnableCustomStraits` | [`implemented/patch06_custom_straits.md`](implemented/patch06_custom_straits.md) |
| **Patch 6 Ext** | Black Sea Naval Trade Prohibition (Montreux) | `local_flags = { black_sea_power = 1 }` | [`implemented/patch06ext_black_sea_naval_trade.md`](implemented/patch06ext_black_sea_naval_trade.md) |
| **Patch 7** | Large Address Aware (LAA) Flag (4 GB virtual address space) | Automatic (PE flag) | [`implemented/patch07_large_address_aware.md`](implemented/patch07_large_address_aware.md) |
| **Patch 8** | Scenario Unload Event Deallocation Cave (memory leak fix) | Automatic | [`implemented/patch08_scenario_memory_leak_patch.md`](implemented/patch08_scenario_memory_leak_patch.md) |
| **Patch 9** | Map Tile High-Memory Signed Comparison Fix | Automatic | [`implemented/patch09_map_tile_high_memory_guard.md`](implemented/patch09_map_tile_high_memory_guard.md) |
| **Patch 10** | Silent Events for Player-Controlled Countries | `ENGINE:SILENT_EVENT` trigger marker | [`implemented/patch10_silent_events.md`](implemented/patch10_silent_events.md) |
| **Patch 11** | Allied Territory Garrison AI | `[AI] EnableAlliedGarrison`, `GarrisonLandConnectedMultiplier`, `GarrisonWartimeMultiplier`; `no_foreign_garrison` | [`implemented/patch11-12-19-21-22_allied_garrison_ai.md`](implemented/patch11-12-19-21-22_allied_garrison_ai.md) |
| **Patch 12** | Engine Runtime Version Identifier (`GAME_VERSION` flag) | `[Engine] GameVersion` | [`implemented/patch11-12-19-21-22_allied_garrison_ai.md`](implemented/patch11-12-19-21-22_allied_garrison_ai.md) |
| **Patch 12 Ext** | Non-Persisted Runtime `GAME_VERSION` Flag (skips save serialization so retail detects rollback) | Automatic | [`implemented/patch11-12-19-21-22_allied_garrison_ai.md`](implemented/patch11-12-19-21-22_allied_garrison_ai.md) |
| **Patch 13** | Unit Counter Hover Hit-Test Effective Scale Fix (map scroll crash) | Automatic | [`implemented/patch13_unit_counter_hover_hit_test_scale_fix.md`](implemented/patch13_unit_counter_hover_hit_test_scale_fix.md) |
| **Patch 14** | Discriminative Garrison AI & Formula Config | `[GarrisonAI] EnableDiscriminativeGarrison`, `GarrisonBorderPenalty`, `GarrisonPartisanBonus`, `DistanceWeight` | [`implemented/patch14_discriminative_garrison_assignment.md`](implemented/patch14_discriminative_garrison_assignment.md) |
| **Patch 15** | Strategic Redeployment Garrison Accounting | `[GarrisonAI] EnableStratRedeployGarrison` | [`implemented/patch15-16-43_strategic_redeploy_garrison_count.md`](implemented/patch15-16-43_strategic_redeploy_garrison_count.md) |
| **Patch 16** | Fresh Army Immediate Garrison Recognition | `[GarrisonAI] EnableStratRedeployGarrison` | [`implemented/patch15-16-43_strategic_redeploy_garrison_count.md`](implemented/patch15-16-43_strategic_redeploy_garrison_count.md) |
| **Patch 17** | Configurable & Enhanced AI Nuclear Strike Targeting | `[NuclearAI]` settings, `MinTargetScoreThreshold` | [`implemented/patch17_nuclear_strike_targeting.md`](implemented/patch17_nuclear_strike_targeting.md) |
| **Patch 18** | Front AI Graph Traversal & Salient Evacuation Engine (STEM) | `[FrontAI] EnableEncirclementDefense` and STEM keys; `stem_*` local flags | [`implemented/patch18_front_ai_encirclement_defense.md`](implemented/patch18_front_ai_encirclement_defense.md) |
| **Patch 18 Ext** | Graphics & UI Rendering Performance (Patches A + B) | Automatic | [`implemented/patch18ext_graphics_rendering_performance.md`](implemented/patch18ext_graphics_rendering_performance.md) |
| **Patch 19** | Landlocked Allied/Access Garrison Overseas Transit | `EnableAlliedGarrison` chain | [`implemented/patch11-12-19-21-22_allied_garrison_ai.md`](implemented/patch11-12-19-21-22_allied_garrison_ai.md) |
| **Patch 20** | Offmap Production Trade Date Corruption Fix | Automatic | [`tools/patch_darkest_hour.bat`](../../tools/patch_darkest_hour.bat) (Patch 20) |
| **Patch 21** | Allied Theater Evacuation Mode | `local_flags` `evac_mode`, `evac_rally_prov`, `evac_dest_prov` | [`implemented/patch11-12-19-21-22_allied_garrison_ai.md`](implemented/patch11-12-19-21-22_allied_garrison_ai.md) |
| **Patch 22** | Homeland Emergency, Evac Transport Priority, Phantom Surplus & InvasionAI Floor | `[AI] InvasionMinGarrisonRatio` | [`implemented/patch11-12-19-21-22_allied_garrison_ai.md`](implemented/patch11-12-19-21-22_allied_garrison_ai.md) |
| **Patch 23** | NULL-Safe String Construction Guard (info panel crash) | Automatic | [`tools/patch_darkest_hour.bat`](../../tools/patch_darkest_hour.bat) (Patch 23) |
| **Patch 24** | FrontAI Rebalancing Config, Strict Release, Allied Recapture Guard & Small-Release Round-Up | `[AI] FrontRelease*`, `StrictFrontRelease*`, `GuardAlliedFrontRecapture`, `RoundUpSmallGarrisonRelease`; `local_flag = strict_front_release` | [`implemented/patch24-36_front_ai_rebalancing.md`](implemented/patch24-36_front_ai_rebalancing.md) |
| **Patch 25** | Graph-Based Naval Sea Reachability (`CProvince::CanSeaReach`) | `[AI] EnableGraphSeaReachability` | [`implemented/patch25_naval_sea_reachability.md`](implemented/patch25_naval_sea_reachability.md) |
| **Patch 26** | Immediate Recall of Expeditionary Forces to `no_exp_forces_to` | `[AI] RecallNoExpForcesTo` | [`implemented/patch26_recall_no_exp_forces_to.md`](implemented/patch26_recall_no_exp_forces_to.md) |
| **Patch 27** | Non-Belligerent Province Flip Prevention & Stranded Land Unit Redeployment | `[Engine] FixStrandedNonBelligerentUnits` | [`implemented/patch27_stranded_non_belligerent_units.md`](implemented/patch27_stranded_non_belligerent_units.md) |
| **Patch 28** | Stale Sea-Transport Cancellation & Transport Queue Cap | `[AI] CancelStaleSeaTransport`, `SeaTransportQueueCapMultiplier` | [`implemented/patch28_stale_sea_transport_fix.md`](implemented/patch28_stale_sea_transport_fix.md) |
| **Patch 29** | Clear Stale Attack Missions & Prevent Hourly Movement Oscillation | `[AI] ClearStaleAttackMissions` | [`implemented/patch29_clear_stale_attack_missions.md`](implemented/patch29_clear_stale_attack_missions.md) |
| **Patch 30** | Invasion AI Sizing, Pre-Assault Beach Odds, CAdmiralAI Transport Guard & Audit Logging | `[AI] EnableSmartInvasionSizing`, `Invasion*`, `LogSilentInvasionAborts` | [`implemented/patch30_invasion_ai_sizing_and_logging.md`](implemented/patch30_invasion_ai_sizing_and_logging.md) |
| **Patch 31** | Front AI Strat Redeploy, Cross-Area Front Garrison Fix & Domestic Recapture Guard | `[AI] FrontAILoopAStratRedeploy`, `FixCrossAreaFrontGarrisonOverride`, `GuardDomesticFrontRecapture`, `MinFrontTileDivisions` | [`implemented/patch31_front_ai_sr_and_garrison_front_fix.md`](implemented/patch31_front_ai_sr_and_garrison_front_fix.md) |
| **Patch 32** | Province City Icons Without Capital Requirement | Automatic | [`implemented/patch32_province_city_icons.md`](implemented/patch32_province_city_icons.md) |
| **Patch 33** | Front-Level `province_priorities` Ratio Scaling, Multi-Enemy `max_front_ratios` & Option C Cushion | `[AI] ScaleFrontRatioByProvincePrio`, `FrontPrioScaleMin`/`Max`, `EnableMultiEnemyFrontRatios` | [`implemented/patch33_front_ratio_and_multi_enemy_weighting.md`](implemented/patch33_front_ratio_and_multi_enemy_weighting.md) |
| **Patch 34** | Airfield Icon Offset & City Icon Z-Order | Automatic | [`implemented/patch34_airfield_icon_offset_zorder.md`](implemented/patch34_airfield_icon_offset_zorder.md) |
| **Patch 35** | STEM Allied/Puppet Front Commit, Bottleneck Injection & Retreat Snapshot | `[FrontAI]` STEM settings | [`tools/patch_darkest_hour.bat`](../../tools/patch_darkest_hour.bat) (Patch 35) |
| **Patch 36** | Symmetric Strict Front Release Reinforcement Threshold | `local_flag = strict_front_release` | [`implemented/patch24-36_front_ai_rebalancing.md`](implemented/patch24-36_front_ai_rebalancing.md) |
| **Patch 37** | Air AI TaskForce NULL Pointer Guard | Automatic | [`tools/patch_darkest_hour.bat`](../../tools/patch_darkest_hour.bat) (Patch 37) |
| **Patch 38** | `CIdManager::RemoveById` SEH Dangling-Node Guard | Automatic | [`tools/patch_darkest_hour.bat`](../../tools/patch_darkest_hour.bat) (Patch 38) |
| **Patch 39** | Division Name NULL-String Guard | Automatic | [`tools/patch_darkest_hour.bat`](../../tools/patch_darkest_hour.bat) (Patch 39) |
| **Patch 40** | Home Territory Terrain Combat Bonus & Combat-Tooltip Line | `[Combat] EnableHomeTerrainBonus`, `HomeBonus<Terrain>` | [`implemented/patch40_home_territory_combat_bonus.md`](implemented/patch40_home_territory_combat_bonus.md) |
| **Patch 41** | Paratrooper River-Crossing Assist | `[Combat] EnableParatrooperRiverAssist`, `ParatrooperRiver*` | [`implemented/patch41_paratrooper_river_crossing_assist.md`](implemented/patch41_paratrooper_river_crossing_assist.md) |
| **Patch 42** | Expeditionary Force Post-Transfer Exit & Overseas Repatriation SR Land-Connection Guard | Automatic | [`tools/patch_darkest_hour.bat`](../../tools/patch_darkest_hour.bat) (Patch 42) |
| **Patch 43** | Exclude Locked Armies from Patch 15 & Patch 16 Garrison Accounting | Automatic | [`implemented/patch15-16-43_strategic_redeploy_garrison_count.md`](implemented/patch15-16-43_strategic_redeploy_garrison_count.md) |
| **Patch 44** | Embedded Dummy Leader UAF & Viral Contagion Fix | Automatic | [`tools/patch_darkest_hour.bat`](../../tools/patch_darkest_hour.bat) (Patch 44) |
| **Patch 45** | Save- & SR-Persisted Unit AI Membership | `[AI] PersistUnitAIMembership` | [`implemented/patch45_save_persisted_ai_membership.md`](implemented/patch45_save_persisted_ai_membership.md) |
| **Patch 46** | Front AI `ManageSupportDefense` Bug Fixes & Green Support-Defense Arrows | `[FrontAI] EnableSupportDefenseFix`, `SupportDefense*`; `[Engine] SupportDefenseGreenArrow` | [`implemented/patch46_front_ai_support_defense_fix.md`](implemented/patch46_front_ai_support_defense_fix.md), [`implemented/patch46ext_support_defense_division_level.md`](implemented/patch46ext_support_defense_division_level.md) |
| **Patch 47** | Garrison AI Reserve Mission Assignment | `[GarrisonAI] EnableGarrisonReserveMission` | [`implemented/patch47_garrison_reserves_mission.md`](implemented/patch47_garrison_reserves_mission.md) |
| **Patch 48** | Front AI Loop B Donor Truncation & Empty-Tile Starvation Fix | `[FrontAI] FixFrontAIDonorTruncation` | [`implemented/patch48_front_ai_donor_truncation_fix.md`](implemented/patch48_front_ai_donor_truncation_fix.md) |
| **Patch 49** | Stationary Instant-Join Support Defense & Reserves + Purple Reserves Arrows | `[Engine] SupportDefenseInstantJoin`, `ReservesInstantJoin`, `SupportDefenseStayInPlace`, `ReservesStayInPlace`, `ReservesPurpleArrow`; `[FrontAI]` chain-shift keys | [`implemented/patch49_stationary_support_defense_and_front_stabilization.md`](implemented/patch49_stationary_support_defense_and_front_stabilization.md) |
| **Patch 50** | Air AI Deadlock, Target Filtering, Intel Sampling, `@AIR_*` Priorities & Unsafe Airbase Evacuation | `[AirAI] EnableAirAIFixes` and related keys | [`implemented/patch50_air_ai_fixes.md`](implemented/patch50_air_ai_fixes.md) |
| **Patch 51** | Supplies & Oil IC-Based Stockpile Limit Floor | `[Economy] StockpileLimitModeSupplies`, `StockpileLimitModeOil`, `StockpileLimitICMultiplier` | [`implemented/patch51_stockpile_limit_ic_floor.md`](implemented/patch51_stockpile_limit_ic_floor.md) |
| **Patch 52** | Persist AI Unit Missions Across Savegame Reload | `[AI] PersistAIMissionsOnReload` | [`implemented/patch52_persist_ai_missions_on_reload.md`](implemented/patch52_persist_ai_missions_on_reload.md) |
| **Patch 53** | Neighbor-Province Defense Odds & Stationary `mission = 5/6` Accounting (`.mod` 128 KB -> 192 KB) | `[FrontAI] EnableNeighborDefenseOdds`, `NeighborOdds*` | [`implemented/patch53_front_ai_neighbor_odds_and_stay_accounting.md`](implemented/patch53_front_ai_neighbor_odds_and_stay_accounting.md) |
| **Patch 54** | FrontAI Support-Attack Preservation, Spearhead Allocation & Hour-0 Instant-Join | `[Engine] SupportAttackInstantJoin`; `[FrontAI] EnableSmartSupportAttack`, `SupportAttack*` | [`implemented/patch54_front_ai_smart_support_attack.md`](implemented/patch54_front_ai_smart_support_attack.md) |
| **Patch 55** | FrontAI Shared-Enemy Front Merge, Odds Fixes, Fort Modifiers & Shoulder Auto-Retreat Fix | `[FrontAI] MergeFrontsAcrossSharedEnemy`, `FixLowMaxOrgAttackPenalty`, `FixMultiDirFlankOdds`, `ClearStaleSupportDefense`, `EnableFortOddsModifiers`, `FixRetailShoulderAutoRetreat`; `[Debug] CombatDurationLog` | [`implemented/patch55_front_ai_odds_and_front_merge_fixes.md`](implemented/patch55_front_ai_odds_and_front_merge_fixes.md) |
| **Patch 56** | Airbase Evacuation Fixes, Frontline Airbase Avoidance, `@NUKE_*` Priorities & Overrun Air Unit Mode | `[Engine] OverrunAirUnitMode`; `[AirAI] AirbaseUnsafeCombatProgress`, `FrontlineAirbaseScoreMult`; `@NUKE_PROV:` / `@NUKE_AREA:` / `@NUKE_REG:` | [`implemented/patch56_airbase_evac_nuke_prio_and_overrun_mode.md`](implemented/patch56_airbase_evac_nuke_prio_and_overrun_mode.md) |
| **Patch 57** | Engine Hour-Tick & Render Performance Optimizations (Incremental Map Redraw, P25 345-Slot Cache, GDE `pow()` Cache, List Devirt, `IsNight` Cache, Flat A* Cleanup, `_stricmp` ASCII Fast-Path, Idle-Mouse Render Throttle) | `[Engine] EnableIncrementalMapRedraw`, `MaxSpeedRenderIntervalMs` | [`implemented/patch57_hour_tick_and_render_performance.md`](implemented/patch57_hour_tick_and_render_performance.md) |
| **Patch 58** | Optional Zero-Dependency `dh_perf.dll` Sidecar (Graceful Fallback to Patch 57), Async 32-bit GDI Present (SSE2 RGB565/555->BGRX32 + Cursor Composite), Idle Hover Hit-Test Cache, Fast 8->16 Sprite Blitter, O(1) Shadow List/FindFrom Caches, STEM CSR Adjacency, Full ASCII `_stricmp` + Scoped Unit-Name Set, `CIdManager` 65k Po2 Hash, A\* Inline Comparator, Adjustable Map Scroll Speed & Unfocused Cursor Freeze, Loading Screen Present Hook & Straight Windowed Progress Bar, Windowed Cursor Duplicate Fix | `[Engine] EnablePerfDll`, `EnableAsyncPresent`, `EnableFastHitTest`, `EnableFastSpriteBlit`, `EnableFastListLookup`, `EnableFastStemGraph`, `EnableFastStricmpAndNames`, `EnableFastAStarAndIdHash`, `VerifyShadowLists`, `MouseMapScrollSpeed`, `FreezeCursorWhenUnfocused` | [`implemented/patch58_perf_dll_and_async_present.md`](implemented/patch58_perf_dll_and_async_present.md) |
| **Patch 59** | Multiplayer Experience Grinding Countermeasures (REB XP Mult, Air/Naval Port Strike & Carrier Airbase Strike Mults, Land Battle Balance Scaling, Wing-Normalized Air-Defence Bombing Scaling, Trait-Gain Gate, Mode B Convoy Raiding Pass-Through) | `[Experience]` (`RebelXPMultiplier`, `PortStrikeXPMultiplier`, `NavalAirbaseStrikeXPMultiplier`, `TraitGainMinXPMultiplier`, `EnableCombatBalanceXP`, `EnableAirDefenseXP`, `LogExperienceModifiers`, etc.) | [`implemented/patch59_anti_xp_grind.md`](implemented/patch59_anti_xp_grind.md) |
| **Patch 63** | Collective Attack ORG Withdrawal & Stationary Support Defense Min-ORG Enforcement | `[FrontAI]` (`AttackWithdrawMinOrgRatio`, `AttackWithdrawCollectiveOrg`, `EnforceSupportDefenseMinOrg`) | [`implemented/patch63_collective_attack_org_and_sd_min_org.md`](implemented/patch63_collective_attack_org_and_sd_min_org.md) |
| **Patch 64** | `CInvasionAI` Transport Ping-Pong Deadlock Fix (Loop 1 Sea-Pickup Guard & Loop 2 Staging Reservation) | `[AI] FixTransportPingPong` | [`implemented/patch64_invasion_transport_ping_pong_fix.md`](implemented/patch64_invasion_transport_ping_pong_fix.md) |
| **Patch 65** | Beachhead Unload Tag-3 Clearing & Beachhead Capture Bypass | Automatic (obeys `PersistUnitAIMembership`, `BeachheadMinDivisions`) | [`implemented/patch65_beachhead_tag3_clear_and_capture.md`](implemented/patch65_beachhead_tag3_clear_and_capture.md) |
| **Patch 69** | Hybrid Front AI Distribution Mode (`hybrid` keyword + Global Override & INI Weights) | `[FrontAI] HybridFrontDistributionOverride`, `HybridWeight*` | [`implemented/patch69_hybrid_front_distribution.md`](implemented/patch69_hybrid_front_distribution.md) |
| **Patch 70** | Allied War-Front Garrison Recognition, Strict-Front Overseas Sync & BalanceFronts Allied Integration | `[AI] FixAlliedWarFrontGarrison`, `SyncStrictFrontOverseasLack` | [`implemented/patch70_allied_war_front_garrison.md`](implemented/patch70_allied_war_front_garrison.md) |
| **Patch 72** | Sea-Zone Air Superiority Fix & Proactive Area-Aware Strike Cover (7 hooks, contested sea-zone cap) | `[AirAI] AirSupEmptySeaPenalty`, `AirSupSeaZoneMaxScore`, `AirSupStrikeCover*` | [`implemented/patch72_air_detection_and_sea_air_superiority.md`](implemented/patch72_air_detection_and_sea_air_superiority.md) |

### STEM Phase Documentation (Patch 18 family)

- Phase 1 (Stages 1-5): [`implemented/patch18_stem_strategic_defense.md`](implemented/patch18_stem_strategic_defense.md)
- Phase 2 refinements (Stages 1-6): [`implemented/patch18_stem_phase2_refinements.md`](implemented/patch18_stem_phase2_refinements.md)
- Phase 3 scenario refinements (Stages 1-4): [`implemented/patch18_stem_phase3_scenario_refinements.md`](implemented/patch18_stem_phase3_scenario_refinements.md)
- Phase 4 scenario fixes & GDE: [`implemented/patch18_stem_phase4_scenario_fixes_and_gde.md`](implemented/patch18_stem_phase4_scenario_fixes_and_gde.md)

---

## Pending Plans (Not Implemented)

| Plan | Summary |
|---|---|
| [`pending/plan_invasion_ai_rework.md`](pending/plan_invasion_ai_rework.md) | Invasion AI rework: target-aware embarkation port selection that re-checks `max_staging_distance` and staging ports. Status: Planned / Not Implemented. |

## Archived Documents (Not Part of the Patcher)

| Document | Summary |
|---|---|
| [`archive/plan_wartime_rear_area_cap.md`](archive/plan_wartime_rear_area_cap.md) | Shelved research notes on the retracted `wartime_rear_area_cap` idea; the baseline 3-patch state was restored. |
| [`archive/tech_front_ai_graph_traversal_feasibility.md`](archive/tech_front_ai_graph_traversal_feasibility.md) | Historical feasibility study for graph-based Front AI encirclement defense; superseded by implemented Patch 18 (STEM). |

---

## Automated Deployment

- Mod Root: [`tools/patch_darkest_hour.bat`](../../tools/patch_darkest_hour.bat)
- Game Root: `patch_darkest_hour.bat`
