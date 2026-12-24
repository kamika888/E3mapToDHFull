# Patch 25: Graph-Based Naval Sea Reachability (`CProvince::CanSeaReach`)

**Status:** Implemented (Patch 25).

## Executive Summary

**Patch 25** replaces Darkest Hour 1.05.2's hardcoded 1999 HoI2 strait/sea-region lookup inside `CProvince::CanSeaReach` (`0x004ED600` -> `0x004ED4E0`) with a **lazy, per-`(country, game_hour)` ocean connected-component flood-fill** that directly invokes the engine's real naval edge-traversal rule (`CNavalPathFinder::CanTraverseEdge` at `0x00431F90`).

This fixes the engine bug where naval invasion target selection, embarkation port selection, transport fleet matching, allied overseas dispatch, naval mission reachability, and convoy routing treat ports across closed canals or hostile canal garrisons as sea-reachable -- most notably causing Soviet AI (`SOV`) in `autosave2.eug` to walk ~49 divisions down to Southern Persia (`1497` / `4221`) to stage Baltic invasions (`195` / `3394`) and Leningrad reinforcements (`187`) despite a German division in `DEN`-controlled Copenhagen (`294`) blocking the Kattegat canals (`290;2475/2476/2477;Canal;294`).

Controlled by `[AI] EnableGraphSeaReachability = 1` in `db\mod_settings.ini` (`1` = enabled, `0` = vanilla behavior).

---

## Root Cause Analysis

### 1. Why Vanilla `CProvince::CanSeaReach` (`0x004ED600` -> `0x004ED4E0`) Failed

Vanilla `CProvince::CanSeaReach(CCountry* pCountry, int toProvId)` (`0x004ED600`) validates that both endpoints have terrain `8` (`Ocean`) or `9` and calls `0x004ED4E0`, which performs **no graph traversal**:

- It only reads `from->m_Region` (`+0x28C`) and `to->m_Region` (`+0x28C`) against hardcoded region IDs `99..103` (`0x63..0x67`) and tests only 4 hardcoded province pointers via `CProvince::IsStraitBlocked` (`0x004ED1C0`): `397` (Black Sea), `290` (Kattegat), `2431` (Gibraltar), and `2454` (Suez).
- Because of that lookup table, `0x004ED4E0` has four fatal blind spots on E3Map:
  1. **Ignores all 16 `Canal` edges in `map\Map_3\adj-defs.csv`**: Kiel (`90`), Copenhagen (`294`), Suez (`2899`), Singapore (`1353`), Hanko (`2305`), Riga Bay (`195`), Aland (`103`), Kerch (`3445`), Bosphorus (`439`/`2613`), Cadiz (`1157`), and Tangier (`2331`).
  2. **Ignores hostile land units garrisoning neutral/allied canal provinces**: In `autosave2.eug`, `DEN` controls `294` (Copenhagen) and is at peace with `SOV`, so `IsStraitBlocked(290, SOV)` returns `false` (OPEN). Meanwhile a `GER` land division stationed in `294` physically blocks naval units on all `290 <-> 2475/2476/2477` canal edges.
  3. **Ignores custom `.mod` straits (`0x00DC931A`) outside the 4 legacy IDs**: Any custom strait defined in `db\straits.csv` on other sea provinces is ignored by `CanSeaReach`.
  4. **Ignores disconnected inland seas**: All 1,309 water tiles in `map\Map_3\Province.csv` have `terrain = ocean`, so vanilla `CanSeaReach` treats disconnected water bodies (such as the Caspian Sea) as reachable from the open ocean.

### 2. Why Calling `CNavalPathFinder::CanTraverseEdge` (`0x00431F90`) Directly Matches Naval Movement Exactly

Disassembly of `CPath::FindPath` (`0x00430CC0`), `CPathFinder::CanTraverseEdge` (`0x004318D0`), `CNavalPathFinder::CanTraverseEdge` (`0x00431F90`), and `CNavy::CanEnterProvince` (`0x005216C0`) confirms:

1. **`CPathFinder::CanTraverseEdge` (`0x004318D0`)** checks:
   - `to != from->parent` (`[+0x474]`), `to->id != 0`, and `to->m_bBlocked` (`[+0x180]`) == `0`.
   - For `Canal` connections (`[pConn + 4] == 3`, `0x00431A23`-`0x00431ACC`): looks up `through_prov` (`[pConn + 8]`) and blocks traversal if **either**:
     - `through_prov`'s controller (`[+0x3D8]`) is at war with `pUnit->country` (`0x0044B280`), **or**
     - Any non-retreating land unit (`vtable+0x28`, `[+0x17B] == 0`, `divs > 0`) stationed in `through_prov` (`[+0x1C2]`) belongs to a country at war with `pUnit->country`.
2. **`CNavalPathFinder::CanTraverseEdge` (`0x00431F90`)** enforces sea-only intermediate nodes (`[to + 0x254] == 8`) and calls `CNavy::CanEnterProvince` (`0x005216C0`), which invokes `CProvince::IsStraitBlocked` (`0x004ED1C0` -> Patch 6 custom strait hook `0x00DC931A`).
3. **No range, fuel, fog-of-war, or enemy-fleet checks** exist in `CanTraverseEdge`.
4. **Why a stack dummy `CNavy` is used instead of a real fleet or raw `CPath::AStarFindPath`**:
   - `CPath::AStarFindPath` (`0x00431220`) uses a non-reentrant global heap (`0x00893760`), mutates `CProvince` A\* fields (`+0x474..+0x480`), heap-allocates path nodes, and exhaustively visits ~1,200 ocean provinces on *every* blocked query.
   - `CNavy::CanEnterProvince` (`0x005216C0`) walks `[pUnit + 0x26]` divisions and rejects entry if any ship has `[+0x155] != 0` or `0` strength under `[0x00DC195E]`. Using a zero-initialized stack dummy `CNavy` (`vtable = 0x007E8838`, `[+0x248] = pCountry`, empty division list `[+0x26] = NULL`) eliminates false negatives from ship damage/locks while executing the exact engine canal, garrison, and strait rules.

---

## Architecture & Implementation (Patch 25)

Placed in `.mod` section after Patch 24 (`0x00DD6636`) starting at **`0x00DD6700`** (file offset **`0x00491700`**).

### 1. Caller Coverage Audit (All 22 Callers of `0x004ED600`)

- **0 callers inside `CPath*` (`0x00430000..0x00434000`)**: zero reentrancy risk.
- **15 AI callers**: invasion target validation (`0x006927A4`, `0x00692E07`, `0x00693592`, `0x0069366C`), allied front dispatch (`0x00695848`), transport fleet basin matching (`0x0069DFEB`, `0x0069EC05`, `0x0069EF87`, `0x0069F32C`), embarkation port selection (`0x0069FE2B`, `0x006A0045`), `CInvasionAI` checks (`0x006A06E4`, `0x006A0F20`, `0x006A0FC6`, `0x006A1B58`).
- **7 non-AI callers**: convoy creation & active convoy validation (`0x0046B7EE`, `0x0046C2FD`, `0x004D5E3B`), naval mission reachability (`0x00518E4F`, `0x00518E7C`), nearest port lookups (`0x004CC5BE`, `0x0051F66F`).

### 2. Per-`(Country, GameState, ProvBase, Hour)` Lazy Connected-Component Cache

1. On entry to `0x004ED600`: if `EnableGraphSeaReachability == 0`, `this == NULL`, or `pCountry == NULL`, tail-jump directly to vanilla (`p25_vanilla_trampoline` -> `0x004ED606`).
2. Validate `provBase = [0x00AB27B4]`, `numProvs = [0x00877690]`, `0 < fromId < numProvs`, `0 < toId < numProvs`.
   - If `fromId == toId`: return `true` iff `[from + 0x254]` is `8` or `9` and `[from + 0x180] == 0`.
   - If `fromId != toId`: require both `from` and `to` to have `terrain == 8` (`Ocean`), `[+0x180] == 0`, and `IsStraitBlocked(prov, pCountry) == 0`.
3. Lazily allocate one contiguous heap buffer via `0x007A635C` (`compSize = (numProvs + 3) & ~3` bytes for `uint8_t comp[]` + `numProvs * 4` bytes for `uint32_t queue[]`, ~6 KB total on E3Map), reused across the process lifetime. If allocation fails, fall back cleanly to `p25_vanilla_trampoline`.
4. Cache key checks `(pCountry, pGameState = [0x00893530], provBase, hour/day/month = *(u32*)(GameState+0x14) & 0x00FFFFFF, year = *(u16*)(GameState+0x18), g_NextCompId < 255)`. On cache miss, clear `comp[]` to `0` and reset `g_NextCompId = 1`.
5. O(1) lookup:
   - If `comp[fromId] != 0`: return `(comp[fromId] == comp[toId])`.
   - If `comp[toId] != 0`: return `false` (`to`'s connected basin was already flood-filled and did not reach `from`).
6. Lazy BFS on miss:
   - Construct a zeroed `0x250`-byte dummy `CNavy` on stack (`vtable = 0x007E8838`, `[+0x248] = pCountry`).
   - Assign `compId = g_NextCompId++` and flood-fill from `fromId` across `terrain == 8` neighbors, saving/clearing/restoring `[pCur + 0x474]` (`parent`) around each node's edges and calling `0x00431F90(pDummy, pCur, pCur, pNext, pConn)`. Because `pCur` (`arg2`) is never equal to `pNext` (`nextId != curId`), `0x00431F90` always executes both `0x004318D0` (canal controller + land garrison checks) and `0x005216C0` (strait + custom `.mod` strait checks).
   - Return `(comp[toId] == compId)`.

### 3. Memory Map (`.mod` Section)

#### Data Block (`0x00DD6700`-`0x00DD67FF`, 256 bytes, File Offset `0x00491700`)

| VA | Type | Default | Purpose / INI Key |
|---|---|---|---|
| `0x00DD6700` | `u32` | `1` | `[AI] EnableGraphSeaReachability` (`1` = graph BFS, `0` = vanilla) |
| `0x00DD6704` | `ptr` | `0` | `g_pBuffer`: lazily allocated `uint8_t comp[]` buffer base |
| `0x00DD6708` | `u32` | `0` | `g_BufCapProvs`: capacity in provinces |
| `0x00DD670C` | `ptr` | `0` | `g_pQueue`: `uint32_t queue[]` pointer (`g_pBuffer + compSize`) |
| `0x00DD6710` | `ptr` | `0` | `g_CacheCountryPtr`: cached `CCountry*` |
| `0x00DD6714` | `ptr` | `0` | `g_CacheGameStatePtr`: cached `GameState*` |
| `0x00DD6718` | `u32` | `0` | `g_CacheDateLo`: cached `(hour/day/month) & 0x00FFFFFF` |
| `0x00DD671C` | `u32` | `0` | `g_CacheDateYear`: cached 16-bit year |
| `0x00DD6720` | `u32` | `1` | `g_NextCompId`: next connected-component byte ID (`1..254`) |
| `0x00DD6724` | `ptr` | `0` | `g_CacheProvBasePtr`: cached `[0x00AB27B4]` province table pointer |
| `0x00DD6740` | `ascii` | `"EnableGraphSeaReachability"` | INI key string under `[AI]` |

#### Hook Sites

| Hook | Address (VA / File Offset) | Size | Description |
|---|---|---|---|
| **INI Chain Hook** | `0x00DD6488` / `0x00491488` | 5B | `jmp p25_ini_loader` (reads `EnableGraphSeaReachability`, chains to `0x00DCB0C0`) |
| **CanSeaReach Hook** | `0x004ED600` / `0x000ED600` | 6B | `jmp p25_can_sea_reach; nop` |
#### Code Block (`0x00DD6800`-`0x00DD6B76`, 886 bytes, File Offset `0x00491800`)

- `0x00DD6800` (`Cave_P25_Init`): Reads `[AI] EnableGraphSeaReachability` via `0x00DD63BB` and chains to `0x00DCB0C0`.
- `0x00DD681C` (`p25_vanilla_trampoline`): Executes original 6 bytes of `0x004ED600` (`push ebx; push esi; mov esi, [esp+0x10]`) and jumps to `0x004ED606`.
- `0x00DD6827` (`Cave_P25_CanSeaReach`): Cached ocean connected-component BFS calling `CNavalPathFinder::CanTraverseEdge` (`0x00431F90`).

---

## Verification

- `tools\patch_darkest_hour.bat -Verify`: Passed on `Darkest Hour_modified.exe` and `Darkest Hour.exe` (`SHA256 = E4384DA41687882EC4D3B8435A43C49216A46B5FB190248375B64A9F7666D802`).
- E3Map `adjacent.tbl` + `adj-defs.csv` simulation with `294` (Copenhagen) and `90` (Kiel) blocked confirms:
  - Persian Gulf (`1497`/`4221` sea `2041`) -> Baltic (`187` sea `2484` / `195` sea `2483`): `False`
  - Arkhangelsk (`154` sea `2384`) -> Baltic (`187` sea `2484`): `False`
  - Leningrad (`187` sea `2484`) -> Estonia (`195`/`3394` sea `2483`): `True`

---

## Configuration (`db\mod_settings.ini`)

```ini
[AI]
; Graph-Based Naval Sea Reachability (Patch 25):
; Uses the engine's actual naval edge-traversal rules (canals, hostile canal garrisons, custom straits)
; with per-(country, hour) connected-component caching in CProvince::CanSeaReach (0x004ED600).
; 0 = Vanilla behavior (hardcoded 4-strait / 5-region lookup)
; 1 = Enabled (exact naval graph reachability, default)
EnableGraphSeaReachability = 1
```
