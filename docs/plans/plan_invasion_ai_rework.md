# Future Plan: Invasion AI Rework (`CInvasionAI`)

> **Status: Planned / Not Implemented** -- Design notes and verified reverse-engineering findings recorded for a future Invasion AI overhaul. No binary or configuration changes have been made for this plan yet.

---

## 1. Verified Engine Findings (Darkest Hour 1.05.2, Checksum TENE)

### Distance Function (`0x0044A9C0`)
- Computes straight-line Euclidean pixel distance between two provinces' `Army XPos/YPos` (with horizontal map wrap at `0x7500` / half-map `0x3A80`), multiplied by `0.01 * 0.66 = 0.0066`.
- `1.0` unit corresponds to roughly `100 km` in-game.

### Where `max_staging_distance` (`[CInvasionSettings + 0x1E]`) Is Checked
- **`0x006932B2` (Target Approval)**: Calls `0x00695690(target_prov)` (minimum distance from *any* friendly port to `target_prov`) and compares against `max_staging_distance`.
- **`0x00693629`-`0x0069363C` (Staging Port Approval)**: Checks `0x0044A9C0(candidate_staging_prov, target_prov) <= max_staging_distance`.
- **Not checked during embarkation port assignment**: Once an invasion target is approved (for example, `195` in the Baltic approved because besieged Leningrad `187` is only `~2.5` away), `CInvasionAI` pulls divisions from another disconnected landmass (such as the Soviet mainland) and picks their embarkation port without ever re-checking `max_staging_distance`.

### Current Embarkation Port Selection Formula (`0x0069FC72`-`0x006A00B0`)
- `[esp + 0x20]` holds `CInvasionSettings*` (`pCountry->m_pAI + 0xEE`).
- `[CInvasionSettings + 0x58]` holds the `staging_province` list (`vtable + 0x24` is `Contains(port_prov_id)`).
- Starting from `best = 100000.0` (`0x47C35000` at `0x0069FE3A`), for each overland-reachable port on the division's landmass (including military-access areas) that passes `CProvince::CanSeaReach` (`0x006A0045` -> `0x004ED600`):
  - `score = dist(division_prov, candidate_port) - (in_staging_province ? 5.0 : 0.0)`
  - Lowest `score` wins.
- **Zero target-distance check**: `0x006A0056` is the only `0x0044A9C0` call in all of `CInvasionAI` (`0x0069D000`-`0x006A3000`), and it only measures `division_prov -> candidate_port`.
- **Zero naval range checks**: `CInvasionAI` has zero calls to `0x00518D60` (AI fleets have unlimited naval range).
- **Weak `staging_province` pull**: A flat `-5.0` (`-500 km`) bonus is easily overridden whenever a division is >500 km closer to an arbitrary non-staging port on another coast.

---

## 2. Proposed Rework: Target-Aware Embarkation Port Selection

### Scope Guard (Critical)
- Apply the `max_staging_distance` embarkation gate **only to hostile invasion targets**.
- **Do not** apply it to friendly overseas garrison transports or Patch 21 theater evacuations, where trans-oceanic ferries (e.g., UK/USA reinforcing distant theaters or evacuating pockets) are intentional.

### Hard Distance Gate
- Reject `candidate_port` at `0x006A0045` if `dist(candidate_port, target_prov) > max_staging_distance` (`[CInvasionSettings + 0x1E]`).
- Apply this gate even if `candidate_port` is in `staging_province`, so a staging port configured for one theater (e.g., Vladivostok or Truk) cannot be selected for an invasion in an unrelated theater.
- **Fallback**: If no overland-reachable port on the division's landmass is within `max_staging_distance` of the hostile target, select no embarkation port rather than marching the division across a continent.

### Combined Scoring Formula (Lower Wins)
Replace the division-only score at `0x006A0056`-`0x006A0080` with a combined land + sea-hop score:

```
score = w_land * dist(division_prov, candidate_port)
      + w_sea  * dist(candidate_port, target_prov)
      - (in_staging_province ? B_staging : 0.0)
```

Suggested initial weights (candidates to externalize to `db\mod_settings.ini`):
- `w_land = 0.5`
- `w_sea = 1.0`
- `B_staging = 5.0` (or `10.0` if stronger funneling into `staging_province` is desired)

---

## 3. Additional Areas to Evaluate in a Full Invasion AI Rework

- **Target-to-landmass feasibility check**: Before assigning a mainland division to an invasion whose target was only approved via a cut-off enclave port (e.g., besieged Leningrad), verify that the division's own landmass has a valid embarkation port within `max_staging_distance` and in the same sea basin as an available transport fleet.
- **Sea-distance vs. straight-line distance**: `0x0044A9C0` is Euclidean straight-line distance; around peninsulas or continents (e.g., Persian Gulf to Baltic, or Murmansk to Mediterranean), actual naval travel distance (`CProvince::GetDistance` at `0x004ED6D0`) can be several times longer.
- **Transport fleet basin availability**: Verify whether a transport fleet is actually present in the embarkation port's connected sea component (using Patch 25's cached `CanSeaReach`) before marching divisions to a port with zero transports in that basin.
- **Military-access port filtering**: Consider whether `CInvasionAI` should avoid or penalize embarking hostile invasions from neutral military-access territory (such as `PER` ports for `SOV`) when owned/allied ports exist.
