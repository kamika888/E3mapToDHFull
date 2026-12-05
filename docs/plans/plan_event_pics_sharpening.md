# Event Picture Sharpening Plan

**Scope**: `gfx/events_pics/` — 1,788 BMP files (plus the two template PNGs)  
**Status**: assessment plus three sharpening batches. The first, the pictures
at 200% and up, is committed (`6a6a7b20`): 116 of them are sharpened at half
the planned amounts and 25 were reverted in review because their sources were
too poor to gain from it. The second, the 336 pictures the plan puts at
reference strength, was run at 150%, re-run at 110% after review found it a
little strong, and is committed (`57813ef0`). The third, the 647 pictures at
moderate strength, was run at 120%, re-run at 96% for the same reason, and is
uncommitted. The rest
of the library is untouched. The duplicate cleanup in section 5 only removed
redundant copies.  
**Date**: 2026-12-05

---

## 1. Summary

The library is broadly soft. Measured edge width on the 1,443 photographic
400x232 event pictures has a median of **0.74 px**, which is the same value as
`mobilization_total_generic_old.bmp` — the version you described as somewhat
blurry and worth sharpening. Only 44 pictures measure as crisp as the two
accepted results, while 141 sit clearly beyond them and 647 more are
noticeably soft. Sharpening is worth doing across most of the library, but
at very different strengths.

| Group | Files | Notes |
|---|---|---|
| Event pictures, 400x232 | 1,478 | 1,443 photos + 33 maps/flags/graphics + 2 re-saved since measurement |
| Decision banners, 224x48 | 282 | handled separately, see section 5 |
| Legacy pictures, 344x266 | 19 | `DH76xx` / `55xx` / `70xx` files |
| Interface graphics, 400x116 / 156x116 | 9 | buttons, banner, newspaper background |
| **total** | **1,788** | |

`RMS_Laconia.bmp` and `ersatz_conversion.bmp` were re-saved to 400x232 after the
measurements were taken, so they appear in no tier list.

Excluded from this plan at your request, as interface furniture rather than
event photographs: `economy_growth`, `E3_banner`, `ersatz_conversion`,
`event_mp_control`, `event_mp_control_over`, `events_empty` and `news_paper`.
They carry no recommendation and were not touched.

## 2. Method and calibration

Each picture is measured with an edge-width estimator: for the strongest
0.5% of gradients (structural edges, not grain), the local step height `C`
is divided by the peak gradient `P`. For a step blurred by a Gaussian of
width sigma, `P = C / (sqrt(2*pi) * sigma)`, so `sigma = C / (2.5066 * P)`.
The 20th percentile of that value is reported as **edge sigma** — small is
crisp, large is soft. It is normalised by each edge's own contrast, so a
portrait is not penalised for having less texture than a crowd scene.

The four reference files measure as follows:

| File | Edge sigma | Verdict |
|---|---|---|
| `fra_vichy_regime_old.bmp` | 0.65 | needed sharpening |
| `mobilization_total_generic_old.bmp` | 0.74 | needed sharpening |
| `fra_vichy_regime.bmp` | 0.56 | accepted result |
| `mobilization_total_generic.bmp` | 0.59 | accepted result |

Fitting filter parameters against those two pairs gives the strength used
for the accepted results: **UnsharpMask, radius 0.8, amount 150%,
threshold 0**. Applying exactly that to the two `_old` files reproduces the
sharpened files' acutance (0.63 / 0.57) and contrast-normalised Laplacian
(2.69 / 2.78) almost exactly. All amounts below are in that same percentage
scale, with the radius widened as the source blur gets wider.

One measured ceiling matters for expectations: a single pass moves edge
sigma by roughly **-0.08 to -0.15**, no matter how hard it is pushed. That
matches your two examples (0.74 -> 0.59, 0.65 -> 0.56), which are already
at the practical limit. Sharper-looking results on the heavy tiers are
still possible, but they will not reach 0.58, and pushing the amount higher
only adds halos.

## 3. Proposed tiers

| Amount | Radius | Tier | Pictures | Meaning |
|---|---|---|---|---|
| none | - | No sharpening needed | 44 | edges already as crisp as the accepted references |
| 75% | 0.8 | Light touch | 275 | very slightly soft |
| 120% | 0.8 | Moderate | 647 | noticeably soft, below the level of the two examples |
| 150% | 0.8 | Reference strength | 336 | the strength used for the two accepted examples |
| 200% | 1.2 | Strong | 90 | clearly soft; wide edges need a wider radius |
| 250% | 1.6 | Heavy | 29 | heavily blurred source |
| 300% | 2.0 | Very heavy | 22 | severely blurred / upscaled source |
| | | **total** | **1443** | |

A per-picture pass is in section 4. Grainy and blown-out pictures have
their amount capped (section 5) because sharpening amplifies film grain and
clipping.

The three bottom rows, 141 pictures, were applied at half these amounts after
review: 116 are committed and 25 were reverted. The 150% row was applied at its
planned amount, radius 0.8, which replays the gain of the two accepted examples
almost exactly, then re-run at 110% because 150% read a little strong on review.
The reduced pass keeps about three quarters of that gain. The 120% row was
applied at its planned amount, then re-run at 96% after review found that a
little strong too; it is the batch under review. Section 6 records the three
batches and the measurements.

## 4. Per-picture recommendations

Format: `file` — measured edge sigma. Where the amount was reduced, the
reason follows.

### No sharpening needed — 44 pictures

These already match or beat the accepted references. Leave them alone.

- `Danzig_coup.bmp` — 0.57
- `Hitler_Declares_War.bmp` — 0.59
- `Long_Knives.bmp` — 0.60
- `Memel.bmp` — 0.59
- `Monetary_policy.bmp` — 0.53
- `Pact_of_Steel.bmp` — 0.60
- `Pearl_harbor.bmp` — 0.57
- `Poland_Folds.bmp` — 0.58
- `SCW_Tangier_Restoration.bmp` — 0.56
- `Women_Work.bmp` — 0.47
- `aid_decision_france.bmp` — 0.56
- `baltic_annexation.bmp` — 0.47
- `baltic_mutual_assistance_treaty_lit.bmp` — 0.58
- `cash_and_carry_ussr.bmp` — 0.57
- `ccip_shanghai.bmp` — 0.58
- `diplomatic_campaign.bmp` — 0.56
- `election_den_1938.bmp` — 0.57
- `event_naval_treaty.bmp` — 0.58
- `fra_vichy_regime.bmp` — 0.56
- `ger_2003013_anschluss_austria_1938_historical_photogra.bmp` — 0.47
- `ger_2003044_turkey_rejects_axis_diplomatic_offer_1941_.bmp` — 0.53
- `ger_2003109_forced_swiss_trade_agreement.bmp` — 0.56
- `grand_offensive.bmp` — 0.60
- `greer_incident.bmp` — 0.56
- `hoi2_allied_claims_persia.bmp` — 0.58
- `hoi2_independent_croatia_1941.bmp` — 0.58
- `hoi2_iran_defeated.bmp` — 0.57
- `indo_pak_ceasefire.bmp` — 0.59
- `irish_free_state.bmp` — 0.58
- `join_comintern.bmp` — 0.50
- `lend_lease_ussr.bmp` — 0.56
- `lotta.bmp` — 0.58
- `manhattan_project.bmp` — 0.60
- `mds_barbarossa.bmp` — 0.56
- `mexico_joins_axis.bmp` — 0.60
- `mobilization_total_generic.bmp` — 0.59
- `njm.bmp` — 0.57
- `partisans_western_ukraine_revolt_poster.bmp` — 0.56
- `partition_of_yugoslavia.bmp` — 0.58
- `purge_army.bmp` — 0.60
- `sov_purge3.bmp` — 0.58
- `soviet_japanese_pact.bmp` — 0.58
- `soviet_pressure_baltic.bmp` — 0.59
- `soviet_sanctions_imposed.bmp` — 0.60

### Light touch — 275 pictures

UnsharpMask radius 0.8, amount 75%, threshold 0.

- `nanjing_puppet_revolt.bmp` — 0.68
- `election_bel_1952.bmp` — 0.68
- `fra_equatorial_africa_free_france.bmp` — 0.68
- `partisans_belgrade_liberation.bmp` — 0.68
- `election_ire_1936.bmp` — 0.68
- `nanjing_surrender_ceremony.bmp` — 0.68
- `winter_equipment.bmp` — 0.68
- `western_allies_austria_conference_1955.bmp` — 0.68
- `soviet_congratulates_prc.bmp` — 0.68
- `blue_division_formation.bmp` — 0.68
- `hun_2022009_vienna_award_transylvania.bmp` — 0.68
- `sov_demob_general.bmp` — 0.68
- `SCW_Mexican_Aid_Spain.bmp` — 0.68
- `coup_2500003_arg_ortiz_presidency_1938.bmp` — 0.68
- `lanzhou_road.bmp` — 0.68
- `elas_partisans.bmp` — 0.68
- `coup_2500035_jap_konoe_1937.bmp` — 0.68
- `news_gearing_up_10.bmp` — 0.68
- `election_hol_1939.bmp` — 0.68
- `ger_2003059_turkey_german_diplomatic_negotiations_1941.bmp` — 0.68 — blown highlights
- `soviet_offer_poland.bmp` — 0.68
- `coup_2500012_bol_villarroel_1943.bmp` — 0.68
- `ger_2003017_slovak_republic_1939_hlinka_guard_historic.bmp` — 0.68 — blown highlights
- `treaty_of_glasgow.bmp` — 0.68
- `jap_demands_indochina.bmp` — 0.68
- `election_den_1950.bmp` — 0.68
- `trade_reset.bmp` — 0.68
- `election_ecu_1952.bmp` — 0.68
- `resource_metal.bmp` — 0.68
- `revolution_of_dignity.bmp` — 0.68
- `issue_currency.bmp` — 0.68
- `hoi2_serbian_chetnik_alliance.bmp` — 0.67
- `elser_bomb_plot.bmp` — 0.67
- `ger_2003079_danish_crisis_august_1943_strike_photograp.bmp` — 0.67
- `sov_mob_general.bmp` — 0.67
- `death_john_curtin.bmp` — 0.67
- `japan_china_occupation_costs.bmp` — 0.67
- `coup_2500038_jap_yonai_1940.bmp` — 0.67
- `usa_mob_total.bmp` — 0.67
- `election_usa_1944.bmp` — 0.67
- `polish_forces_east.bmp` — 0.67
- `hoi2_shah_resists_ultimatum.bmp` — 0.67
- `usa_demob_total.bmp` — 0.67
- `ger_2025008_danish_volunteers_waffen_ss_1941_photograp.bmp` — 0.67
- `election_sch_1945.bmp` — 0.67
- `ger_2007042_soviet_invasion_eastern_poland_1939_histor.bmp` — 0.67
- `bevin_signing.bmp` — 0.67
- `japan_siam_bangkok_falls.bmp` — 0.67
- `ger_203102_occupation_norway.bmp` — 0.67
- `french_victory_1954.bmp` — 0.67
- `bundestag_bonn_basic_law_1949.bmp` — 0.67
- `SCW_British_Battalion_Albacete_Cookhouse_1936_37.bmp` — 0.67
- `resignation_bernard_freyberg.bmp` — 0.67
- `coup_2500103_hon_galvez_1949.bmp` — 0.67
- `coup_2500087_uru_baldomir_1938.bmp` — 0.67
- `partisans_athens_liberation.bmp` — 0.67
- `ita_annex_awsa.bmp` — 0.67
- `coup_2500088_uru_amezaga_1943.bmp` — 0.67
- `coup_2500032_hun_lakatos_1944.bmp` — 0.67
- `blitz_bombing.bmp` — 0.67
- `resignation_john_dill.bmp` — 0.67
- `ger_2003003_schuschnigg_austria_1938_historical_photog.bmp` — 0.67
- `partisans_greece_liberation.bmp` — 0.67
- `finnish_morale_falters.bmp` — 0.67
- `election_usa_1936.bmp` — 0.67
- `election_usa_1940.bmp` — 0.67
- `xinjiang_switches_sides.bmp` — 0.67
- `coup_2500060_par_paiva_1937.bmp` — 0.67
- `destroyers_for_bases.bmp` — 0.67
- `burma_road.bmp` — 0.67
- `potsdam_conference_big_three.bmp` — 0.67
- `coup_2500124_per_mossadeq_1951.bmp` — 0.67
- `mds_supplies3.bmp` — 0.67
- `fra_thai_war_defense.bmp` — 0.67
- `ita_conquest_ethiopia.bmp` — 0.67
- `chiang_liangguang_defeat.bmp` — 0.67
- `SCW_Franco_Serrano_Suner_Political_Crisis_1938.bmp` — 0.67
- `July_20_Plot.bmp` — 0.67
- `Italian_Volunteers_Greece.bmp` — 0.67
- `AllDefenseSpec.bmp` — 0.67
- `hoi2_turkish_straits_closure.bmp` — 0.67
- `eth_victory_italy.bmp` — 0.67
- `ccip_mukden.bmp` — 0.67
- `coup_2500039_jap_konoe_new_order_1940.bmp` — 0.66
- `us_mexico_withdrawal.bmp` — 0.66
- `israel_independence_1948.bmp` — 0.66
- `viet_minh_soviet_aid.bmp` — 0.66
- `yanan_rectification.bmp` — 0.66
- `news_gearing_up_2.bmp` — 0.66
- `coup_2500100_egy_free_officers_1952.bmp` — 0.66 — blown highlights
- `Hitler_Mannerheim.bmp` — 0.66
- `japan_singapore_surrender.bmp` — 0.66
- `soviet_reinforcements.bmp` — 0.66
- `election_bur_1952.bmp` — 0.66
- `ger_2003036_hitler_reichstag_speech_1939.bmp` — 0.66
- `join_allies.bmp` — 0.66
- `partisans_hanoi_vietminh_1945.bmp` — 0.66
- `egypt_axis_interest.bmp` — 0.66
- `u87_provisional_government.bmp` — 0.66
- `enemy_at_the_gate.bmp` — 0.66
- `ita_demob_partial.bmp` — 0.66
- `ita_mob_total.bmp` — 0.66
- `japan_anti_comintern_pact_signing.bmp` — 0.66
- `news_economic_sanctions_lifted.bmp` — 0.66
- `Vlassov.bmp` — 0.66
- `empire_strikes_back.bmp` — 0.66
- `signing_north_atlantic_treaty_1949.bmp` — 0.66
- `ind_singapore_ina_formed.bmp` — 0.66
- `baltic_joins_ussr.bmp` — 0.66
- `stalin.bmp` — 0.66
- `mexico_border_crisis.bmp` — 0.66
- `mds_supplies1.bmp` — 0.66 — blown highlights
- `japan_siam_refuses_pressure.bmp` — 0.66
- `death_christian_x.bmp` — 0.66
- `election_fin_1936.bmp` — 0.66
- `rhodes_armistice_1949.bmp` — 0.66
- `sov_purge2.bmp` — 0.66
- `news_territory_recovered_2.bmp` — 0.66
- `SCW_Republican_Currency_Crisis_1937_Peseta.bmp` — 0.66
- `demobilization_people_under_arms_par.bmp` — 0.66
- `liberation_brussels.bmp` — 0.66
- `SCW_1936_Barcelona_Uprising.bmp` — 0.66
- `sov_mob_partial.bmp` — 0.66
- `axis_percentages_agreement.bmp` — 0.66
- `chinese_civil_war_pla.bmp` — 0.66
- `baltic_mutual_assistance_treaty_est.bmp` — 0.66
- `bulgaria_republic_1946.bmp` — 0.66
- `philippines_defeat.bmp` — 0.66
- `japan_pearl_harbor_aftermath.bmp` — 0.66
- `fra_reynaud_cabinet_1940.bmp` — 0.66
- `liangguang_dissention.bmp` — 0.66
- `SCW_Nationalist_Junta_Leadership_1936.bmp` — 0.66
- `early_vietminh_1945.bmp` — 0.66
- `princely_states_accession.bmp` — 0.66 — grainy, blown highlights
- `coup_2500040_jap_tojo_1941.bmp` — 0.66
- `death_joseph_lyons.bmp` — 0.66
- `swedish_volunteers.bmp` — 0.65
- `kim_ilsung_mao_beijing_1954.bmp` — 0.65
- `pro_german_government_romania.bmp` — 0.65
- `German_mobilization.bmp` — 0.65
- `finland_separate_peace_offer.bmp` — 0.65
- `kmt_centralization.bmp` — 0.65
- `world_tension_rising.bmp` — 0.65
- `operation_icebreaker.bmp` — 0.65
- `soviet_surrender_1941.bmp` — 0.65
- `rudolf_hess_flight.bmp` — 0.65
- `ger_2057001_german_occupation_czechoslovakia_1939_hist.bmp` — 0.65 — grainy
- `death_andrew_higgins.bmp` — 0.65
- `Poland_Invasion.bmp` — 0.65
- `election_jap_1956.bmp` — 0.65 — blown highlights
- `ger_2003047_german_diplomatic_campaign_axis_diplomacy_.bmp` — 0.65
- `AOI.bmp` — 0.65
- `syntagma_square_1944.bmp` — 0.65 — grainy
- `hoi2_croatia_italian_protectorate.bmp` — 0.65
- `ger_2788_czechoslovak_border_fortifications_sudeten.bmp` — 0.65
- `assassination_delgado_chalbaud.bmp` — 0.65
- `Italians_Somaliland.bmp` — 0.65
- `resignation_william_slim.bmp` — 0.65
- `hoi2_anglo_iraqi_defeat.bmp` — 0.65
- `continuation_war.bmp` — 0.65
- `mobilization_extended_generic.bmp` — 0.65
- `ccip_shm.bmp` — 0.65
- `polish_army_evacuation.bmp` — 0.65
- `winter_war_outbreak.bmp` — 0.65
- `british_aid_ussr.bmp` — 0.65
- `partisans_manchuria_anti_japanese_united_army.bmp` — 0.65
- `news_peacetime_restored_1.bmp` — 0.65
- `fra_vichy_regime_old.bmp` — 0.65
- `trade_embargo.bmp` — 0.65
- `Fall_Weserubung.bmp` — 0.65
- `ita_alliance_ger.bmp` — 0.65
- `japanese_anti_partisan.bmp` — 0.65
- `lebanon_saeb_sallam_1952.bmp` — 0.65
- `resource_coal.bmp` — 0.65
- `coup_2500101_hai_magloire_1950.bmp` — 0.64
- `ger_2003108_operation_tannenbaum_switzerland_invasion_.bmp` — 0.64
- `ger_2003012_munich_conference_1938_chamberlain_hitler_.bmp` — 0.64
- `hoi2_serbian_nedic_troops.bmp` — 0.64
- `Credit_flow.bmp` — 0.64
- `SCW_Condor_Legion_Return_Berlin_1939.bmp` — 0.64
- `election_hol_1948.bmp` — 0.64
- `coup_2500132_ven_perez_jimenez_1952.bmp` — 0.64 — blown highlights
- `britain_rationing.bmp` — 0.64
- `ita_loyal.bmp` — 0.64
- `ger_2003119_german_troops_polish_border_1939.bmp` — 0.64
- `news_peacetime_restored_8.bmp` — 0.64
- `news_casualties_of_war.bmp` — 0.64
- `ccip_natoff.bmp` — 0.64
- `minister_died.bmp` — 0.64
- `un_security_council_korea_1950.bmp` — 0.64
- `death_claude_swanson.bmp` — 0.64
- `ireland_axis.bmp` — 0.64
- `soviet_supply_party_airdrop.bmp` — 0.64
- `resignation_ian_mackenzie.bmp` — 0.64
- `chinese_expeditionary_force_burma.bmp` — 0.64
- `ger_demob_partial.bmp` — 0.64
- `news_reparations.bmp` — 0.64 — blown highlights
- `coup_2500037_jap_abe_1939.bmp` — 0.64
- `indo_pak_pak_mobilises.bmp` — 0.64
- `prolong_conscription.bmp` — 0.64
- `sov_poland_without_blessing.bmp` — 0.64
- `aid_decision_china.bmp` — 0.64
- `pla_enters_tibet.bmp` — 0.64
- `algerian_independence_celebration_1962.bmp` — 0.64 — grainy
- `bombing_of_yugoslavia.bmp` — 0.63
- `pathet_lao_fighters.bmp` — 0.63
- `coup_2500098_bol_junta_1951.bmp` — 0.63
- `election_jap_1960.bmp` — 0.63 — blown highlights
- `japan_peta_troops.bmp` — 0.63 — grainy
- `mobilization_general_c.bmp` — 0.63
- `election_saf_1959.bmp` — 0.63
- `sino_soviet_pact.bmp` — 0.63
- `Tripartite_pact.bmp` — 0.63
- `german_occupation_romania.bmp` — 0.63
- `SCW_Franco_Hitler.bmp` — 0.63
- `Munich.bmp` — 0.63
- `pitman_act.bmp` — 0.63
- `wunderwaffen.bmp` — 0.63 — blown highlights
- `Wilhelm_II.bmp` — 0.63
- `SCW_May_Days_Barcelona_Lluis_Speaking.bmp` — 0.63 — blown highlights
- `hoi2_british_response_iraq.bmp` — 0.63
- `fra_fezzan_victory.bmp` — 0.63
- `SCW_Basque_Amaiur_Battalion_1937_September_Days.bmp` — 0.63
- `ger_2006100_allied_invasion_norway_1940_historical_pho.bmp` — 0.63
- `air_transport_conversion.bmp` — 0.63
- `election_ire_1948.bmp` — 0.63 — blown highlights
- `ita_ethiopia_new_war.bmp` — 0.63
- `ger_2025004_free_corps_denmark_volunteers_1941_photogr.bmp` — 0.63
- `ita_colonies_warning.bmp` — 0.63
- `equipment_from_storage.bmp` — 0.63 — grainy
- `aid_decision_uk.bmp` — 0.63
- `jap_mob_total.bmp` — 0.62
- `news_gearing_up_8.bmp` — 0.62
- `eastern_collaboration_forces.bmp` — 0.62
- `soviet_opposition_war.bmp` — 0.62
- `ccip_allies.bmp` — 0.62
- `chi_demob_partial.bmp` — 0.62
- `coup_2500077_sal_aguirre_1944.bmp` — 0.62
- `Rhineland.bmp` — 0.62
- `ita_ethiopia_dissent.bmp` — 0.62
- `aid_decision_ussr_british.bmp` — 0.62
- `British_Raj.bmp` — 0.62
- `election_time.bmp` — 0.62
- `anschluss.bmp` — 0.62
- `chi_mob_general.bmp` — 0.62
- `defense_of_yanan.bmp` — 0.62
- `Bank_Run.bmp` — 0.62 — blown highlights
- `fra_darlan_negotiations.bmp` — 0.62
- `greek_royalist_victory_poster.bmp` — 0.62
- `SCW_May_Days_Barcelona_POUM_Barricade_1937.bmp` — 0.62
- `election_ast_1937.bmp` — 0.62
- `bulgaria_surrender2.bmp` — 0.61 — blown highlights
- `ger_2021002_yugoslav_coup_d_etat_march_1941_historical.bmp` — 0.61 — blown highlights
- `vichy_levant_withdraw.bmp` — 0.61
- `Mol_Rib.bmp` — 0.61
- `vichy_levant_reinforce.bmp` — 0.61
- `cash_and_carry.bmp` — 0.61
- `SCW_Balearic_Islands_Occupation.bmp` — 0.61
- `grandi_coup.bmp` — 0.61
- `SCW_Zaragoza_Offensive_1937_Counterfactual_Fall.bmp` — 0.61
- `war_propaganda.bmp` — 0.61
- `election_col_1950.bmp` — 0.61
- `SCW_Soviet_International_Brigades_End.bmp` — 0.61
- `baltic_mutual_assistance_treaty_lat.bmp` — 0.61
- `election_saf_1961.bmp` — 0.61 — blown highlights
- `hungary_axis.bmp` — 0.61
- `Aramco.bmp` — 0.61
- `preemptive_annexation_req.bmp` — 0.61
- `SCW_Vatican_Pope_Pius_XI_1930_Spanish_Intervention.bmp` — 0.61
- `wargames.bmp` — 0.60
- `soviet_no_deal_poland.bmp` — 0.60
- `aid_decision_ussr.bmp` — 0.60
- `election_saf_1947.bmp` — 0.60 — blown highlights
- `RSI.bmp` — 0.60
- `usa_demob_general.bmp` — 0.60

### Moderate — 647 pictures

UnsharpMask radius 0.8, amount 120%, threshold 0. Applied at 96%.

- `ita_demob_total.bmp` — 0.78
- `coup_2500051_nic_somoza_elected_1937.bmp` — 0.78
- `ger_2003053_yugoslav_anti_axis_protest_1941_historical.bmp` — 0.78
- `fra_army_reorganization.bmp` — 0.78
- `japan_singapore_blitz.bmp` — 0.78
- `ger_mob_general.bmp` — 0.78
- `panay_incident.bmp` — 0.78
- `coup_2500089_uru_berreta_1947.bmp` — 0.78
- `bulgaria_axis.bmp` — 0.78
- `ita_greece_accepts.bmp` — 0.78
- `mexico_calles_coup.bmp` — 0.78
- `red_army_defeat_garze.bmp` — 0.78
- `lapland_war.bmp` — 0.78
- `coup_2500091_ven_medina_1941.bmp` — 0.78
- `soviet_counterattack_kursk.bmp` — 0.78
- `vienna_diktat_favors_romania.bmp` — 0.78
- `election_cze_1936.bmp` — 0.78
- `coup_2500021_ecu_glorious_revolution_1944.bmp` — 0.78
- `coup_2500028_gre_papandreou_1944.bmp` — 0.78
- `death_oscar_bolanos.bmp` — 0.78
- `philippine_army_1946.bmp` — 0.78
- `anglo_egyptian_treaty.bmp` — 0.78
- `puppet_intervention.bmp` — 0.78
- `hungary_tildy_resignation_1948.bmp` — 0.78
- `hoi2_montreux_conference.bmp` — 0.78
- `ger_2003070_danish_surrender_9_april_1940_photograph.bmp` — 0.78
- `fra_operation_anton.bmp` — 0.78
- `ccp_manchuria_handover.bmp` — 0.77
- `news_policy_reaction.bmp` — 0.77
- `moscow_evacuation.bmp` — 0.77
- `hoi2_chaco_peace.bmp` — 0.77
- `coup_2500102_hai_magloire_elected_1950.bmp` — 0.77
- `ita_east_africa_disaster.bmp` — 0.77
- `west_austria_salzburg_administration.bmp` — 0.77
- `sinkiang_alliance_shift.bmp` — 0.77 — grainy
- `ita_defeat_north_africa.bmp` — 0.77
- `poland_people_republic_1947.bmp` — 0.77
- `mohammed_v_morocco_1955.bmp` — 0.77
- `fra_demob_general.bmp` — 0.77
- `blue_division_eastern_front.bmp` — 0.77
- `chi_mob_extended.bmp` — 0.77
- `election_eng_1959.bmp` — 0.77
- `japan_pressures_germany_manchukuo.bmp` — 0.77
- `news_peacetime_restored_2.bmp` — 0.77
- `coup_2500020_ecu_1940_election.bmp` — 0.77
- `kmt_northwest_victory.bmp` — 0.77
- `partisans_greece_civil_strife.bmp` — 0.77
- `death_neville_chamberlain.bmp` — 0.77
- `election_chl_1938.bmp` — 0.77
- `hoi2_croatian_volunteers_eastern_front.bmp` — 0.77
- `hoi2_vatican_occupation.bmp` — 0.77
- `ita_invasion_sicily.bmp` — 0.77
- `soviet_withdrawal_xinjiang.bmp` — 0.77
- `coup_2500097_yug_tito_1945.bmp` — 0.77
- `ita_mob_partial.bmp` — 0.77
- `japan_siam_mobilizes.bmp` — 0.77
- `sov_evac_industry.bmp` — 0.77
- `coup_2500128_syr_hinnawi_1949.bmp` — 0.77
- `election_sch_1943.bmp` — 0.77
- `ger_demob_extended.bmp` — 0.77
- `hun_2022014_arrow_cross_coup.bmp` — 0.77
- `election_can_1952.bmp` — 0.77
- `kwantung_army_surrender.bmp` — 0.77
- `mobilization_activate_reserves.bmp` — 0.77
- `afrika_korps.bmp` — 0.77
- `kmt_retreat_taiwan.bmp` — 0.77
- `coup_2500046_lit_soviet_vilnius_1945.bmp` — 0.77
- `control_ajva.bmp` — 0.77
- `polish_peoples_army.bmp` — 0.77
- `liangguang_guangdong_split.bmp` — 0.76
- `soviet_opposition_mobilization.bmp` — 0.76
- `fra_fall_of_paris.bmp` — 0.76
- `Mers-el-Kebir.bmp` — 0.76
- `mobilization_military_recovers.bmp` — 0.76
- `czechoslovakia_socialist_republic_1948.bmp` — 0.76
- `election_dfr_1957.bmp` — 0.76
- `winter_war_end.bmp` — 0.76
- `coup_2500113_irq_midfai_1953.bmp` — 0.76
- `ger_2008014_spanish_blue_division_volunteers_departure.bmp` — 0.76
- `coup_2500026_gre_metaxas_1936.bmp` — 0.76
- `mexico_oil_expropriation.bmp` — 0.76
- `SCW_Falange_Carlists_Common_Parade.bmp` — 0.76
- `hoi2_siam_becomes_thailand.bmp` — 0.76
- `SCW_Franco_Axis.bmp` — 0.76
- `sov_demob_total.bmp` — 0.76
- `polish_repatriation_uk.bmp` — 0.76
- `SCW_Condor_Legion_Bf109A_Aid_Arrival.bmp` — 0.76
- `soviet_airbase_bombed.bmp` — 0.76 — blown highlights
- `export_control_act.bmp` — 0.76
- `news_gearing_up_3.bmp` — 0.76
- `SCW_Valencia_Fall.bmp` — 0.76
- `ccp_xinjiang_sanctuary.bmp` — 0.76
- `coup_2500047_man_manchukuo_1941.bmp` — 0.76
- `ita_greece_occupation.bmp` — 0.76
- `sov_2022016_soviet_hungarian_talks.bmp` — 0.76
- `election_bol_1943.bmp` — 0.76
- `SCW_FRA_Return.bmp` — 0.76
- `the_long_march.bmp` — 0.76
- `election_ire_1937.bmp` — 0.76
- `spanish_neutrality.bmp` — 0.76
- `san_francisco_accords.bmp` — 0.76
- `geneva_conference_1954.bmp` — 0.76
- `flying_tigers.bmp` — 0.76
- `demobilization_end_partial.bmp` — 0.76
- `SCW_Nationalist_Troops_Enter_Madrid_Victory_1939.bmp` — 0.76
- `assassination_reinhard_heydrich.bmp` — 0.76
- `ger_2022008_czechoslovak_army_1938_mobilization_histor.bmp` — 0.76
- `coup_2500099_col_la_violencia_1951.bmp` — 0.76
- `news_military_tradition.bmp` — 0.76
- `partisans_albania_liberation.bmp` — 0.76
- `partisans_algeria_independence_1962.bmp` — 0.76
- `kmt_reinforcements_northwest.bmp` — 0.76
- `election_fin_1939.bmp` — 0.76
- `belgrade_nam_summit_1961.bmp` — 0.76
- `fra_open_city_paris.bmp` — 0.76
- `burma_road_convoy.bmp` — 0.76
- `resignation_werner_von_blomberg.bmp` — 0.76
- `ita_demob_extended.bmp` — 0.76
- `jap_surrender.bmp` — 0.76
- `ita_claims_greece.bmp` — 0.76
- `lend_lease_asia.bmp` — 0.76
- `election_sch_1937.bmp` — 0.76
- `election_ast_1945.bmp` — 0.76
- `hoi2_british_withdrawal_persia.bmp` — 0.76
- `red_army_offensive_1944.bmp` — 0.76
- `partisans_uprising_success_warsaw_1944.bmp` — 0.76
- `partisans_mexico_revolution_presidential_chair_1914.bmp` — 0.76
- `partition_of_korea_38th_parallel.bmp` — 0.76
- `pol_2003065_westerplatte_bombardment_1939.bmp` — 0.75
- `hun_2022007_slovakia_given_to_hungary.bmp` — 0.75
- `election_nzl_1946.bmp` — 0.75
- `tibet_17_point_agreement.bmp` — 0.75
- `korean_war_ceasefire_panmunjom.bmp` — 0.75
- `ger_2003025_molotov_ribbentrop_pact_1939_photog.bmp` — 0.75
- `hoi2_ecuador_rejects_compromise.bmp` — 0.75
- `dutch_capitulation.bmp` — 0.75
- `coup_2500125_per_1953_coup.bmp` — 0.75
- `ger_2003030_german_soviet_boundary_friendship_treaty_1.bmp` — 0.75
- `air_transport_revert.bmp` — 0.75
- `ind_princely_states_integration.bmp` — 0.75
- `battle_of_surabaya_fighters_1945.bmp` — 0.75
- `ger_203104_german_occupation_norway_1940_historical_p.bmp` — 0.75
- `ger_mob_total.bmp` — 0.75
- `ind_liberation_delhi.bmp` — 0.75
- `partisans_france_maquis_1943.bmp` — 0.75
- `mobilization_general_a.bmp` — 0.75
- `partisans_ukraine_soviet_partisan_support_poster_1942.bmp` — 0.75
- `news_military_defeat_minor.bmp` — 0.75
- `partisans_ukraine_upa_1945_card.bmp` — 0.75
- `soviet_declares_war.bmp` — 0.75
- `hoi2_soviet_withdrawal_persia.bmp` — 0.75
- `indonesia_refineries.bmp` — 0.75
- `jap_demob_total.bmp` — 0.75
- `new_fourth_army_incident.bmp` — 0.75 — blown highlights
- `occupier_withdrawal.bmp` — 0.75
- `ger_2001009_operation_wilfred_mining_norwegian_waters_.bmp` — 0.75
- `partisans_kyiv_occupation_1941.bmp` — 0.75
- `ger_2006005_french_volunteers_against_bolshevism_1941_.bmp` — 0.75
- `coup_2500096_yug_subasic_1944.bmp` — 0.75
- `ita_demob_general.bmp` — 0.75
- `china_japan_submission.bmp` — 0.75
- `news_economic_sanctions_imposed.bmp` — 0.75
- `death_harry_hopkins.bmp` — 0.75
- `soviet_forts_destroyed.bmp` — 0.75
- `usa_war_germany_early.bmp` — 0.75
- `sada_abe.bmp` — 0.75
- `resignation_theodor_heuss.bmp` — 0.75
- `aures_freedom_fighters_1954.bmp` — 0.75
- `align_romania.bmp` — 0.75
- `partisans_caucasus_mountainous_republic_leaders.bmp` — 0.75
- `resignation_georgiy_malenkov.bmp` — 0.75
- `handsoff_mode.bmp` — 0.75
- `belgian_capitulation.bmp` — 0.75
- `partisans_ethiopia_arbegnoch_resistance.bmp` — 0.75
- `huayuankou_flood.bmp` — 0.75
- `coup_2500056_pan_police_coup_1941.bmp` — 0.75
- `election_aus_1951.bmp` — 0.75
- `death_lord_tweedsmuir.bmp` — 0.75
- `poland_bierut_reorganization_1952.bmp` — 0.75
- `egypt_fuad_death.bmp` — 0.75
- `PVA_1950.bmp` — 0.75
- `partisans_lithuanian_forest_brothers_1950.bmp` — 0.75
- `death_walter_wever.bmp` — 0.75
- `election_can_1946.bmp` — 0.75
- `resignation_alberts_kviesis.bmp` — 0.75
- `assassination_jfk.bmp` — 0.75
- `invest_infrastructures.bmp` — 0.75
- `british_troops_singapore_surrender.bmp` — 0.75
- `latam_joins_allies.bmp` — 0.75
- `dutch_police_actions_1948.bmp` — 0.75
- `assassination_mahatma_gandhi.bmp` — 0.75
- `SCW_Franco_Falange_Leaders_1937_38_Coup_Cabinet.bmp` — 0.75
- `coup_2500054_pan_arosemena_1936.bmp` — 0.75
- `coup_2500006_arg_peron_1945.bmp` — 0.75
- `align_brazil.bmp` — 0.75
- `cold_war_neutrality.bmp` — 0.75
- `partisans_latvian_1941_resistance.bmp` — 0.75
- `resignation_freeman_thomas.bmp` — 0.75
- `puppet_revolt.bmp` — 0.75
- `sov_demob_extended.bmp` — 0.75
- `adenauer_mccloy_bonn_1952.bmp` — 0.74
- `czechoslovakia_postwar_government_1945.bmp` — 0.74
- `SCW_AntiFalangist_Coup.bmp` — 0.74
- `hoi2_warsaw_home_army_reinforcements.bmp` — 0.74
- `ger_2003029_german_soviet_invasion_poland_1939_histori.bmp` — 0.74
- `britain_eden_resignation_1957.bmp` — 0.74
- `align_spain.bmp` — 0.74
- `supplies_investment.bmp` — 0.74
- `soviet_zone_austria_vienna.bmp` — 0.74
- `hoi2_turkey_montreux_rejected.bmp` — 0.74
- `soviet_invasion_manchuria.bmp` — 0.74
- `Division_Garibaldi.bmp` — 0.74
- `operation_z.bmp` — 0.74
- `election_ast_1958.bmp` — 0.74
- `fra_darlan_funeral.bmp` — 0.74
- `mountain_equipment.bmp` — 0.74
- `mobilization_stockpiles.bmp` — 0.74
- `coup_2500064_pru_prado_1939.bmp` — 0.74
- `coup_2500129_syr_army_parade_1951.bmp` — 0.74
- `hukbalahap_rebel_leaders.bmp` — 0.74
- `union_of_three_armies.bmp` — 0.74
- `SCW_Burgos_Fighting_1936.bmp` — 0.74
- `ita_badoglio_resignation.bmp` — 0.74
- `flying_the_hump.bmp` — 0.74
- `SCW_Calvo_Sotelo_Mortuary_After_Assassination_1936.bmp` — 0.74
- `hoi2_turkish_straits_commerce.bmp` — 0.74
- `japan_nomonhan_incident.bmp` — 0.74
- `usa_mob_extended.bmp` — 0.74
- `hoi2_sweden_german_transit.bmp` — 0.74
- `fra_thai_war.bmp` — 0.74
- `death_wladyslaw_sikorski.bmp` — 0.74
- `british_invasion_of_iceland.bmp` — 0.74
- `foreign_volunteers.bmp` — 0.74
- `election_bel_1947.bmp` — 0.74
- `hun_2022011_entry_into_northern_transylvania.bmp` — 0.74
- `hoi2_warsaw_capitulation.bmp` — 0.74
- `SCW_SPR_Allies.bmp` — 0.74
- `puppet_state.bmp` — 0.74
- `long_march_arrival.bmp` — 0.74
- `ho_sainteny_accord_1946.bmp` — 0.74
- `ger_2022013_operation_margarethe.bmp` — 0.74
- `resignation_vyacheslav_molotov.bmp` — 0.74
- `british_war_cabinet_1941.bmp` — 0.74
- `news_peacetime_restored_5.bmp` — 0.74
- `japan_china_resource_export.bmp` — 0.74
- `neutrality_act_hearings.bmp` — 0.74
- `japan_siam_coup_aftermath.bmp` — 0.74
- `pusan_perimeter_defense_1950.bmp` — 0.74
- `mobilization_total_generic_old.bmp` — 0.74
- `soviet_demands_rejected.bmp` — 0.74
- `coup_2500027_gre_exile_government_1941.bmp` — 0.74
- `japan_february_26_incident.bmp` — 0.74
- `communist_propaganda_peasants.bmp` — 0.74
- `hoi2_malaya_protectorate.bmp` — 0.74
- `polish_government_london.bmp` — 0.74
- `sch_landwehr_divisions.bmp` — 0.74
- `soviet_romanian_peace.bmp` — 0.74
- `eng_demob_extended.bmp` — 0.74
- `mobilization_partial_generic.bmp` — 0.74
- `fra_fleet_seized_italy.bmp` — 0.74
- `SCW_Barcelona_Captured_Francoist_Forces_1939.bmp` — 0.74
- `soviet_war_enthusiasm_wanes.bmp` — 0.74
- `continental_army.bmp` — 0.74
- `coup_2500119_par_frutos_1948.bmp` — 0.74
- `hundred_regiments_railway_sabotage.bmp` — 0.74
- `resignation_milan_stojadinovic.bmp` — 0.74
- `election_bel_1937.bmp` — 0.73
- `death_francis_biddle.bmp` — 0.73
- `syngman_rhee_address_1950.bmp` — 0.73 — blown highlights
- `fra_colonial_loyalty.bmp` — 0.73
- `chungking_victory_parade_1945.bmp` — 0.73
- `austrian_state_treaty_signing_belvedere_1955.bmp` — 0.73
- `suiyuan_escalation.bmp` — 0.73
- `election_bra_1939.bmp` — 0.73
- `coup_2500067_pol_sikorski_exile_1939.bmp` — 0.73
- `partisans_axis_defeat_1945.bmp` — 0.73
- `japan_khalkhin_gol_japanese.bmp` — 0.73
- `fra_paris_protocols.bmp` — 0.73
- `japan_wang_jingwei_treaty.bmp` — 0.73
- `coup_2500078_sal_castaneda_1945.bmp` — 0.73
- `election_fin_1937.bmp` — 0.73
- `election_fin_1948.bmp` — 0.73
- `lebanon_oweini_transition_1951.bmp` — 0.73
- `SCW_Nationalist_Infantry_Madrid_Raid_March_1937.bmp` — 0.73
- `japan_china_peace_overture.bmp` — 0.73
- `ger_2003261_afghanistan_finland_diplomatic_offer_world.bmp` — 0.73
- `coup_2500108_irq_ali_jawdat_1949.bmp` — 0.73
- `election_fra_1952.bmp` — 0.73
- `czechoslovak_reorganization_1953.bmp` — 0.73
- `election_sch_1938.bmp` — 0.73
- `death_andrej_hlinka.bmp` — 0.73
- `viet_minh_chinese_aid.bmp` — 0.73
- `SCW_SPA_Destruction.bmp` — 0.73
- `usa_mob_partial.bmp` — 0.73
- `raid_us_border.bmp` — 0.73
- `coup_2500019_ecu_enriquez_gallo_1937.bmp` — 0.73
- `fra_normandie_niemen.bmp` — 0.73 — blown highlights
- `death_amedeo_aosta.bmp` — 0.73
- `SCW_Seville_San_Marcos_Barricade_1936.bmp` — 0.73
- `soviet_volunteer_group.bmp` — 0.73
- `morale_recovery_generic.bmp` — 0.73
- `boris_death.bmp` — 0.73
- `hoi2_ecuador_defeated.bmp` — 0.73
- `japan_ussr_nap_break_generic.bmp` — 0.73
- `ger_2003071_denmark_german_occupation_1940_photograph.bmp` — 0.73
- `death_oscar_westover.bmp` — 0.73
- `coup_2500000_alb_italian_occupation_1939.bmp` — 0.73
- `partisans_tripoli_liberation_tanks.bmp` — 0.73
- `align_greece.bmp` — 0.73
- `partisans_belarus_shish_detachment_1942.bmp` — 0.73
- `election_swe_1949.bmp` — 0.73
- `panmunjom_armistice_signing_1953.bmp` — 0.73
- `japan_surrender_nanjing.bmp` — 0.73
- `princely_states_treaty.bmp` — 0.73
- `fra_indochina_invasion.bmp` — 0.73
- `partisans_china_eighth_route_laiyuan_1945.bmp` — 0.73
- `coup_2500131_ven_november_coup_1948.bmp` — 0.73
- `pol_2013002_polish_cavalry_sochaczew_1939.bmp` — 0.73
- `coup_2500082_sia_peace_treaty_1946.bmp` — 0.73
- `us_aid_end_kmt_victory.bmp` — 0.73
- `xinjiang_chinese_victory.bmp` — 0.73
- `election_bel_1950.bmp` — 0.73
- `x_force_burma_withdrawal.bmp` — 0.73
- `partisans_russia_bryansk_1942.bmp` — 0.73
- `hoi2_malaya_new_government.bmp` — 0.73
- `ger_2014002_spanish_volunteers_blue_division_1941_hist.bmp` — 0.73
- `Convoys.bmp` — 0.73
- `ger_mob_extended.bmp` — 0.73
- `hun_2022010_vienna_diktat_denied.bmp` — 0.73
- `kashmir_tribal_invasion.bmp` — 0.73
- `coup_2500031_hai_january_coup_1946.bmp` — 0.73
- `election_fra_1949.bmp` — 0.73
- `conscription_selective.bmp` — 0.73
- `fra_fezzan_campaign.bmp` — 0.73
- `assassination_abdullah_i.bmp` — 0.73
- `military_neutrality.bmp` — 0.73
- `Montoire.bmp` — 0.73
- `election_fra_1948.bmp` — 0.72
- `moscow_offers_peace.bmp` — 0.72
- `bel_neutrality_1936.bmp` — 0.72
- `death_alfred_smith.bmp` — 0.72
- `align_mexico.bmp` — 0.72
- `fra_mob_total.bmp` — 0.72
- `trade_gold_usa.bmp` — 0.72
- `news_long_war.bmp` — 0.72
- `election_ita_1953.bmp` — 0.72
- `greece_joins_axis.bmp` — 0.72
- `missouri_surrender_ceremony.bmp` — 0.72
- `bulgaria_surrender.bmp` — 0.72
- `eng_mob_total.bmp` — 0.72
- `death_jonas_lie.bmp` — 0.72
- `fra_mob_extended.bmp` — 0.72
- `soviet_delegation_berlin_1940.bmp` — 0.72
- `coup_2500111_irq_faisal_1952.bmp` — 0.72
- `british_troops_greece_1941.bmp` — 0.72
- `partisans_france_liberation_champs_elysees_1944.bmp` — 0.72
- `fra_demob_total.bmp` — 0.72
- `partisans_indochina_viet_minh_parade_1945.bmp` — 0.72
- `iron_guard_rebellion.bmp` — 0.72
- `puppet_dissent.bmp` — 0.72
- `SCW_SPA_Surrender.bmp` — 0.72
- `japan_tongzhou_incident.bmp` — 0.72
- `resignation_william_mckell.bmp` — 0.72 — blown highlights
- `abdication_queen_wilhelmina.bmp` — 0.72
- `abdication_edward_viii.bmp` — 0.72
- `ita_greece_oxi.bmp` — 0.72
- `suiyuan_defeat_kmt.bmp` — 0.72
- `craiova_treaty.bmp` — 0.72
- `soviet_treaty_negotiation.bmp` — 0.72
- `eng_demob_general.bmp` — 0.72
- `american_aid_china.bmp` — 0.72
- `vatican_interdict.bmp` — 0.72
- `election_phi_1946.bmp` — 0.72
- `Italian_Cobelligerent_Army.bmp` — 0.72
- `death_marcelo_alvear.bmp` — 0.72
- `death_ali_jinnah.bmp` — 0.72
- `hun_2022006_ruthenia_annexation.bmp` — 0.72
- `leopold.bmp` — 0.72
- `election_nzl_1941.bmp` — 0.72
- `american_peace_proposal.bmp` — 0.72
- `invest_research.bmp` — 0.72
- `japan_puppet_tc_management.bmp` — 0.72
- `SCW_Soviet_T26_Teruel_Battle_Experience_1937.bmp` — 0.72
- `coup_2500014_bra_end_estado_novo_1945.bmp` — 0.72
- `germany_invades_benelux.bmp` — 0.72
- `jap_mob_extended.bmp` — 0.72
- `partisans_tirana_liberation.bmp` — 0.72
- `george_v_death_1936.bmp` — 0.72
- `roc_civil_war_victory.bmp` — 0.72
- `jap_mob_general.bmp` — 0.72
- `coup_2500004_arg_castillo_1942.bmp` — 0.72
- `italian_armistice_malta.bmp` — 0.72
- `swedish_summer_government.bmp` — 0.72
- `If-Day.bmp` — 0.72
- `hoi2_libya_independence.bmp` — 0.72
- `SCW_ENG_Return.bmp` — 0.72
- `ita_albania_zog_refuses.bmp` — 0.72
- `jap_mob_partial.bmp` — 0.72
- `ita_ethiopia_peace_offer.bmp` — 0.72
- `xinjiang_soviet_escalation.bmp` — 0.72
- `death_carl_mannerheim.bmp` — 0.72
- `coup_2500130_syr_parliament_1953.bmp` — 0.72
- `guangdong_peace.bmp` — 0.72
- `death_italo_balbo.bmp` — 0.72
- `news_gearing_up_6.bmp` — 0.72
- `khimki_conference.bmp` — 0.72
- `romania_army_mobilization.bmp` — 0.72
- `election_cos_1940.bmp` — 0.72
- `prc_proclamation.bmp` — 0.71
- `finland_in_peril.bmp` — 0.71
- `SCW_Tangier_International_Zone_Street_1930s.bmp` — 0.71
- `resignation_earl_of_athlone.bmp` — 0.71
- `oil_embargo.bmp` — 0.71
- `ger_2001016_german_invasion_sweden_hypothetical_world_.bmp` — 0.71
- `control_xinjiang_army.bmp` — 0.71
- `hoi2_warsaw_uprising_outbreak.bmp` — 0.71
- `death_jan_masaryk.bmp` — 0.71
- `ger_2003054_yugoslav_government_tripartite_pact_1941_p.bmp` — 0.71
- `soviet_pows_1941.bmp` — 0.71
- `partisans_tunis_street_1945.bmp` — 0.71
- `coup_2500083_sia_constitution_1946.bmp` — 0.71
- `fra_armistice_compiegne.bmp` — 0.71
- `death_primo_de_rivera.bmp` — 0.71
- `chi_mob_partial.bmp` — 0.71
- `romania_claims_ussr.bmp` — 0.71
- `SCW_Portuguese_Salazar_Viriatos_Policy_1936.bmp` — 0.71
- `kpa_invasion_38th_parallel_1950.bmp` — 0.71
- `election_usa_1948.bmp` — 0.71
- `ger_mob_partial.bmp` — 0.71
- `sov_liberate_western_lands.bmp` — 0.71
- `resignation_anthony_eden.bmp` — 0.71
- `soviet_peace_negotiations.bmp` — 0.71
- `coup_2500090_uru_batlle_berres_1947.bmp` — 0.71
- `japan_siam_allies_decide.bmp` — 0.71
- `ger_2003018_czechoslovak_resistance_1939_military_hist.bmp` — 0.71
- `jap_demob_general.bmp` — 0.71
- `sov_partisans.bmp` — 0.71
- `military_access_revoked.bmp` — 0.71
- `bcof_japan.bmp` — 0.71
- `german_occupation_of_denmark.bmp` — 0.71
- `coup_2500126_pru_odria_1948.bmp` — 0.71
- `news_gearing_up_5.bmp` — 0.71
- `partisans_baltic_territorial_changes_1939_45.bmp` — 0.71
- `partisans_tunisia_independence_arrival_1956.bmp` — 0.71
- `death_david_lloyd_george.bmp` — 0.71
- `hoi2_iran_allied_ultimatum.bmp` — 0.71
- `coup_2500095_yug_trifunovic_1943.bmp` — 0.71
- `resignation_robert_patterson.bmp` — 0.71
- `china_resistance_war_poster.bmp` — 0.71
- `german_surrender_karlshorst.bmp` — 0.71
- `partisans_algeria_fln_founders_1954.bmp` — 0.71
- `stalin_note_germany_1952.bmp` — 0.71
- `kmt_capital_taipei.bmp` — 0.71
- `election_can_1957.bmp` — 0.71
- `partition_of_czechoslovakia.bmp` — 0.71
- `ROM_1940_gigurtu_government.bmp` — 0.71
- `us_troops_arrive_korea_1950.bmp` — 0.71
- `guarantee_poland.bmp` — 0.71
- `britain_food_better.bmp` — 0.71
- `indo_pak_indian_mobilises.bmp` — 0.71
- `hoi2_iraq_restored_puppet.bmp` — 0.71
- `election_gua_1951.bmp` — 0.71
- `fate_of_czechoslovakia.bmp` — 0.71
- `hoi2_us_return_western_europe.bmp` — 0.71
- `election_usa_1952.bmp` — 0.71
- `news_war_preparedness.bmp` — 0.71
- `death_tomas_masaryk.bmp` — 0.71
- `election_bra_1937.bmp` — 0.71
- `japan_ussr_puppet_peace.bmp` — 0.71
- `soviet_industrialisation.bmp` — 0.71
- `us_convoy_berlin_autobahn.bmp` — 0.71
- `first_five_year_plan.bmp` — 0.71
- `indo_pak_indian_armour.bmp` — 0.71
- `chi_evac_industry.bmp` — 0.71
- `belligerence.bmp` — 0.71
- `north_africa_war.bmp` — 0.71
- `japan_invades_ussr_decision.bmp` — 0.71
- `sino_japanese_settlement_1945.bmp` — 0.71
- `SCW_Pamplona_Street_1936.bmp` — 0.71
- `SCW_Barcelona_General_Election_Queue_1936.bmp` — 0.71
- `ger_2014003_portugal_german_diplomacy_world_war_ii_pho.bmp` — 0.71
- `romania_axis.bmp` — 0.71
- `four_powers_berlin_conference_1954.bmp` — 0.71
- `resignation_vincent_massey.bmp` — 0.70
- `sovereign_state.bmp` — 0.70
- `partisans_addis_liberation_crowd.bmp` — 0.70
- `japan_germany_axis_friendship.bmp` — 0.70
- `france_blum_return_1938.bmp` — 0.70
- `ita_ultimatum_albania.bmp` — 0.70
- `coup_2500110_irq_nuri_1951.bmp` — 0.70
- `death_sikorski_gibraltar.bmp` — 0.70
- `partisans_spain_republican_maquis.bmp` — 0.70
- `usa_declares_war_japan.bmp` — 0.70
- `bourguiba_triumphant_tunis_1955.bmp` — 0.70
- `SCW_US_Cordell_Hull_Neutrality_1937.bmp` — 0.70
- `chi_mob_total.bmp` — 0.70
- `jap_demob_partial.bmp` — 0.70
- `german_armistice_terms.bmp` — 0.70
- `korean_border_clashes_1949.bmp` — 0.70
- `coup_2500005_arg_gou_coup_1943.bmp` — 0.70
- `coup_2500011_bol_penaranda_1940.bmp` — 0.70
- `manpower_critical.bmp` — 0.70
- `align_turkey.bmp` — 0.70
- `hh_kung_cabinet.bmp` — 0.70
- `vj_day_celebrations.bmp` — 0.70
- `coup_2500105_irq_sadr_1948.bmp` — 0.70
- `jungle_equipment.bmp` — 0.70
- `coup_2500050_nic_somoza_1936.bmp` — 0.70
- `korean_war_communist_victory.bmp` — 0.70
- `Churchill.bmp` — 0.70
- `SCW_SPA_Falange_Coup.bmp` — 0.70
- `partisans_tunisia_fellagha_archival.bmp` — 0.70
- `coup_2500121_par_rolon_1949.bmp` — 0.70
- `koningskwestie.bmp` — 0.70
- `greek_civil_war_unit.bmp` — 0.70
- `china_germany.bmp` — 0.70
- `conscription_two_year.bmp` — 0.70
- `british_surrender_aftermath.bmp` — 0.70
- `SCW_Infighting.bmp` — 0.70
- `mobilization_general_b.bmp` — 0.70
- `SCW_Republican_Leadership_Cabinet_Negrin_Caballero_Prieto.bmp` — 0.70
- `medicine_investment.bmp` — 0.70
- `ger_recognition_manchukuo.bmp` — 0.70
- `japan_imperial_conference_1938.bmp` — 0.70
- `soviet_winter_war_dissent.bmp` — 0.70
- `signing_warsaw_pact_1955.bmp` — 0.70
- `usa_declares_war_germany.bmp` — 0.70
- `finland_joins_ussr.bmp` — 0.70
- `us_controls_chinese_army.bmp` — 0.70
- `ProtestAlexanderetta.bmp` — 0.70
- `eng_mob_extended.bmp` — 0.70
- `fra_operation_torch.bmp` — 0.70
- `usa_demob_partial.bmp` — 0.70
- `us_controls_french_army.bmp` — 0.70
- `election_icl_1953.bmp` — 0.70
- `SCW_Soviet_Aid_1936.bmp` — 0.70 — blown highlights
- `pochonbo_raid.bmp` — 0.70
- `garrison_conversion.bmp` — 0.70
- `romania_republic_proclamation_1947.bmp` — 0.70
- `military_access_granted.bmp` — 0.70
- `election_fra_1938.bmp` — 0.70
- `mds_supplies2.bmp` — 0.70 — blown highlights
- `death_giuseppe_motta.bmp` — 0.70
- `pla_victory_mainland.bmp` — 0.70
- `poland_provisional_government_1945.bmp` — 0.70
- `death_fritz_todt.bmp` — 0.70
- `jap_occupation_south_indochina.bmp` — 0.70
- `vienna_axis_conference.bmp` — 0.70
- `Appel_de_Gaulle.bmp` — 0.70
- `death_lord_dunrossil.bmp` — 0.70
- `round_table_conference_1949.bmp` — 0.70
- `bulgaria_invaded.bmp` — 0.70
- `churchill_war_speech.bmp` — 0.70
- `Territory_Transfer.bmp` — 0.70
- `usa_surrender_negotiations.bmp` — 0.70
- `us_troops_return_philippines.bmp` — 0.69
- `panay_refuses_compensation.bmp` — 0.69
- `soviet_claims_bessarabia.bmp` — 0.69
- `election_ire_1941.bmp` — 0.69
- `bessarabia_ceded.bmp` — 0.69
- `ger_2001017_german_invasion_spain_hypothetical_world_w.bmp` — 0.69
- `news_war_enthusiasm_wanes.bmp` — 0.69
- `election_jap_1957.bmp` — 0.69
- `Mussolini.bmp` — 0.69
- `sov_evac_failure.bmp` — 0.69
- `ger_2003170_goebbels_sportpalast_total_war_speech_1943.bmp` — 0.69
- `partisans_mexico_zapata_staff_1910s.bmp` — 0.69
- `xinjiang_soviet_victory.bmp` — 0.69
- `ger_2003016_german_occupation_czechoslovakia_prague_ma.bmp` — 0.69
- `fra_armistice_army.bmp` — 0.69
- `india_rajagopalachari_1948.bmp` — 0.69
- `death_george_dern.bmp` — 0.69
- `news_peacetime_restored_6.bmp` — 0.69
- `coup_2500041_jap_koiso_1944.bmp` — 0.69
- `japan_wang_jingwei_regime.bmp` — 0.69
- `india_partition_conference_1947.bmp` — 0.69
- `election_dfr_1961.bmp` — 0.69
- `news_gearing_up_7.bmp` — 0.69
- `awsa_align_italy.bmp` — 0.69
- `mexico_stands_down.bmp` — 0.69
- `arab_truce_request_1949.bmp` — 0.69
- `korean_war_un_victory.bmp` — 0.69
- `resignation_kliment_voroshilov.bmp` — 0.69
- `state_defense_committee.bmp` — 0.69
- `election_fra_1936.bmp` — 0.69
- `trizone_occupation.bmp` — 0.69
- `latam_air_base.bmp` — 0.69
- `SCW_XV_International_Brigade_Commanders_1937.bmp` — 0.69
- `ccip_peace.bmp` — 0.69
- `chi_demob_total.bmp` — 0.69
- `moscow_recaptured.bmp` — 0.69
- `news_gearing_up_9.bmp` — 0.69
- `coup_2500084_sia_thamrong_1946.bmp` — 0.69
- `SCW_Coruna_1936.bmp` — 0.69
- `china_germany_end.bmp` — 0.69
- `soviet_offer_white_peace.bmp` — 0.69
- `finland_gives_in.bmp` — 0.69
- `guangdong_subdued.bmp` — 0.69
- `coup_2500052_nic_arguello_1947.bmp` — 0.69
- `news_gearing_up_4.bmp` — 0.69
- `election_hon_1937.bmp` — 0.69
- `ROM_1940_legionary_state.bmp` — 0.69
- `SCW_SPA_Victory.bmp` — 0.69
- `coup_2500106_irq_bajaji_1948.bmp` — 0.69
- `public_jobs.bmp` — 0.69
- `Narvik.bmp` — 0.69
- `lend_lease_europe.bmp` — 0.69
- `liberation_amsterdam.bmp` — 0.69
- `hoi2_colombia_aids_ecuador.bmp` — 0.69
- `ger_demob_general.bmp` — 0.69
- `coup_2500008_bol_toro_busch_1936.bmp` — 0.69
- `indonesian_victory_1949.bmp` — 0.69
- `partisans_yugoslavia_liberation.bmp` — 0.69
- `britain_food_worse.bmp` — 0.69
- `greenland_iceland_occupation.bmp` — 0.69
- `partisans_france_maquis_group_1944.bmp` — 0.69 — blown highlights
- `Marco_Polo_bridge.bmp` — 0.68
- `anglo_egyptian_refused.bmp` — 0.68
- `soviet_armistice_ceremony.bmp` — 0.68
- `partisans_integration_lithuanian_forest_1944.bmp` — 0.68
- `RSI2.bmp` — 0.68
- `moscow_armistice.bmp` — 0.68
- `news_peacetime_restored_9.bmp` — 0.68
- `allied_victory_europe_veday.bmp` — 0.68
- `japan_singapore_conference.bmp` — 0.68
- `partisans_mexico_city_zapatista_parade_1914.bmp` — 0.68
- `election_den_1947.bmp` — 0.68
- `election_eng_1951.bmp` — 0.68
- `japan_automedon_capture.bmp` — 0.68 — blown highlights
- `morale_collapse_generic.bmp` — 0.68
- `partisans_yugoslavia_communist_movement_1941_45.bmp` — 0.68
- `chi_demob_extended.bmp` — 0.68
- `red_army_reorganization.bmp` — 0.68
- `chinese_civil_war_nra.bmp` — 0.68
- `east_indies_defeat.bmp` — 0.68 — blown highlights
- `hoi2_warsaw_german_aftermath.bmp` — 0.68
- `Atlantik_wall.bmp` — 0.68
- `fra_casablanca_conference.bmp` — 0.68
- `partisans_indonesia_revolution_training_1949.bmp` — 0.68
- `ger_2003056_tripartite_signing.bmp` — 0.68
- `death_edward_stettinius.bmp` — 0.68
- `sov_purge1.bmp` — 0.68
- `align_yugoslavia.bmp` — 0.68
- `SCW_Italian_CTV_Return.bmp` — 0.68
- `coup_2500017_cub_gomez_impeached_1936.bmp` — 0.68
- `tannu_tuva_annexation.bmp` — 0.68
- `partisans_madrid_republican_assault.bmp` — 0.68

### Reference strength — 336 pictures

UnsharpMask radius 0.8, amount 110%, threshold 0. The tier was first run at
150% and rebuilt at 110% after review.

- `election_mex_1952.bmp` — 1.01 — blown highlights, capped from 250
- `avia_s199_israel_1948.bmp` — 0.92 — blown highlights, capped from 200
- `death_jigme_wangchuck.bmp` — 0.91 — blown highlights, capped from 200
- `election_ind_1952.bmp` — 0.90 — blown highlights, capped from 200
- `fra_thai_tokyo_treaty.bmp` — 0.88
- `fra_syria_axis_access.bmp` — 0.88
- `awsa_cooperation.bmp` — 0.88
- `election_uru_1952.bmp` — 0.88
- `turkey_election_1950.bmp` — 0.88
- `hoi2_eng_return_italy.bmp` — 0.88
- `japan_ussr_peace_aftermath.bmp` — 0.88
- `SCW_1938_Juan_Negrin_Farewell_International_Brigades.bmp` — 0.87
- `death_jan_smuts.bmp` — 0.87
- `election_cos_1936.bmp` — 0.87
- `indonesian_independence_proclamation_1945.bmp` — 0.87
- `fra_syria_campaign.bmp` — 0.87
- `polish_exile_government.bmp` — 0.87
- `polish_corps_scotland.bmp` — 0.87
- `prize_rules_event.bmp` — 0.87
- `jap_demob_extended.bmp` — 0.87
- `ger_2025009_german_factory_wartime_production_1930s_hi.bmp` — 0.87
- `coup_2500076_sal_coup_attempt_1944.bmp` — 0.87
- `election_eng_1945.bmp` — 0.86
- `SCW_SPR_Coup_Radio_Address.bmp` — 0.86 — blown highlights
- `death_ernst_udet.bmp` — 0.86
- `dekemvriana_athens.bmp` — 0.86
- `communist_base_area.bmp` — 0.86
- `ccp_aggressive_expansion.bmp` — 0.86
- `korean_war_victory_general.bmp` — 0.86
- `election_can_1963.bmp` — 0.86
- `lebanon_saeb_sallam_1953.bmp` — 0.86
- `united_front_cooperation_ccp.bmp` — 0.86
- `coup_2500079_sia_phibun_1938.bmp` — 0.86
- `arab_legion_1948.bmp` — 0.86
- `japan_china_escalation.bmp` — 0.86
- `coup_2500120_par_gonzalez_1948.bmp` — 0.86
- `election_dom_1942.bmp` — 0.85
- `soviet_88th_brigade.bmp` — 0.85
- `news_peacetime_restored_3.bmp` — 0.85
- `suiyuan_mongol_cavalry.bmp` — 0.85
- `britain_macmillan_resignation_1963.bmp` — 0.85
- `death_oscar_carmona.bmp` — 0.85
- `atlantic_convoy_escort.bmp` — 0.85
- `coup_2500114_irq_jamali_1953.bmp` — 0.85
- `louisiana_maneuvers.bmp` — 0.85
- `japan_changkufeng_incident.bmp` — 0.85
- `coup_2500122_par_molas_lopez_1949.bmp` — 0.85
- `death_jacob_von_der_lippe.bmp` — 0.85
- `SCW_SPR_Soviet.bmp` — 0.85
- `japan_siam_puppet_alliance.bmp` — 0.85
- `japanese_coastal_blockade.bmp` — 0.85
- `coup_2500001_alb_libohova_cabinet_1942.bmp` — 0.85
- `dutch_soldiers_jakarta_1945.bmp` — 0.85
- `ita_annex_albania.bmp` — 0.85
- `u87_reorganized_government.bmp` — 0.85
- `ger_demob_total.bmp` — 0.85
- `eng_demob_partial.bmp` — 0.85
- `SCW_Italian_CTV_Guadalajara_Motorized_Advance_1937.bmp` — 0.85
- `sov_demob_partial.bmp` — 0.85
- `ita_ethiopia_bitter_peace.bmp` — 0.85
- `coup_2500109_irq_suwaidi_1950.bmp` — 0.85
- `coup_2500092_ven_october_coup_1945.bmp` — 0.85
- `Xiao_Zhenying.bmp` — 0.85
- `cuba_varona_appointment_1948.bmp` — 0.84
- `partisans_chechen_deportation.bmp` — 0.84
- `election_fra_1947.bmp` — 0.84
- `partisans_lisbon_republic_proclamation.bmp` — 0.84
- `ita_surrender.bmp` — 0.84
- `partisans_algiers_independence_crowd.bmp` — 0.84
- `hun_2022017_signing_moscow_armistice.bmp` — 0.84
- `raid_us_coast.bmp` — 0.84
- `election_den_1953.bmp` — 0.84
- `sov_2007007_baltic_fleet_gorky.bmp` — 0.84 — blown highlights
- `british_aid_china.bmp` — 0.84
- `death_alfonso_xiii.bmp` — 0.84
- `partisans_warsaw_liberation_parade.bmp` — 0.84
- `Petain.bmp` — 0.84
- `warlord_resistance.bmp` — 0.84 — blown highlights
- `fra_demob_partial.bmp` — 0.84
- `uk_declares_war_japan.bmp` — 0.84
- `red_armies_linkup.bmp` — 0.84
- `partisans_albania_yugoslav_brotherhood.bmp` — 0.84
- `death_malin_craig.bmp` — 0.84
- `election_saf_1954.bmp` — 0.84
- `ita_ritorneremo.bmp` — 0.84
- `japan_siam_separate_peace.bmp` — 0.84
- `death_vidkun_quisling.bmp` — 0.83
- `SCW_Franco_Himmler_Madrid_1940_Political_Crisis.bmp` — 0.83
- `french_protectorate_laos.bmp` — 0.83
- `resource_oil.bmp` — 0.83
- `usa_surrender_terms.bmp` — 0.83
- `coup_2500115_nep_ranas_fall_1951.bmp` — 0.83
- `death_ernest_lapointe.bmp` — 0.83
- `guangxi_surrenders.bmp` — 0.83
- `yan_xishan_defense.bmp` — 0.83
- `hoi2_turkey_remilitarize_straits.bmp` — 0.83
- `nam_founding_leaders_1956.bmp` — 0.83
- `election_ast_1941.bmp` — 0.83
- `israel_b17_bombers.bmp` — 0.83
- `election_col_1942.bmp` — 0.83
- `fra_huntziger_funeral.bmp` — 0.83
- `azores_access.bmp` — 0.83
- `fra_mob_partial.bmp` — 0.83
- `hun_2022015_seeking_armistice.bmp` — 0.83
- `election_aus_1945.bmp` — 0.83
- `resignation_lyman_poore_duff.bmp` — 0.83
- `son_ngoc_thanh_issarak.bmp` — 0.83
- `france_US_aid.bmp` — 0.83
- `hoi2_burma_independence.bmp` — 0.83
- `resignation_earl_of_clarendon.bmp` — 0.83
- `ger_2003026_molotov_ribbentrop_pact_1939_refus.bmp` — 0.83
- `death_frank_knox.bmp` — 0.83
- `ger_2003032_second_molotov_ribbentrop_pact_1940_photog.bmp` — 0.83
- `election_nor_1937.bmp` — 0.83
- `coup_2500055_pan_arnulfo_arias_1940.bmp` — 0.83
- `nuke.bmp` — 0.83
- `coup_2500018_cze_protectorate_1939.bmp` — 0.83
- `fra_fezzan_settlement.bmp` — 0.83
- `SCW_Casadista_Troops_Madrid_Coup_1939.bmp` — 0.83
- `new_fourth_army_ambush.bmp` — 0.83
- `fra_mob_general.bmp` — 0.83
- `hoi2_peru_ecuador_border_war.bmp` — 0.83
- `pkwn_krn_leadership.bmp` — 0.83
- `sov_ethnic_relocation.bmp` — 0.83
- `usa_mob_general.bmp` — 0.82
- `death_manuel_roxas.bmp` — 0.82
- `news_territory_recovered_1.bmp` — 0.82
- `soviet_sanctions_lifted.bmp` — 0.82
- `us_taiwan_protection.bmp` — 0.82
- `japan_ina_bose.bmp` — 0.82
- `SCW_Basque_Aguirre_Cabinet.bmp` — 0.82
- `hoi2_ecuador_settlement.bmp` — 0.82
- `ger_2003073_german_occupation_copenhagen_april_1940_ph.bmp` — 0.82
- `tito_portrait_1948.bmp` — 0.82
- `hungary_rakosi_reorganization_1952.bmp` — 0.82
- `partisans_estonian_omakaitse_1941.bmp` — 0.82
- `partisans_chechnya_mountain_riders.bmp` — 0.82
- `indonesian_revolution_pemuda_1946.bmp` — 0.82
- `fra_fate_of_airforce.bmp` — 0.82
- `ind_liberation_calcutta.bmp` — 0.82 — blown highlights
- `coup_2500061_par_estigarribia_1939.bmp` — 0.82
- `fra_armistice_negotiations.bmp` — 0.82
- `partisans_china_pla_troops_1949.bmp` — 0.82
- `fra_demob_extended.bmp` — 0.82
- `SCW_French_Volunteers_XIV_International_Brigade_1936_37.bmp` — 0.82
- `death_austen_chamberlain.bmp` — 0.82
- `us_home_front_unrest.bmp` — 0.82
- `election_icl_1950.bmp` — 0.82
- `ger_2014001_swedish_german_diplomacy_world_war_ii_phot.bmp` — 0.82
- `election_fin_1943.bmp` — 0.82
- `election_eng_1955.bmp` — 0.82
- `chi_evac_failure.bmp` — 0.82
- `eng_mob_general.bmp` — 0.82
- `pondicherry_transfer_1954.bmp` — 0.82
- `election_sch_1951.bmp` — 0.82
- `kmt_civil_war_tension.bmp` — 0.82
- `tito_fifth_congress_1948.bmp` — 0.82
- `SCW_SPR_Victory.bmp` — 0.82
- `coup_2500033_jap_february_26_1936.bmp` — 0.82
- `germany_prague_1939.bmp` — 0.82
- `election_sch_1940.bmp` — 0.82
- `bulgaria_generals.bmp` — 0.82
- `death_warren_hooper.bmp` — 0.82
- `election_pan_1952.bmp` — 0.82
- `partisans_tunisia_matmata_fellagha_1952.bmp` — 0.82
- `death_ramon_franco.bmp` — 0.82
- `dutch_harbor_base.bmp` — 0.81
- `resignation_hjalmar_schacht.bmp` — 0.81
- `eng_demob_total.bmp` — 0.81
- `nkvd_mobilization_sweep.bmp` — 0.81
- `ccip_gmd.bmp` — 0.81
- `warlord_submission.bmp` — 0.81
- `dien_bien_phu_victory_1954.bmp` — 0.81
- `german_high_command_meeting.bmp` — 0.81
- `election_nzl_1949.bmp` — 0.81
- `election_pan_1949.bmp` — 0.81
- `ita_mob_general.bmp` — 0.81
- `bailingmiao_artillery.bmp` — 0.81
- `hoi2_anglo_iraqi_victory.bmp` — 0.81
- `election_usa_1960.bmp` — 0.81
- `arab_israel_war_1948.bmp` — 0.81
- `resignation_werner_von_fritsch.bmp` — 0.81
- `usa_oil_embargo_1941.bmp` — 0.81
- `hoi2_peru_accepts_settlement.bmp` — 0.81
- `Mussolini_rescued.bmp` — 0.81
- `boudewijn.bmp` — 0.81
- `evian_accords_signing_1962.bmp` — 0.81
- `coup_2500118_pan_arias_impeached_1951.bmp` — 0.81
- `death_kemal_ataturk.bmp` — 0.81
- `partisans_poland_home_army_antowil_1944.bmp` — 0.81
- `ger_2003118_greece_claims.bmp` — 0.81
- `hun_2022020_battle_of_budapest.bmp` — 0.81
- `death_barry_hertzog.bmp` — 0.81
- `coup_2500116_nic_somoza_1950.bmp` — 0.81
- `coup_2500123_par_chaves_1949.bmp` — 0.81
- `soviet_romania_armistice.bmp` — 0.81
- `partisans_morocco_sultan_1950.bmp` — 0.81
- `fra_armistice_inquiry.bmp` — 0.81
- `news_peacetime_restored_4.bmp` — 0.81
- `resignation_maksim_litvinov.bmp` — 0.81
- `election_dom_1938.bmp` — 0.81
- `scw.bmp` — 0.81
- `un_indonesia_commission_1948.bmp` — 0.81
- `hoi2_warsaw_airdrop_supplies.bmp` — 0.81
- `coup_2500066_pol_skladkowski_1936.bmp` — 0.81
- `ita_libya_rebellion.bmp` — 0.81
- `hoi2_indian_independence.bmp` — 0.81
- `ita_mob_extended.bmp` — 0.81
- `cuba_oscar_gans_1951.bmp` — 0.81
- `election_sch_1946.bmp` — 0.81
- `election_sch_1949.bmp` — 0.80
- `hoi2_iran_british_puppet.bmp` — 0.80
- `partisans_indonesia_independence_proclamation.bmp` — 0.80 — blown highlights
- `coup_2500043_lat_soviet_riga_1944.bmp` — 0.80
- `britain_food_queue.bmp` — 0.80
- `finland_material_assistance.bmp` — 0.80
- `partisans_vietminh_training_1945.bmp` — 0.80
- `fra_vichy_demarcation.bmp` — 0.80
- `Naples.bmp` — 0.80
- `partisans_grozny_liberation.bmp` — 0.80
- `great_patriotic_war.bmp` — 0.80
- `partisans_libya_senussi_resistance.bmp` — 0.80
- `allied_council_japan.bmp` — 0.80
- `election_can_1940.bmp` — 0.80
- `election_sch_1950.bmp` — 0.80
- `ita_montenegro_kosovo.bmp` — 0.80
- `news_peacetime_restored_7.bmp` — 0.80
- `death_per_albin_hansson.bmp` — 0.80
- `japan_pearl_harbor_failure.bmp` — 0.80
- `death_ahmad_tajuddin.bmp` — 0.80 — grainy
- `chi_demob_general.bmp` — 0.80
- `finland_annexation.bmp` — 0.80
- `evt_victory_in_the_east.bmp` — 0.80
- `fra_cfln_session.bmp` — 0.80
- `coup_2500049_mon_khural_1940.bmp` — 0.80
- `election_ast_1953.bmp` — 0.80
- `death_kurt_von_hammerstein.bmp` — 0.80
- `coup_2500022_ecu_arosemena_1947.bmp` — 0.80
- `resource_rubber.bmp` — 0.80
- `fdr_dies.bmp` — 0.80
- `hoi2_reza_shah_abdication.bmp` — 0.80
- `bessarabia_war.bmp` — 0.80
- `fra_fall_gelb_1940.bmp` — 0.80
- `death_ernst_toller.bmp` — 0.80
- `ita_invade_awsa.bmp` — 0.80
- `partisans_lithuanian_june_uprising.bmp` — 0.80
- `winter_war_peace_terms.bmp` — 0.80
- `swedish_summer_government_end.bmp` — 0.80
- `soviet_aid_china.bmp` — 0.80
- `election_ecu_1948.bmp` — 0.80
- `kashmir_pak_victory.bmp` — 0.80
- `french_reoccupation_indochina_1945.bmp` — 0.80
- `hump_mission_end.bmp` — 0.80
- `ussr_declares_war_japan.bmp` — 0.80
- `election_sch_1944.bmp` — 0.80
- `trade_oil_usa.bmp` — 0.80
- `german_tiger_kursk.bmp` — 0.80
- `election_chl_1952.bmp` — 0.80
- `election_chl_1946.bmp` — 0.80
- `hoi2_turkish_straits_reopening.bmp` — 0.80
- `coup_2500029_gre_varkiza_1945.bmp` — 0.80
- `duplessis_quebec.bmp` — 0.80
- `commerce_treaty_withdrawal.bmp` — 0.79
- `mexico_defies_usa.bmp` — 0.79
- `election_ast_1949.bmp` — 0.79
- `hoi2_engelbrecht_transit.bmp` — 0.79
- `chinese_entry_xinjiang.bmp` — 0.79
- `coup_2500025_est_soviet_return_1944.bmp` — 0.79
- `usa_demob_extended.bmp` — 0.79
- `underground_resistance.bmp` — 0.79
- `chinese_volunteers_yalu_1950.bmp` — 0.79 — blown highlights
- `british_peace_celebrations.bmp` — 0.79
- `election_saf_1944.bmp` — 0.79 — blown highlights
- `lebanon_yafi_cabinet_1951.bmp` — 0.79
- `death_kyosti_kallio.bmp` — 0.79
- `death_chaim_weizmann.bmp` — 0.79
- `death_manuel_quezon.bmp` — 0.79
- `ger_2789_maginot_line_fortifications_france_1940_hi.bmp` — 0.79
- `proclamation_gdr_east_berlin_1949.bmp` — 0.79
- `BEF_1940.bmp` — 0.79
- `coup_2500058_pan_1946_constitution.bmp` — 0.79
- `Supply_Trucks.bmp` — 0.79
- `election_fra_1953.bmp` — 0.79
- `coup_2500104_irq_jabr_1947.bmp` — 0.79
- `azores_rejected.bmp` — 0.79
- `coup_2500036_jap_hiranuma_1939.bmp` — 0.79
- `coup_2500085_slo_national_uprising_1944.bmp` — 0.79
- `sov_mob_total.bmp` — 0.79
- `resignation_nikolay_bulganin.bmp` — 0.79
- `evt_stalin_sues_peace_ger.bmp` — 0.79
- `guangxi_negotiation.bmp` — 0.79
- `moscow_armistice_failure.bmp` — 0.79
- `ccip_cw.bmp` — 0.79
- `death_kingsley_wood.bmp` — 0.79
- `suiyuan_chinese_victory.bmp` — 0.79
- `french_protectorate_cambodia.bmp` — 0.79
- `election_nor_1951.bmp` — 0.79
- `election_sch_1948.bmp` — 0.79
- `sov_purge4.bmp` — 0.79
- `japan_hebei_puppet_ceremony.bmp` — 0.79
- `death_enrico_de_nicola.bmp` — 0.79
- `sov_2022018_provisional_government_debrecen.bmp` — 0.79
- `coup_2500048_mon_purge_1937.bmp` — 0.79
- `ger_2006007_french_legion_volunteers_eastern_front_194.bmp` — 0.79
- `sov_mob_extended.bmp` — 0.79
- `partisans_portugal_republican_junta.bmp` — 0.79
- `military_academies.bmp` — 0.79
- `election_usa_1956.bmp` — 0.79
- `coup_2500034_jap_hayashi_1937.bmp` — 0.79
- `election_ven_1948.bmp` — 0.79
- `coup_2500015_cos_civil_war_1948.bmp` — 0.79
- `SCW_Republican_Economic_Crisis_Workers_1936_37.bmp` — 0.79
- `partisans_morocco_rif_rebels_1922.bmp` — 0.79
- `demobilization_people_under_arms_gen.bmp` — 0.78
- `election_dfr_1953.bmp` — 0.78
- `hun_2022019_postwar_reconstruction_soviet.bmp` — 0.78
- `hoi2_capital_relocation.bmp` — 0.78
- `coup_2500016_cub_gomez_elected_1936.bmp` — 0.78
- `germany_adenauer_resignation_1963.bmp` — 0.78
- `economic_embargo.bmp` — 0.78
- `coup_2500062_par_morinigo_1940.bmp` — 0.78
- `election_fin_1950.bmp` — 0.78
- `british_army_greece_1944.bmp` — 0.78
- `german_surrender_luneburg_heath.bmp` — 0.78
- `partisans_rabat_kasbah_1931.bmp` — 0.78
- `japan_puppet_independence_grant.bmp` — 0.78
- `moscow_conference_table.bmp` — 0.78
- `election_sch_1941.bmp` — 0.78
- `austrian_state_treaty_negotiations_1955.bmp` — 0.78
- `cuba_cabinet_reshuffle_1947.bmp` — 0.78
- `death_carl_von_siemens.bmp` — 0.78
- `gendarmerie.bmp` — 0.78
- `bled_agreement_1947.bmp` — 0.78
- `chen_jitang_defeat.bmp` — 0.78
- `conscription_one_year.bmp` — 0.78
- `news_military_defeat_serious.bmp` — 0.78

### Strong — 90 pictures

UnsharpMask radius 1.2, amount 200%, threshold 0.

- `eng_restore_ethiopia.bmp` — 0.99
- `state_of_vietnam_baodai_1949.bmp` — 0.99
- `death_agustin_justo.bmp` — 0.99
- `fra_riom_trial.bmp` — 0.99
- `soviet_nomonhan_response.bmp` — 0.99
- `coup_2500053_nic_roman_y_reyes_1947.bmp` — 0.99
- `ita_albania_zog_accepts.bmp` — 0.99
- `hoi2_soviet_occupation_northern_iran.bmp` — 0.99
- `awsa_align_ethiopia.bmp` — 0.98
- `vietnamese_august_revolution_1945.bmp` — 0.98
- `hoi2_turkish_straits_disrupted.bmp` — 0.97
- `coup_2500009_bol_busch_presidency_1937.bmp` — 0.97
- `election_col_1946.bmp` — 0.97
- `kim_ilsung_stalin_moscow_1949.bmp` — 0.97
- `evt_stalin_sues_peace_sov.bmp` — 0.96
- `sov_2007006_baltic_fleet_kirov.bmp` — 0.96
- `diem_regime_nationalist_vietnam.bmp` — 0.96
- `sino_soviet_conflict.bmp` — 0.96
- `pathet_lao_guerillas.bmp` — 0.96
- `resignation_cordell_hull.bmp` — 0.96
- `soviets_in_manchuria.bmp` — 0.96
- `resignation_henry_ford.bmp` — 0.96
- `soviet_changkufeng_response.bmp` — 0.95
- `death_king_george_vi.bmp` — 0.95
- `trade_rares_uk.bmp` — 0.95
- `bolivia_hertzog_resignation_1949.bmp` — 0.95
- `china_communist_puppet_dissent.bmp` — 0.95
- `japan_khalkhin_gol_armistice.bmp` — 0.95
- `mig15_mig_alley_korea_1950.bmp` — 0.94
- `election_ire_1947.bmp` — 0.94
- `election_bol_1946.bmp` — 0.94
- `coup_2500010_bol_quintanilla_1939.bmp` — 0.94
- `moral_embargo.bmp` — 0.94
- `fra_saint_jean_dacre.bmp` — 0.94
- `election_dom_1946.bmp` — 0.93
- `coup_2500094_yug_jovanovic_1942.bmp` — 0.93
- `news_military_defeat_catastrophic.bmp` — 0.93
- `us_aid_end_kmt_defeat.bmp` — 0.93
- `eng_mob_partial.bmp` — 0.93
- `ROM_1938_royal_dictatorship.bmp` — 0.92
- `election_sch_1939.bmp` — 0.92
- `fra_fights_on.bmp` — 0.92
- `king_michael_coup.bmp` — 0.92
- `puppet_nuke_independence.bmp` — 0.92
- `death_rafael_liwanag.bmp` — 0.92
- `lin_sen_funeral.bmp` — 0.92
- `hoi2_croatian_volunteers_recruitment.bmp` — 0.92
- `fra_paris_uprising_1944.bmp` — 0.91
- `coup_2500065_pru_bustamante_1945.bmp` — 0.91
- `japan_free_india_legion.bmp` — 0.91
- `Destroy_Maginot.bmp` — 0.91
- `ita_albania_occupation.bmp` — 0.91
- `coup_2500112_irq_mahmud_1952.bmp` — 0.91
- `news_storage_overrun.bmp` — 0.91
- `japan_siam_pressure_1941.bmp` — 0.91
- `red_army_1st_overrun.bmp` — 0.91
- `election_bol_1952.bmp` — 0.91
- `hoi2_montreux_naval_transit.bmp` — 0.90
- `crete_access_denied.bmp` — 0.90
- `chi_indochina_railway.bmp` — 0.90
- `territorial_defense.bmp` — 0.90
- `lebanon_riad_as_solh_1946.bmp` — 0.90
- `british_evacuation_canada.bmp` — 0.90
- `lebanon_akkari_cabinet_1952.bmp` — 0.89
- `crete_british_garrison.bmp` — 0.89
- `hoi2_peru_invades_ecuador.bmp` — 0.89
- `ger_2003060_turkey_wartime_trade_diplomacy_1941_photog.bmp` — 0.89
- `allied_occupation_saigon_1945.bmp` — 0.89
- `election_jap_1954.bmp` — 0.89
- `polish_forces_west.bmp` — 0.89
- `ger_2008017_blue_division_withdrawal_spain_1943_photog.bmp` — 0.89
- `usa_war_japan_early.bmp` — 0.89
- `resignation_gideon_van_zyl.bmp` — 0.89
- `partisans_algeria_fln_female_fighter.bmp` — 0.89
- `death_dudley_pound.bmp` — 0.89
- `partisans_baltic_liberation.bmp` — 0.89
- `hoi2_rashid_ali_coup.bmp` — 0.89
- `coup_2500013_bol_hertzog_1947.bmp` — 0.89
- `SCW_Republican_Recovery_Carpentry_Workshop_1937.bmp` — 0.89
- `coup_2500063_pru_benavides_1936.bmp` — 0.88
- `hoi2_peru_defeated.bmp` — 0.88
- `death_erich_ludendorff.bmp` — 0.88
- `japan_siam_allies_confirm.bmp` — 0.88
- `ita_ultimatum_greece.bmp` — 0.88
- `japan_ultimatum_china.bmp` — 0.88
- `demobilization_end_general.bmp` — 0.88
- `fra_channel_islands_occup.bmp` — 0.88
- `ger_2003045_fall_gelb_german_invasion_france_1940_hist.bmp` — 0.88
- `election_syr_1949.bmp` — 0.88
- `coup_2500059_par_febrerista_1936.bmp` — 0.88

### Heavy — 29 pictures

UnsharpMask radius 1.6, amount 250%, threshold 0.

- `coup_2500107_irq_nuri_1949.bmp` — 1.15
- `death_patrick_duncan.bmp` — 1.14
- `resignation_viscount_alexander.bmp` — 1.14
- `election_col_1938.bmp` — 1.13
- `election_cos_1944.bmp` — 1.12
- `lebanon_khaled_chehab_crisis_1952.bmp` — 1.12
- `eastern_expedition_crossing.bmp` — 1.12
- `battle_for_dakar.bmp` — 1.11
- `soviet_xinjiang_handover.bmp` — 1.11
- `french_resistance_uprising.bmp` — 1.09
- `coup_2500057_pan_arias_1945.bmp` — 1.09
- `death_eleutherios_venizelos.bmp` — 1.08
- `li_zongren_defeat.bmp` — 1.07
- `cuba_lancis_appointment_1950.bmp` — 1.06
- `chen_jitang.bmp` — 1.05
- `election_swe_1952.bmp` — 1.05
- `election_mex_1940.bmp` — 1.05
- `fra_indochina_coup_1945.bmp` — 1.04
- `ROM_1937_election.bmp` — 1.04
- `xinjiang_kmt_advance.bmp` — 1.04
- `fra_north_africa_ceasefire.bmp` — 1.03
- `desert_equipment.bmp` — 1.02
- `ROM_1939_tatarescu_cabinet.bmp` — 1.02
- `spanish_morocco_tetouan.bmp` — 1.02
- `abdication_king_talal.bmp` — 1.02
- `ho_chi_minh_vo_nguyen_giap_1945.bmp` — 1.01
- `fra_subsaharan_africa_free_france.bmp` — 1.01
- `fln_leadership_algeria.bmp` — 1.01
- `death_wendell_willkie.bmp` — 1.01

### Very heavy — 22 pictures

UnsharpMask radius 2.0, amount 300%, threshold 0.

- `dominican_trujillo_succession_1952.bmp` — 1.78 — upscaled source - detail unrecoverable, expect halos
- `france_daladier_popular_front_1938.bmp` — 1.72 — upscaled source - detail unrecoverable, expect halos
- `death_miguel_cabanellas.bmp` — 1.51 — upscaled source - detail unrecoverable, expect halos
- `resignation_bechara_el_khoury.bmp` — 1.43 — upscaled source - detail unrecoverable, expect halos
- `liu_zhidan_eastern_expedition.bmp` — 1.43 — upscaled source - detail unrecoverable, expect halos
- `kmt_partisan_reports.bmp` — 1.34 — upscaled source - detail unrecoverable, expect halos
- `coup_2500081_sia_thawi_1945.bmp` — 1.34 — upscaled source - detail unrecoverable, expect halos
- `death_domingo_arosemena.bmp` — 1.34 — upscaled source - detail unrecoverable, expect halos
- `election_chl_1942.bmp` — 1.28
- `coup_2500117_pan_diaz_arosemena_1948.bmp` — 1.27
- `coup_2500080_sia_khuang_1944.bmp` — 1.27
- `death_king_ghazi.bmp` — 1.26
- `election_mex_1946.bmp` — 1.23
- `death_mikhail_kalinin.bmp` — 1.22
- `partisans_ethiopian_arbegnoch_guerrillas_1936_41.bmp` — 1.20
- `chiang_kai_shek_1936.bmp` — 1.20
- `ROM_1939_calinescu_cabinet.bmp` — 1.20
- `cuba_batista_direct_control_1952.bmp` — 1.19
- `death_josef_terboven.bmp` — 1.18
- `france_blum_fall_1937.bmp` — 1.17
- `death_gustav_v.bmp` — 1.16
- `sheng_shicai_victory.bmp` — 1.16

### Reverted after review — 25 pictures

These sat in the three tiers above and were sharpened, then reverted because
the source was too degraded for sharpening to help. All 11 of the Very heavy
ones come from the 22 listed as beyond sharpening's reach in section 5. The
six Strong ones are flat, hard-edged sources that already measured crisp
(mean acutance 0.63, against 0.30 for the ones kept), so extra edge contrast
mostly hardened line work. At the halved amounts the group as a whole gained
41% acutance for 36% more high-frequency noise.

- `abdication_king_talal.bmp` — Heavy
- `bolivia_hertzog_resignation_1949.bmp` — Strong
- `chen_jitang.bmp` — Heavy
- `coup_2500065_pru_bustamante_1945.bmp` — Strong
- `coup_2500094_yug_jovanovic_1942.bmp` — Strong
- `coup_2500112_irq_mahmud_1952.bmp` — Strong
- `death_gustav_v.bmp` — Very heavy
- `death_josef_terboven.bmp` — Very heavy
- `death_king_ghazi.bmp` — Very heavy
- `death_miguel_cabanellas.bmp` — Very heavy
- `death_mikhail_kalinin.bmp` — Very heavy
- `death_wendell_willkie.bmp` — Heavy
- `diem_regime_nationalist_vietnam.bmp` — Strong
- `election_col_1938.bmp` — Heavy
- `election_mex_1940.bmp` — Heavy
- `france_daladier_popular_front_1938.bmp` — Very heavy
- `kmt_partisan_reports.bmp` — Very heavy
- `lebanon_riad_as_solh_1946.bmp` — Strong
- `li_zongren_defeat.bmp` — Heavy
- `liu_zhidan_eastern_expedition.bmp` — Very heavy
- `resignation_bechara_el_khoury.bmp` — Very heavy
- `ROM_1939_calinescu_cabinet.bmp` — Very heavy
- `sheng_shicai_victory.bmp` — Very heavy
- `soviet_xinjiang_handover.bmp` — Heavy
- `xinjiang_kmt_advance.bmp` — Heavy

## 5. Special cases and exclusions

### Grain caps

8 pictures have a grain level high enough to cap the amount (sharpening
amplifies film grain faster than it adds real detail). They are listed with
a note in section 4. For the worst of them a light denoise before sharpening
is worth considering, at the risk of removing authentic grain texture.

### Blown highlights

38 pictures have more than 15% of pixels pinned at black or white, where
sharpening mostly just widens the clipped area. These want a levels/contrast
correction first, then a light sharpen:

- `election_saf_1961.bmp` — 80% clipped
- `japan_automedon_capture.bmp` — 54% clipped
- `death_jigme_wangchuck.bmp` — 48% clipped
- `news_reparations.bmp` — 48% clipped
- `election_mex_1952.bmp` — 48% clipped
- `princely_states_accession.bmp` — 47% clipped
- `election_jap_1960.bmp` — 44% clipped
- `fra_normandie_niemen.bmp` — 38% clipped
- `mds_supplies2.bmp` — 36% clipped
- `bulgaria_surrender2.bmp` — 33% clipped
- `Bank_Run.bmp` — 32% clipped
- `resignation_william_mckell.bmp` — 31% clipped
- `soviet_airbase_bombed.bmp` — 31% clipped
- `coup_2500100_egy_free_officers_1952.bmp` — 30% clipped
- `sov_2007007_baltic_fleet_gorky.bmp` — 30% clipped
- `election_saf_1947.bmp` — 26% clipped
- `partisans_france_maquis_group_1944.bmp` — 25% clipped
- `ger_2003059_turkey_german_diplomatic_negotiations_1941.bmp` — 24% clipped
- `mds_supplies1.bmp` — 22% clipped
- `avia_s199_israel_1948.bmp` — 21% clipped
- `east_indies_defeat.bmp` — 21% clipped
- `SCW_May_Days_Barcelona_Lluis_Speaking.bmp` — 21% clipped
- `wunderwaffen.bmp` — 21% clipped
- `syngman_rhee_address_1950.bmp` — 20% clipped
- `ind_liberation_calcutta.bmp` — 19% clipped
- `SCW_SPR_Coup_Radio_Address.bmp` — 19% clipped
- `partisans_indonesia_independence_proclamation.bmp` — 19% clipped
- `coup_2500132_ven_perez_jimenez_1952.bmp` — 19% clipped
- `election_ind_1952.bmp` — 19% clipped
- `election_ire_1948.bmp` — 18% clipped
- `SCW_Soviet_Aid_1936.bmp` — 18% clipped
- `election_saf_1944.bmp` — 17% clipped
- `warlord_resistance.bmp` — 16% clipped
- `ger_2021002_yugoslav_coup_d_etat_march_1941_historical.bmp` — 16% clipped
- `election_jap_1956.bmp` — 16% clipped
- `chinese_volunteers_yalu_1950.bmp` — 16% clipped
- `ger_2003017_slovak_republic_1939_hlinka_guard_historic.bmp` — 16% clipped
- `new_fourth_army_incident.bmp` — 15% clipped

### Duplicates (resolved)

Originally 89 files in 41 groups were pixel-identical. The groups have now been
consolidated: one name per group is kept, every event and decision that
referenced a removed name was repointed at it, and the redundant copies were
deleted. 48 files were removed and 50 references rewritten across 11 event files;
the folder now holds 1,788 BMPs and no two files share the same pixels.

The keeper is the name with the most script references; where references were tied
the better-fitting name was chosen by hand. Every rewritten reference was a quoted
`picture` / `decision_picture` value; identifiers that merely contain one of these
strings (for example `vienna_diktat_favors_romania` or `decision_ita_join_axis`)
are different pictures and were left alone.

Each line below reads: kept file, then the files merged into it and deleted.

- `Tripartite_pact.bmp` — absorbed `japan_tripartite_pact.bmp`, `join_axis.bmp`
- `ccp_aggressive_expansion.bmp` — absorbed `eastern_expedition_advance.bmp`, `pla_retreat_xinjiang.bmp`
- `red_armies_linkup.bmp` — absorbed `ccp_expansion_behind_lines.bmp`
- `communist_base_area.bmp` — absorbed `ccp_guerilla_warfare.bmp`, `hundred_regiments_offensive.bmp`
- `red_army_1st_overrun.bmp` — absorbed `central_army_withdrawal.bmp`
- `chen_jitang_defeat.bmp` — absorbed `chiang_executive_yuan.bmp`
- `chiang_liangguang_defeat.bmp` — absorbed `kmt_destroys_1st_red_army.bmp`
- `chinese_civil_war_nra.bmp` — absorbed `chinese_troops_burma_front.bmp`
- `chinese_civil_war_pla.bmp` — absorbed `pla_enters_xinjiang.bmp`
- `japanese_coastal_blockade.bmp` — absorbed `chinese_coastal_islands_lost.bmp`
- `kmt_centralization.bmp` — absorbed `communist_insurgency_suppressed.bmp`
- `election_gua_1951.bmp` — absorbed `coup_2500030_gua_october_revolution_1944.bmp`
- `death_rafael_liwanag.bmp` — absorbed `coup_2500127_sal_young_majors_1948.bmp`
- `election_chl_1938.bmp` — absorbed `death_pedro_aguirre_cerda.bmp`
- `east_indies_defeat.bmp` — absorbed `japan_indonesia_unrest.bmp`
- `election_ast_1945.bmp` — absorbed `election_ire_1951.bmp`
- `election_can_1946.bmp` — absorbed `election_can_1948.bmp`
- `election_fin_1936.bmp` — absorbed `election_fin_1946.bmp`
- `election_fra_1953.bmp` — absorbed `election_fra_1950.bmp`
- `election_hon_1937.bmp` — absorbed `election_hon_1941.bmp`, `election_hon_1945.bmp`
- `election_ire_1941.bmp` — absorbed `election_ire_1944.bmp`
- `election_sch_1937.bmp` — absorbed `election_sch_1952.bmp`
- `election_sch_1945.bmp` — absorbed `election_sch_1953.bmp`
- `hun_2022009_vienna_award_transylvania.bmp` — absorbed `ger_2001008_vienna_award_europe_crisis_1938_historical.bmp`, `vienna_diktat.bmp`
- `japan_anti_comintern_pact_signing.bmp` — absorbed `ger_2003117_anti_comintern_pact_tripartite_pact_diplom.bmp`
- `hoi2_reza_shah_abdication.bmp` — absorbed `ger_2003260_iran_shah_german_diplomatic_relations_worl.bmp`
- `liangguang_dissention.bmp` — absorbed `guangdong_surrender_terms.bmp`, `warlords_centralization.bmp`
- `hoi2_warsaw_german_aftermath.bmp` — absorbed `partisans_new_rebels_warsaw_uprising.bmp`
- `ussr_declares_war_japan.bmp` — absorbed `japan_breaks_neutrality_pact.bmp`
- `u87_provisional_government.bmp` — absorbed `japan_north_china_puppet_collapse.bmp`
- `xinjiang_soviet_escalation.bmp` — absorbed `japanese_advance_shaanxi.bmp`, `puppet_anti_partisan.bmp`
- `nanjing_surrender_ceremony.bmp` — absorbed `japanese_disarmament_china.bmp`
- `warlord_resistance.bmp` — absorbed `kmt_destroys_2nd_4th_red_armies.bmp`
- `kmt_partisan_reports.bmp` — absorbed `united_front_cooperation_kmt.bmp`
- `warlord_submission.bmp` — absorbed `kmt_pursuit_long_march.bmp`
- `long_march_arrival.bmp` — absorbed `wayaobao_conference.bmp`
- `suiyuan_mongol_cavalry.bmp` — absorbed `manchukuo_anti_partisan.bmp`
- `soviet_declares_war.bmp` — absorbed `news_territory_recovered_3.bmp`
- `union_of_three_armies.bmp` — absorbed `red_army_yanan_arrival.bmp`
- `soviet_88th_brigade.bmp` — absorbed `suiyuan_ccp_defection.bmp`
- `soviets_in_manchuria.bmp` — absorbed `soviet_withdrawal_china.bmp`

Because the merged files were byte-identical, every group shares one measured
edge sigma, so each appears once in section 4 and needs sharpening only once.
The per-picture lists above already reflect that: their counts are now one
entry per unique image.
### Not photographs

33 400x232 files are maps, flags, party posters, ballot papers or document
scans rather than photographs. They are excluded from the tiers above:
sharpening flat colour and printed type mostly produces ringing along the
lettering. If any of them do look soft, treat them individually.

- `SCW_Balearic_Islands_Italian_Occupation_Dispute_Map.bmp`
- `SCW_Northern_Front_1937_Campaign_Falls_Map.bmp`
- `SCW_SPA_Occupation.bmp`
- `arab_flag_eilat_1949.bmp`
- `ccip_nanjing_map.bmp`
- `compromise_german_territorial_gains.bmp`
- `compromise_soviet_territorial_gains.bmp`
- `election_ast_1961.bmp`
- `election_bra_1951.bmp`
- `election_hol_1952.bmp`
- `election_ita_1948.bmp`
- `election_saf_1938.bmp`
- `election_saf_1948.bmp`
- `ger_203103_norway_flag.bmp`
- `hoi2_bulgaria_communist_flag.bmp`
- `hoi2_partition_greece.bmp`
- `hoi2_romania_communist_flag.bmp`
- `hoi2_spain_1945_flag.bmp`
- `hoi2_yugoslavia_1946_flag.bmp`
- `ink_flag_eilat_1949.bmp`
- `japan_siam_invasion.bmp`
- `kashmir_state_map.bmp`
- `khmer_issarak_flag.bmp`
- `partisans_greece_elas_flag_1944.bmp`
- `partisans_jakarta_batavia_1943_map.bmp`
- `partisans_morocco_protectorate_evolution_map.bmp`
- `partisans_tashkent_city_map_1940.bmp`
- `partisans_turkestan_kokand_autonomy_flag_1917.bmp`
- `partition_of_ireland.bmp`
- `percentages_agreement.bmp`
- `union_bonds_SOV.bmp`
- `union_bonds_TUR.bmp`
- `union_bonds_USA.bmp`

### Decision banners (224x48, 282 files)

Too small for the estimator to be reliable (a 48 px tall strip has few
structural edges left after the template border is cropped), and the
measured values cluster tightly. Recommendation: leave them as they are in
a first pass and judge any that look soft by eye. Sharpening a 48 px banner
risks visible ringing around the text.

### Legacy sizes

19 files at 344x266 (`15500`, `5590`, `7010`-`7270`, `DH7600`-`DH7630`) and
9 interface graphics at 400x116 / 156x116 (`licensed_unit`, `money_spend`,
`obs_unit`, plus the six excluded names). None of these is the standard event
size. Worth confirming the 19 legacy pictures are still referenced before
spending time on them.

### Beyond the reach of sharpening

22 pictures measure above 1.15 and stay soft even at radius 2.0 / 300%.
The source resolution simply is not there; a replacement scan would do far
more than any filter. Eleven of them were later sharpened and reverted as not
worth it (section 4); a twelfth, `dominican_trujillo_succession_1952.bmp`,
carries your own adjustment.

- `dominican_trujillo_succession_1952.bmp` — 1.78
- `france_daladier_popular_front_1938.bmp` — 1.72
- `death_miguel_cabanellas.bmp` — 1.51
- `resignation_bechara_el_khoury.bmp` — 1.43
- `liu_zhidan_eastern_expedition.bmp` — 1.43
- `kmt_partisan_reports.bmp` — 1.34
- `coup_2500081_sia_thawi_1945.bmp` — 1.34
- `death_domingo_arosemena.bmp` — 1.34
- `election_chl_1942.bmp` — 1.28
- `coup_2500117_pan_diaz_arosemena_1948.bmp` — 1.27
- `coup_2500080_sia_khuang_1944.bmp` — 1.27
- `death_king_ghazi.bmp` — 1.26
- `election_mex_1946.bmp` — 1.23
- `death_mikhail_kalinin.bmp` — 1.22
- `partisans_ethiopian_arbegnoch_guerrillas_1936_41.bmp` — 1.20
- `chiang_kai_shek_1936.bmp` — 1.20
- `ROM_1939_calinescu_cabinet.bmp` — 1.20
- `cuba_batista_direct_control_1952.bmp` — 1.19
- `death_josef_terboven.bmp` — 1.18
- `france_blum_fall_1937.bmp` — 1.17
- `death_gustav_v.bmp` — 1.16
- `sheng_shicai_victory.bmp` — 1.16

## 6. Decisions and the batches

**Template border.** The green ragged frame is the same overlay in every
400x232 file and covers 13.3% of the frame. The processed files keep those
pixels byte-for-byte and sharpen only the photographic interior, so the frame
is identical to the committed version in all 140 files. The two accepted
examples were sharpened across the whole frame and were left as they are.

**Comparing with the previous versions.** No `_old` copies are kept; git holds
the originals. To see one, write the committed version out with
`git show HEAD:gfx/events_pics/foo.bmp > foo_head.bmp`, or restore it with
`git checkout -- gfx/events_pics/foo.bmp`. The two reference pairs that predate
this work (`fra_vichy_regime_old.bmp`, `mobilization_total_generic_old.bmp`)
are committed files and stay as they are.

**Banners.** The 282 decision banners are untouched, as proposed.

**First attempt, superseded.** The 141 pictures of the 200%+ rows were first
run with the classic per-channel UnsharpMask at the planned amounts
(200/250/300%). Review found two faults: the amounts were too strong almost
everywhere, and every file carried a coloured fringe along the border, measured
as a shift of up to 167 levels between the red and green channels 6 px inside
the frame, on all 140 files. Per-channel sharpening overshoots each channel by
its own gradient, so a green frame against a grey photograph produces a magenta
line wherever the two meet.

**Second pass, current files.** Rewritten as a luminance-only mask:

* The luma delta is computed once and added equally to R, G and B, so the
  shift is achromatic and no colour can appear along an edge.
* The delta is clamped to the headroom each pixel actually has, from
  `-min(R,G,B)` to `255-max(R,G,B)`, so no channel is driven past its limit and
  blown highlights keep their hue.
* Every amount is halved: 100% at radius 1.2, 125% at radius 1.6 and 150% at
  radius 2.0.
* The delta is feathered to zero over 4 px inside the frame, and the frame
  itself is left byte-for-byte.

140 files were written: 90 at 100% / r1.2, 29 at 125% / r1.6, 21 at 150% / r2.0.
`dominican_trujillo_succession_1952.bmp` still carries your hand adjustment and
was left alone.

Measured over the same 140 files, interior only:

| Measure | Before | After |
|---|---|---|
| mean acutance (mean abs Laplacian / std) | 0.269 | 0.459 |
| mean high-frequency noise (std of luma minus blur) | 7.00 | 11.62 |
| max chroma shift 6 px inside the border | 167 (per-channel pass) | 0 |

Acutance rises 0.310 -> 0.509 at 100%, 0.220 -> 0.403 at 125% and 0.162 -> 0.320
at 150%, with noise up 62%, 74% and 79%. That is about 56% of the gain the
per-channel pass produced with the same metric (0.269 -> 0.610), and none of
the colour fringe.

A threshold was tried as a way to leave film grain alone: values from 1 to 3
luma levels change noise by less than one percent, because the grain in these
scans is stronger than the threshold, so it was dropped. The grain left on the
heavy tiers comes from the sources.

**Committed.** The first batch is commit `6a6a7b20`: 116 pictures, your
hand-edited `dominican_trujillo_succession_1952.bmp`, and an unrelated change
to `db/events/NewOrderAllied.txt`. The 25 listed in section 4 were reverted in
that review.

**Second batch, current files (uncommitted).** The 336 pictures of the 150%
row, same luminance-only mask. The tier was first written at 150%, radius
0.8, the plan's own amount, which replays the accepted examples: applied to the
two `_old` reference files it gives `fra_vichy_regime` 0.631 -> 1.076 acutance
(+70%) against the accepted +67%, and `mobilization_total_generic` 0.552 ->
1.043 (+89%) against +83%, noise up 68% and 89%. Review again found the result
a little too strong, as with the first batch, so the batch was rebuilt from
`HEAD` at **110%**, a 27% reduction on 150%. On the same reference pair 110%
gives +56% and +69%, noise up 54% and 68%: the goal was three quarters of the
gain, and that is what it keeps. Measured over the same 336 files, both amounts
run through identical code:

| Measure | Before | 150% | 110% (applied) |
|---|---|---|---|
| mean acutance | 0.386 | 0.681 (+76%) | 0.609 (+58%) |
| mean high-frequency noise | 10.68 | 17.91 (+68%) | 16.08 (+51%) |
| frame pixels changed | - | 0 of 12,488 | 0 of 12,488 |
| max chroma shift | - | 0 | 0 |

Border handling is unchanged: the frame mask recomputed from the batch itself
lands on the same 12,488 px (13.46%), mean interior alpha 0.970, and no frame
pixel or channel difference survives on any of the 336 files.

**Third batch, current files (uncommitted).** The 647 pictures of the 120% row,
radius 0.8, same luminance-only mask, first applied at the plan's own amount.
That is 9% stronger than the 110% the reference batch settled on, and review
found it a little too strong as well, so the batch was rebuilt from `HEAD` at
**96%**, a 20% cut on 120%. Both amounts are measured here in one pass over the
same 647 files:

| Measure | Before | 120% (first pass) | 96% (applied) |
|---|---|---|---|
| mean acutance | 0.517 | 0.832 (+61%) | 0.777 (+50%) |
| mean high-frequency noise | 14.41 | 22.78 (+58%) | 21.26 (+48%) |
| frame pixels changed | - | 0 of 12,488 | 0 of 12,488 |
| max chroma shift | - | 0 | 0 |

At 96% the batch keeps about five sixths of the 120% gain. Per file the
acutance gain runs from +28% at the weakest
(`coup_2500054_pan_arosemena_1936.bmp`, a flat source) through a median of +51%
to +69%. The frame mask recomputed from these 647 files lands on the same
12,488 px (13.46%), interior mean alpha 0.962, and all 647 files byte-match a
fresh computation with none left unchanged.

**Still open.** 319 pictures are untouched: 44 need no sharpening and 275 want
75%. The 200%+ rows in section 3 are historical: 116 of those pictures sit at
half the planned amount and 25 were reverted.
