# Darkest Hour Engine Modifications & Patch Plans Index

This directory contains comprehensive architectural documentation, reverse engineering specifications, and binary patch plans for all custom engine modifications introduced compared to the retail release of **Darkest Hour 1.05.2 (checksum TENE)**.

---

## Patch Catalog & Master Matrix

| Patch # | Feature Name | Primary Call Site / Hook | Code Cave / Target | Config Key (`db/mod_settings.ini`) | Documentation |
|---|---|---|---|---|---|
| **Patch 1** | Peacetime Front Leader Recognition | `0x004CCB2C` (`0x000CCCB6`) | `0x007E2FB3` | `AllowExpForcesToPlayers` | [`plan_unit_control_transfer.md`](plan_unit_control_transfer.md) |
| **Patch 2** | Garrison AI Overseas Dispatch | `0x00695593` (`0x00295593`) | `0x007E2FCA` | `AllowExpForcesToPlayers` | [`plan_garrison_overseas_dispatch.md`](plan_garrison_overseas_dispatch.md) |
| **Patch 3** | Garrison AI Rear Area Cap & Cave Restore | `0x006955E5` (`0x002955E5`) | `0x006955E5` (Inline) | N/A | [`plan_wartime_rear_area_cap.md`](plan_wartime_rear_area_cap.md) |
| **Patch 4** | Configurable Puppet Trade & Master Veto | `0x004A16E9`, `0x004A179F` | `0x007E2DB0` - `0x007E2F90` | `AllowPuppetTrade` | [`plan_puppet_trade.md`](plan_puppet_trade.md) |
| **Patch 5** | Checksum Sync for `mod_settings.ini` | `0x0042E710` (`0x0002E710`) | Inline (72 bytes) | Automatic | [`plan_checksum_sync.md`](plan_checksum_sync.md) |
| **Patch 6** | Configurable Dynamic Straits System | `0x0058444F`, `0x005846B0` | `0x007E4400` / `0x00DC9000` | `EnableCustomStraits` | [`plan_custom_straits.md`](plan_custom_straits.md) |
| **Patch 6 Ext** | Black Sea Naval Trade Prohibition | `0x005FD41C` (`0x001FD41C`) | `0x00DCA100` (.mod cave) | `local_flags = { black_sea_power = 1 }` | [`plan_black_sea_naval_trade.md`](plan_black_sea_naval_trade.md) |
| **Patch 7** | Large Address Aware (LAA) Flag | PE Header `0x00000116` | Characteristics bit `0x20` | N/A (PE Flag) | [`plan_large_address_aware.md`](plan_large_address_aware.md) |
| **Patch 8** | Scenario Unload Event Deallocation Cave | `0x0070287B` (`0x0030287B`) | `0x00DCA000` (.mod cave) | Automatic | [`plan_scenario_memory_leak_patch.md`](plan_scenario_memory_leak_patch.md) |
| **Patch 9** | Map Tile High-Memory Signed Comparison Fix | `0x004DB0C5` (`0x000DB0C5`) | `0x000DB0C5` (Inline 1 byte) | Automatic | [`plan_map_tile_high_memory_guard.md`](plan_map_tile_high_memory_guard.md) |
| **Patch 10** | Silent Events for Player Countries | `0x007123CB` (`0x003123CB`) | `0x00DCA200` (.mod cave) | `flag = "ENGINE:SILENT_EVENT"` | [`plan_silent_events.md`](plan_silent_events.md) |
| **Patch 11** | Allied Territory Garrison AI | `0x0068D8B9`, `0x0068C18E`, `0x00693CBD` | `0x00DCA188` - `0x00DCAF90` | `EnableAlliedGarrison`, `GarrisonLandConnectedMultiplier`, `GarrisonWartimeMultiplier` | [`plan_allied_garrison_ai.md`](plan_allied_garrison_ai.md) |
| **Patch 12** | Engine Version Global Flag (`GAME_VERSION`) | `0x0042EBF9` (`0x0002EBF9`) | `0x00DCAE20` (.mod cave) | `[Engine] GameVersion` | [`plan_allied_garrison_ai.md`](plan_allied_garrison_ai.md) |
| **Patch 13** | Unit Counter Hover Hit-Test Effective Scale Fix | `0x0041714B` (`0x0001714B`) | Inline (73 bytes, no cave) | Automatic | [`plan_unit_counter_hover_hit_test_scale_fix.md`](plan_unit_counter_hover_hit_test_scale_fix.md) |
| **Patch 14** | Discriminative Garrison AI & Formula Config | `0x0068D3B6` (`0x0028D3B6`) | `0x00DC9E50` - `0x00DC9FA0` | `EnableDiscriminativeGarrison`, `DistanceWeight`, `GarrisonBorderPenalty`, `GarrisonPartisanBonus` | [`plan_discriminative_garrison_assignment.md`](plan_discriminative_garrison_assignment.md) |
| **Patch 15** | Strategic Redeployment Garrison Accounting | `0x0068CCEC` (`0x0028CCEC`) | `0x00DCB400` (.mod cave) | `EnableStratRedeployGarrison` | [`plan_strategic_redeploy_garrison_count.md`](plan_strategic_redeploy_garrison_count.md) |
| **Patch 16** | Fresh Army Immediate Garrison Recognition | `0x0068C201` (`0x0028C201`) | `0x00DCB480` (.mod cave) | `EnableStratRedeployGarrison` | [`plan_strategic_redeploy_garrison_count.md`](plan_strategic_redeploy_garrison_count.md) |
| **Patch 17** | Enhanced Nuclear Strike Targeting & Falloff Gate | `0x004A52E0`, `0x0066E270`, `0x0066E3FB` | `0x00DCB500` (.mod cave) | `[NuclearAI]` settings | [`plan_nuclear_strike_targeting.md`](plan_nuclear_strike_targeting.md) |
| **Patch 18** | Front AI Graph Traversal & Strategic Defense (STEM) | `0x005AEDBE`, `0x00682A58`, `0x00682DA5-0x0068526A` (incl. `0x00684474`), `0x00693EE0`, `0x00508FBB-0x005090E2`, `0x0050CD64`, `0x00686010`, `0x004301D7`, `0x005226C1`, `0x00DCAE55` | `0x00DCBAB0-0x00DD3190` (.mod 64 KB cave) | `[FrontAI]` & `[Engine]` settings | [`plan_front_ai_encirclement_defense.md`](plan_front_ai_encirclement_defense.md), [`plan_stem_strategic_defense.md`](plan_stem_strategic_defense.md) (Completed & Validated, Stages 1-5), [`plan_stem_phase2_refinements.md`](plan_stem_phase2_refinements.md) (Completed & Validated, Stages 1-6), [`plan_stem_phase3_scenario_refinements.md`](plan_stem_phase3_scenario_refinements.md) (Stages 1-4 Built), [`plan_stem_phase4_scenario_fixes_and_gde.md`](plan_stem_phase4_scenario_fixes_and_gde.md) (Built & Verified) |
| **Patch 18 Ext** | Graphics & UI Rendering Performance (Patches A + B) | `0x0040FF00`, `0x00409040`, `0x00405B85`, `0x004066F0`, `0x0040671F`, `0x0040674D`, `0x00406160`, `0x0040D787`, `0x00404CA7` | `0x00DD2BB0-0x00DD2EC9` (.mod cave) | Automatic | [`plan_graphics_rendering_performance.md`](plan_graphics_rendering_performance.md) |
| **Patch 24** | FrontAI Rebalancing, Strict Release, Allied Recapture Guard & Optional Small-Release Round-Up | `0x00696935`, `0x00696A10`, `0x00696DCE`, `0x00696B2D`, `0x00696B6D`, `0x00693D37` | `0x00DD6200-0x00DD6636`, `0x00DD66A4-0x00DD66F3` (.mod caves) | `[AI] FrontRelease*`, `StrictFrontRelease*`, `GuardAlliedFrontRecapture`, `RoundUpSmallGarrisonRelease`, `local_flag = strict_front_release` | [`plan_front_ai_rebalancing.md`](plan_front_ai_rebalancing.md) |
| **Patch 25** | Graph-Based Naval Sea Reachability (`CProvince::CanSeaReach`) | `0x004ED600` (`0x000ED600`), `0x00DD6488` | `0x00DD6700-0x00DD6B76` (.mod cave) | `[AI] EnableGraphSeaReachability` | [`plan_naval_sea_reachability.md`](plan_naval_sea_reachability.md) |
| **Patch 26** | Immediate Recall of Exp Forces to `no_exp_forces_to` | `0x00691FC3` (`0x00291FC3`), `0x00DD6817` | `0x00DD6C00-0x00DD6C9B` (.mod cave) | `[AI] RecallNoExpForcesTo` | [`plan_recall_no_exp_forces_to.md`](plan_recall_no_exp_forces_to.md) |
| **Patch 31** | Front AI Strat Redeploy, Cross-Area Front Garrison Fix & Domestic Recapture Guard | `0x0068416F`, `0x0068439D`, `0x0068C899`, `0x00694851`, `0x00694955`, `0x00695FF4` | `0x00DD8500-0x00DD890B` (.mod cave) | `[AI] FrontAILoopAStratRedeploy`, `FixCrossAreaFrontGarrisonOverride`, `GuardDomesticFrontRecapture` | [`plan_front_ai_sr_and_garrison_front_fix.md`](plan_front_ai_sr_and_garrison_front_fix.md) |
| **Patch 32** | Province City Icons Without Capital Requirement | `0x004E4FE0`, `0x004E50C9`, `0x004E511E`, `0x004E51A7` | `0x00DD8A00-0x00DD8A8C`, `0x00DD8D30-0x00DD8D94` (.mod caves) | Automatic | [`plan_province_city_icons.md`](plan_province_city_icons.md) |
| **Patch 33** | Front-Level `province_priorities` Ratio Scaling, Multi-Enemy `max_front_ratios` & Option C Cushion | `0x00696702`, `0x00696871`, `0x00696AB6`, `0x00DD6580`, `0x00DD87D7`, `0x00DD64B2`, `0x00DD254E`, `0x00DD8B87` | `0x00DD4B80-0x00DD4FF7`, `0x00DD8CB0-0x00DD8FDD` (.mod caves) | `[AI] ScaleFrontRatioByProvincePrio`, `FrontPrioScaleMin`, `FrontPrioScaleMax`, `EnableMultiEnemyFrontRatios` | [`plan_front_ratio_and_multi_enemy_weighting.md`](plan_front_ratio_and_multi_enemy_weighting.md) |
| **Patch 34** | Airfield Icon Offset & City Icon Z-Order | `0x004E56AD`, `0x004E56B5`, `0x004E56C7` | `0x00DD8970-0x00DD89EA` (.mod cave) | Automatic | [`plan_airfield_icon_offset_zorder.md`](plan_airfield_icon_offset_zorder.md) |
| **Patch 40** | Home Territory Terrain Combat Bonus & Combat-Tooltip Line | `0x00500832`, `0x00DD8ED2`, `0x005E6426` | `0x00DD9000-0x00DD9510` (.mod data/caves; `.mod` 64 KB -> 128 KB) | `[Combat] EnableHomeTerrainBonus`, `HomeBonus< Terrain >` | [`plan_home_territory_combat_bonus.md`](plan_home_territory_combat_bonus.md) |
| **Patch 41** | Paratrooper River-Crossing Assist | `0x004C2F86`, `0x00DD9175`, `0x00DD9B88` | `0x00DD9600-0x00DD9CF6` (.mod data/caves) | `[Combat] EnableParatrooperRiverAssist`, `ParatrooperRiverPenaltyReduction`, `ParatrooperRiverStrengthRatio`, `ParatrooperRiverAssistLinear`, `ParatrooperRiverAssistSpan` | [`plan_paratrooper_river_crossing_assist.md`](plan_paratrooper_river_crossing_assist.md) |
| **Patch 50** | Air AI Deadlock, Target Filtering, Intel Sampling, `@AIR_*` TaskForce Priorities & Unsafe Airbase Evacuation | `0x006723B5`, `0x006A9655`, `0x006ACD72`, `0x0066B17B`, `0x0066B194`, `0x006720C8`, `0x0066CBBE`, `0x0066C888`, `0x00DDEE7D` | `0x00DE0000-0x00DE8900` (.mod data/caves/cache) | `[AirAI]` settings | [`plan_air_ai_fixes.md`](plan_air_ai_fixes.md) |

---

## Detailed Plan Summaries

### 1. [Peacetime Front Leader Recognition](plan_unit_control_transfer.md)
Enables human-controlled allied nations to be recognized as Front Leaders during peacetime. Removes the vanilla restriction that prevented human soil from hosting an allied front commander, allowing allied expeditionary forces to transfer operational control to the player on home territory.

### 2. [Garrison AI Overseas Dispatch](plan_garrison_overseas_dispatch.md)
Hooks `CGarrisonAI::FindAlliedFrontNeedingTroops` to permit AI countries (e.g. United Kingdom) to dispatch homeland garrison reserves overseas to defend human allies (e.g. France), while respecting the player's diplomatic refusal toggle (`dont_want_exp_forces`).

### 3. [Garrison AI Wartime Rear Area Cap](plan_wartime_rear_area_cap.md)
Restores and optimizes garrison evaluation logic, capping excessive homeland reserve hoarding during wartime to free up divisions for frontline and overseas theater deployment.

### 4. [Configurable Puppet Trade & Master Veto](plan_puppet_trade.md)
Adds the `AllowPuppetTrade` configuration key with three distinct operational modes:
- `0`: Vanilla master-only trade restriction.
- `1`: Free trade for puppets.
- `2`: Free trade with bilateral Master Veto (puppets respect master trade embargoes, tech embargoes, and war enemies).

### 5. [Checksum Synchronization](plan_checksum_sync.md)
Relocates configuration to `db/mod_settings.ini` and hooks the startup checksum routine (`FUN_0042E3D0`) so any configuration changes alter the four-letter checksum, natively preventing multiplayer desynchronization.

### 6. [Configurable Dynamic Straits System](plan_custom_straits.md)
Replaces the 5 hardcoded vanilla straits with an extensible CSV database (`straits.csv`, up to 64 straits), multi-controller transit checks, a native DHFScript `strait` event command, global flag state persistence, and dynamic natural language UI tooltips.

### 7. [Black Sea Naval Trade Prohibition](plan_black_sea_naval_trade.md)
Enforces the Montreux Convention regime on naval vessel acquisitions in the diplomacy trade interface using Exclusive OR (XOR) logic for nations flagged with `local_flags = { black_sea_power = 1 }`.

### 8. [Large Address Aware (LAA)](plan_large_address_aware.md)
Sets bit `0x0020` in the PE file header, unlocking up to 4 GB of virtual address space on 64-bit systems to eliminate memory exhaustion crashes during heavy scenario loading.

### 9. [Scenario Memory Leak Patch](plan_scenario_memory_leak_patch.md)
Injects an event list deallocation cave at scenario teardown (`0x0070287B`), preventing event and decision memory leaks when returning to the main menu or reloading saves.

### 10. [Map Tile High-Memory Signed Comparison Fix](plan_map_tile_high_memory_guard.md)
Patches the signed comparison branch `JLE` (`7E 02`) to unsigned `JBE` (`76 02`) in `FUN_004dafb0` (`0x004DB0C5`), preventing out-of-bounds pointer underruns in high virtual memory ($\ge 0\text{x}80000000$) from bypassing validation and dereferencing invalid province structures.

### 11. [Silent Events for Player-Controlled Countries](plan_silent_events.md)
Executes scripted maintenance events silently in the background for human players without displaying modal dialog windows or pausing the simulation, using the positive trigger marker `OR = { flag = "ENGINE:SILENT_EVENT" random = 100 }` to ensure 100% graceful dual compatibility with unmodified retail binaries.

### 12. [Allied Territory Garrison AI](plan_allied_garrison_ai.md)
Enables AI countries to station, reinforce, and withdraw troops inside allied and military-access territory based on `country_priorities`, `province_priorities`, and `area_multiplier`. Implements a multi-area allied iterator, configurable land-connected and wartime multipliers (`GarrisonLandConnectedMultiplier`, `GarrisonWartimeMultiplier`), destination-aware en-route overland unit counting, foreign surplus capital repatriation, target-aware army distribution and peacetime repatriation filters, and Phase 4 overseas maritime transport dispatch with `CInvasionAI` dangling-pointer protection.

### 13. [Unit Counter Hover Hit-Test Effective Scale Fix](plan_unit_counter_hover_hit_test_scale_fix.md)
Fixes a vanilla access violation at `0x00406100` when scrolling or hovering over unit counters at zoom 1 or higher. The counter hit-test (`0x004170C0`) converted screen offsets to texture coordinates by shifting with the global map zoom (`[0x00A98464]`) instead of the counter's `effective_scale` (`max(0, bias + zoom)`), so it read past the end of the counter sprite surface. Fixed in place by moving `mouseY` into the dead `EBX` register so `EDI` keeps `effective_scale` (12 bytes changed, no code cave).

### 14. [Discriminative Garrison AI & Formula Config](plan_discriminative_garrison_assignment.md)
Resolves the vanilla Garrison AI flaw where combat divisions (e.g., German armor) are assigned to rear anti-partisan duty in the Balkans while Garrison and Militia divisions pile up on hostile borders (e.g., eastern Poland facing the USSR). Hooks candidate scoring in `CGarrisonAI::UpdateGarrisons` (`0x0068D3B6`), applying a soft-lock penalty (`GarrisonBorderPenalty = 50000.0`) on frontline/opposing-alliance borders and an attraction bonus (`GarrisonPartisanBonus = -3000.0`) on partisan revolt risk provinces for Garrison and Militia divisions. Externalizes candidate scoring constants (`DistanceWeight`, `MobileRoughPenalty`, `MobilePlainsBonus`, `MountainBonus`) into `[GarrisonAI]` in `db\mod_settings.ini`.

### 15. [Strategic Redeployment Garrison Accounting](plan_strategic_redeploy_garrison_count.md)
Eliminates the retail engine blind spot where divisions en route via strategic redeployment are completely ignored during garrison requirement calculations in `CGarrisonAI::UpdateGarrisons` (`0x0068CCEC`). Hooks into the incoming troop counter, traversing `CCountry::m_listStrategicRedeployment` (`+0x451C`) and parent `CRootGarrisonAI` armies (`+0x20C`) to count divisions in transit to the target province, preventing perpetual duplicate dispatches and redeployment shuffling. Gated behind `[GarrisonAI] EnableStratRedeployGarrison = 0/1` in `db\mod_settings.ini`.

### 16. [Fresh Army Immediate Garrison Recognition](plan_strategic_redeploy_garrison_count.md)
Hooks `CAreaGarrisonAI`'s province army evaluation loop at `0x0068C201` (`0x00DCB480`), immediately recognizing and counting newly arrived divisions whose `m_pAIController` pointer is `NULL` or points to parent `CRootGarrisonAI`. Completely eliminates the 1-hour garrison deficit glitch where nearby units were erroneously dispatched towards newly arrived provinces before immediately reversing.

### 17. [Enhanced Nuclear Strike Targeting & Falloff Gate](plan_nuclear_strike_targeting.md)
Hooks `CCountry::EvaluateNukeTargetProvince` (`0x004A52E0`) and `CAIPlanAirMarshal::CreateCombatAirMissionPlan` (`0x0066DA10`), externalizing all 6 vanilla targeting constants into `[NuclearAI]` in `db\mod_settings.ini` with a clear separation between additive province weights (`CoreValueWeight`, `DivisionWeight`, `NuclearReactorWeight`, `ProvinceInstallationWeight`, `ResourceWeight`) and total score multipliers (`NonBelligerentOwnerMultiplier`, `AlliedOwnerMultiplier`, `PuppetControllerMultiplier`, `MinorPowerMultiplier`). Introduces configurable controller IC scaling (`ControllerICScalingMode`, `MinorPowerICThreshold`) and a minimum target score falloff gate (`MinTargetScoreThreshold`) evaluated inside `sub_4A52E0` to hold atomic weapons in reserve until high-value strategic targets are within bomber range.

### 18. [Front AI Graph Traversal & Salient Evacuation (STEM)](plan_front_ai_encirclement_defense.md) ([Phase 1 Plan](plan_stem_strategic_defense.md) | [Phase 2 Plan](plan_stem_phase2_refinements.md) | [Phase 3 Plan](plan_stem_phase3_scenario_refinements.md) | [Phase 4 Plan](plan_stem_phase4_scenario_fixes_and_gde.md))
Eliminates the retail `CFrontAI` and combat-retreat blind spots where multi-province salients are ignored by front quota evaluation, replacements march into closing pockets, and pinned or defeated defenders retreat deeper into encirclements. Runs an hourly bounded `K`-hop frontline search (`SalientSearchDepth`) seeded from active fronts and threatened provinces (`UseSupplyDepotsAsCores = 1` supply depots/capitals and allied/military-access traversal via `0x0044A690`), computing Pass-1 Safe BFS, Option C per-province split-node residual max-flow up to `SalientNeckWidthThreshold`, Step 5A/5B corridor cut contraction and Natural Geography gating, dynamic `SalientEvacuationQuota = D_Width * T_Neck * V_Ret`, Step 5C / Pass-2 active evacuation neck holding locks, and Step 5E bottleneck quota aggregation (with Threatened-Shoulder Boost and Threat-Sustaining Neck Floor). Integrates with `CFrontAI::MoveUnitsToFront` (`Hooks 7-11F` reducing evacuating allocations by `1 - Quota`, enforcing raw terrain-free combat parity, holding/reinforcing interior and frontline bottlenecks up to `BottleneckDefenseBoost`, and cleaning injected descriptors before `CAI::UpdateFronts`), manages partial division withdrawal budgets and 4-tier selection with oversized-corps splitting (`0x006AAFF0` / `0x004BE920`, shielded around `0x00681CD0`), and hooks `CLandArmy::SelectRetreatProvince` (`0x00508E10`, `Hooks 12A-12C`) for load-balanced outward combat retreats with `m_LastProvince` bypass on safe exits. Tracks persistent evacuation state and reload resets in `g_pGraphTable` (`0x128000` bytes / `1,184 KB` with `.mod` expanded to `64 KB`), dumps `stem_debug.csv` on save (`0x004301D7`, gated on `Extra debug logs >= 1`), and adds `[Engine]` debugging toggles (`AlwaysShowMovementArrows`, `AutoNoFog`, `AutoShowId`). Phase 2 Stage 1 adds backward-compatible country `local_flags` controls (`stem_evac_modifier`, `stem_no_evac`, `stem_soft_mode`), manual evacuation blacklisting via `front.province_priorities`, and two-stage Loop A/B pre/post-STEM share normalization via `Hook 8D` (`0x00684474`).

### 19. [Graphics & UI Rendering Performance Optimization](plan_graphics_rendering_performance.md)
Eliminates paused UI and rendering frame-rate bottlenecks through **Patch A (`Hooks 15-18D`)** and **Patch B (`Hooks 19-20`)**. Patch A pins the backbuffer (`DAT_00bd1bac`) once across `RenderAll` (`0x0040FF00`) and skips redundant COM `Unlock` calls on `DDSCAPS_SYSTEMMEMORY` (`type == 1`) sprite/counter/terrain surfaces (`0x00409040`), guarded safely at surface destruction (`0x00405B85`), `BltFast` (`0x004066F0`/`0x0040671F`), mode-6 `Blt` (`0x0040674D`), and `LockRaw` (`0x00406160`). Patch B adds viewport-center-relative Pacific-wrap frustum culling to `CArrow::Draw` (`0x0040D787`) and rejects off-screen and zero-area degenerate triangles prior to clamping in `CSurface::DrawTriangle` (`0x00404CA7`). Also documents future options **Patch C** (`FUN_00652570` hover hit-test fast-reject) and **Patch D** (external DirectDraw GPU wrapper such as `cnc-ddraw` or `DDrawCompat`).

### 24. [FrontAI Rebalancing Config, Strict Release, Allied Recapture Guard & Small-Release Round-Up](plan_front_ai_rebalancing.md)
Externalizes `CMilitaryAI::BalanceFrontsAndGarrisons` thresholds (`FrontReleaseRatioMultiplier`, `FrontReleaseRatioAdditive`, `FrontReleaseUseScale`, `FrontMinGarrisonReleaseFloor`, `FrontReinforceRatioMultiplier`) into `[AI]` in `db\mod_settings.ini` with vanilla defaults, adds opt-in `local_flag = strict_front_release` (evaluating `effective_max_front_ratio * StrictFrontReleaseMultiplier` with a `StrictFrontReleaseMaxPerPass` cap per pass), and guards `ManageExpeditionaryForces` (`0x00693D37`) via `GuardAlliedFrontRecapture` so `CGarrisonAI` units on allied frontline provinces are not immediately re-captured into `CFrontAI` when the front is already at or above its reinforcement threshold. The opt-in `RoundUpSmallGarrisonRelease` setting rounds any positive fractional release amount below one up to one before integer conversion.

### 25. [Graph-Based Naval Sea Reachability (`CProvince::CanSeaReach`)](plan_naval_sea_reachability.md)
Replaces vanilla `CProvince::CanSeaReach` (`0x004ED600` -> `0x004ED4E0`) with a lazy, per-`(country, game_hour)` ocean connected-component flood-fill directly invoking `CNavalPathFinder::CanTraverseEdge` (`0x00431F90`) with a clean stack dummy `CNavy`. Ensures invasion target selection, embarkation port selection, transport fleet basin matching, allied overseas dispatch, naval mission reachability, and convoy routing all honor `adj-defs.csv` canals, hostile canal garrisons (e.g. `GER` troops in `DEN`-controlled Copenhagen `294`), custom `db\straits.csv` straits, and disconnected seas. Gated behind `[AI] EnableGraphSeaReachability = 0/1` in `db\mod_settings.ini`.

### 26. [Immediate Recall of Expeditionary Forces to `no_exp_forces_to`](plan_recall_no_exp_forces_to.md)
Hooks `CMilitaryAI::RecallExpeditionaryForces` (`0x00691FC3`) to check `CAI::m_NoExpForcesTo` (`+0xB8`), immediately recalling non-fighting, non-retreating expeditionary armies whenever the recipient tag is added to `no_exp_forces_to` (e.g., for theater evacuations without transferring front leadership). Gated behind `[AI] RecallNoExpForcesTo = 0/1` in `db\mod_settings.ini`.

### 27. [Non-Belligerent Province Flip Prevention & Stranded Land Redeployment](plan_stranded_non_belligerent_units.md)
Prevents non-belligerent province control flip-flopping and strategically redeploys stranded land armies lacking war or military-access rights, while letting expeditionary forces honor their borrower's diplomatic access until returned. Gated behind `[Engine] FixStrandedNonBelligerentUnits = 0/1` in `db\mod_settings.ini`.

### 28. [Stale Sea-Transport Cancellation & Transport Queue Cap](plan_stale_sea_transport_fix.md)
Cancels peaceful `CInvasionAI` sea-transport orders whose targets fell to hostile control (both waiting and embarked, returning embarked fleets safely to port) and caps unembarked `CanSeaTransport` queuing at `SeaTransportQueueCapMultiplier * transports`. Gated behind `[AI] CancelStaleSeaTransport` and `SeaTransportQueueCapMultiplier` in `db\mod_settings.ini`.

### 29. [Clear Stale Attack Missions & Prevent Hourly Movement Oscillation](plan_clear_stale_attack_missions.md)
Clears stale AI land `attack` (`type = 1`) missions when the target is no longer hostile (`0x0050C649`), when `CFrontAI` cancels movement back to the unit's current province (`0x00684166`), or when `CMilitaryAI::MoveUnit` redirects a land unit (`0x006AACB9`), eliminating hourly movement start/cancel org-drain loops. Gated behind `[AI] ClearStaleAttackMissions = 0/1` in `db\mod_settings.ini`.

### 31. [Front AI Strategic Redeployment, Cross-Area Front Garrison Override Fix & Domestic Front Recapture Guard](plan_front_ai_sr_and_garrison_front_fix.md)
Allows `CFrontAI::MoveUnitsToFront` Loop A (`0x0068416F`) and Loop B pass 1 (`0x0068439D`) to use Strategic Redeployment via `CAI::ShouldStrategicRedeploy` when eligible (while keeping STEM salient evacuations on foot), fixes `CGarrisonAI::UpdateGarrisons` (`0x0068C899`) to recognize multi-area fronts spanning the evaluated `CArea` so border areas don't miscount front defenders as `0`, and extends Patch 24's recapture guard to domestic front capture sites (`0x00694851`, `0x00694955`, `0x00695FF4`). Gated behind `FrontAILoopAStratRedeploy`, `FixCrossAreaFrontGarrisonOverride`, and `GuardDomesticFrontRecapture` under `[AI]` in `db\mod_settings.ini`.

### 32. [Province City Icons Without Capital Requirement](plan_province_city_icons.md)
Removes the `Country::GetCapitalProvince` test in `CProvince::Draw` (`0x004E4FE0`), so a province city icon (`city_<provid>.bmp`, resolved through the vanilla `map\Map_X\gfx` search order) is drawn for any province that has the file, not only for its controller's capital. The generic `gfx\map\city.bmp` fallback stays restricted to real capitals and is cached as its own state (`+0x4B0 = 3`) so it can be re-validated against live capital status each frame (`0x00DD8D30`), while provinces without an icon are cached as absent (`+0x4B0 = 2`) so the `fopen()` probes run only once per province.

### 33. [Front-Level `province_priorities` Ratio Scaling & Multi-Enemy Weighted `max_front_ratios`](plan_front_ratio_and_multi_enemy_weighting.md)
Scales each `CFrontAI` front's effective `max_front_ratio` by the clamped average `|province_priorities|` across its provinces (`[FrontPrioScaleMin, FrontPrioScaleMax]`) and computes a multi-enemy `max(enemyDivs, borderProvs)`-weighted `max_front_ratios` on AI-vs-AI fronts across all 5 front-ratio check sites (`BalanceFrontsAndGarrisons` Passes 1-3 plus Patch 24 & Patch 31 recapture guards), pairs this with mode-aware per-enemy sector weighting inside STEM Hook 8D (`0x00DD254E`), and uses Option C (`+ 1.0 * clamp(eff_ratio, 0, 1)`) for the Pass 2 release threshold cushion. Gated behind `[AI] ScaleFrontRatioByProvincePrio` and `EnableMultiEnemyFrontRatios` in `db\mod_settings.ini`.

### 34. [Airfield Icon Offset & City Icon Z-Order](plan_airfield_icon_offset_zorder.md)
Increases the `CProvince::Draw` airfield offset from `City XPos/YPos` in the city-icon case from `+16` (`0x10`) to `+20` (`0x14`) px (`0x004E56AD`, `0x004E56B5`) and hooks the airfield draw call (`0x004E56C7` -> `0x00DD8970`) to re-blit the city icon (`+0x432`) and, when active, the supply icon (`+0x45E`) on top of the airfield.

### 40. [Home Territory Terrain Combat Bonus & Combat-Tooltip Line](plan_home_territory_combat_bonus.md)
Hooks `CDivision::GetCombatValue` (`0x00500832` -> `0x00DD9180`) to multiply a division's combat value by `1 + HomeBonus[terrain]` when it fights inside a NATIONAL (core) province of its own country (`CCountry + 0xE8B2` membership, tested through the container vtable), resolving expeditionary forces to their ORIGIN country via `0x00522770`. `EnableHomeTerrainBonus = 1` additionally requires the country to still control the province (`CProvince + 0x3D8`), which limits the bonus to defenders; `= 2` skips that controller test so attacks into an occupied national province also benefit. The per-terrain values live in a new `[Combat]` section of `db\mod_settings.ini` (`EnableHomeTerrainBonus`, `HomeBonusPlains` ... `HomeBonusUrban`; disabled / all zero by default) and feed the same multiplier chain as the weather and terrain modifiers, so Front AI `en_str` also sees the bonus. The identical condition is appended to the combat tooltip (`0x005E6426` -> `0x00DD9400`) as a `Home Territory: +X.XX` line using `BM_HOME_TERRITORY`, so the bonus is visible in the UI. This patch also expands the `.mod` section from 64 KB to 128 KB (`0x00DD9000` tail).

### 50. [Air AI Deadlock, Target Filtering, Intel Sampling, `@AIR_*` Priorities & Unsafe Airbase Evacuation](plan_air_ai_fixes.md)
Fixes retail `CAirMarshalAI` pathologies under `[AirAI]` in `db\mod_settings.ini` (fully reversible via `EnableAirAIFixes = 0`, which also restores `AirIntelSampleChance = 0.01f`): retires expired State-3 conventional air plans after a 3-hour MP-safe grace window and clears stale neutral `air_superiority` targets (`0x006723B5`), filters neutral land and empty sea zones (preserving contested-sea and invasion air cover) while adding friendly-IC and frontline bonuses (`0x006A9655`), redirects `FUN_006acce0`'s 1% air-intel sampling roll (`0x006ACD72`), parses retail-safe `@AIR_AREA:` / `@AIR_PROV:` / `@AIR_REG:` rules inside `taskforcetype` entries with `AirSupHomeBaseBonus` (`0x0066B17B`, `0x0066B194`, `0x006720C8`), and bypasses `+1.0f` hysteresis and the 24-hour pending-adoption delay when a wing's current airbase becomes unsafe (`0x0066CBBE`, `0x0066C888`).


---

## Automated Deployment

All modifications documented above are compiled into the automated deployment script:
- Mod Root: [`tools/patch_darkest_hour.bat`](../../tools/patch_darkest_hour.bat)
- Game Root: `patch_darkest_hour.bat`
