# Darkest Hour Engine Architecture & Reverse Engineering Reference

**Target Engine**: Darkest Hour / Europa Engine (v1.05.2, 32-bit x86 PE)  
**Binary Executable**: `Darkest Hour.exe` (Size: `4,730,956` bytes, Image Base: `0x00400000`, Vanilla Checksum: `TENE`)  
**Scope**: Master architectural index, memory navigation hub, and documentation directory for Darkest Hour engine internals, vanilla simulation models, and custom binary modifications.

---

## Document Organization & Structure

To ensure modularity and clean separation between unmodified retail mechanics and custom modding innovations, the technical documentation is divided into two primary directories:

```
docs/
+-- engine_internals_reference.md   <-- Master Index & Navigation Hub (This File)
+-- engine/                         <-- Vanilla Engine Architecture Reference
|   +-- README.md                   <-- Category Index & Guide Map
|   +-- architecture_and_memory.md  <-- PE sections, alignment, checksum, simulation tick
|   +-- data_structures.md          <-- Global tables, country enum, in-memory structs
|   +-- subsystems_and_calling.md   <-- MSVC ABI, calling conventions, key function directory
|   +-- reverse_engineering_tools.md<-- x32dbg, Ghidra, UI automation, code caves
|   +-- garrison_ai.md              <-- UpdateGarrisons formulas, threat scaling, quotas
|   +-- diplomacy.md                <-- 28 diplo actions, queue model, embargoes, trade eff
|   +-- straits.md                  <-- The 5 hardcoded straits, single-controller, Bosphorus exception
|   +-- map_and_lightmap_engine.md  <-- Tile grid, lightmap codec/colour pipeline, river overlay atlas, relief workflow
|   +-- naval_ai.md                 <-- Naval base selection, base fleet generation, hardcoded HoI2 fallbacks
|   +-- scripting_and_parser_compatibility.md <-- Parser internals, DAT_00dc4b60, proxy triggers, carrier commands
|   +-- movement_and_orders.md      <-- Movement pipeline, CLandArmy/CProvince structs, live move orders
|   +-- front_ai.md                 <-- Front AI evaluation loop, CFront structs, encirclement fix
+-- plans/                          <-- Custom Engine Modifications & Binary Patches
|   +-- README.md                   <-- Master Patch Catalog, Status & Verification Matrix
|   +-- implemented/                <-- Plans whose binary patches are shipped in patcher (Patches 1-51)
|   +-- pending/                    <-- Planned / proposed patches, not yet implemented
|   +-- archive/                    <-- Shelved plans and historical feasibility studies
```

---

## 1. Vanilla Engine Reference Library (`docs/engine/`)

The [`docs/engine/`](engine/README.md) directory documents the unmodified retail behavior, runtime memory models, and execution architecture of Darkest Hour 1.05.2:

| Modular Guide | Focus Area | Key Topics Covered |
|---|---|---|
| **[`architecture_and_memory.md`](engine/architecture_and_memory.md)** | Binary Architecture | PE section mapping (`.text`, `.rdata`, `.data`, `.rsrc`), checksum generation (`FUN_0042E3D0`), 16-byte function alignment, local code caves, and simulation tick loops. |
| **[`data_structures.md`](engine/data_structures.md)** | Data Structures & Tables | Pointer arrays (`DAT_00DC0FD4`, `DAT_0089CAD8`, `pDateStruct`), universal Country Tags enum, `Country`, `CGarrisonAI`, `CFront`, `CArmy`, and singly-linked list traversal. |
| **[`subsystems_and_calling.md`](engine/subsystems_and_calling.md)** | Subsystems & Calling ABI | MSVC x86 ABI rules (caller-saved `EAX/ECX/EDX` vs callee-saved `EBX/ESI/EDI/EBP`), `__thiscall`/`__cdecl`/`__fastcall`, and directory of 21+ key engine routines. |
| **[`reverse_engineering_tools.md`](engine/reverse_engineering_tools.md)** | Debugging & Tool Workflows | x32dbg automation via x64dbg MCP, Ghidra MCP static workflows, the DirectDraw desktop deadlock trap, static 1024x768 UI coordinates, and trampoline splicing. |
| **[`garrison_ai.md`](engine/garrison_ai.md)** | Garrison AI Mechanics | In-depth formulas for `CGarrisonAI::UpdateGarrisons` (`0x0068BA50`), emergency homeland collapse triggers, wartime threat scaling, the rear-area / 2 "invisible factor", province priority allocation, and allied territory garrison mechanics/limitations. |
| **[`diplomacy.md`](engine/diplomacy.md)** | Diplomacy Subsystem | Deterministic command queue, complete catalog of all 28 hardcoded diplomatic actions, embargo storage offsets (`+0x1C0`, `+0x204`), vanilla puppet trade constraints, and the bilateral trade efficiency pipeline (`m_TradeEfficiency`). |
| **[`straits.md`](engine/straits.md)** | Naval Straits (Vanilla) | The 5 hardcoded vanilla straits in machine code (`FUN_004ed1c0`), single-controller limitation, province 397 (Bosphorus) exception, and engine limitations. |
| **[`map_and_lightmap_engine.md`](engine/map_and_lightmap_engine.md)** | Map & Lightmap Engine | $32 \times 32$ tile grid, $29,952 \times 11,520$ E3 mapping, zoom levels 0-3, full `lightmapX.tbl` tile grammar and byte-exact codec, 6-bit index limit, 60-entry tile header crash, shade/colour pipeline (`colorscales.csv`, colour table, LUT), `tiles.bmp`/`index.tbl` river overlay atlas, georeferencing and topographic relief workflow. |
| **[`naval_ai.md`](engine/naval_ai.md)** | Naval AI Subsystem | Base fleet construction (`0x00663BA0`), base population (`0x00664400`), hardcoded vanilla HoI2 base fallbacks (GER, ENG, USA), and the USA ghost fleet `location = 0` bug. |
| **[`scripting_and_parser_compatibility.md`](engine/scripting_and_parser_compatibility.md)** | Scripting & Savegame Parser | Event trigger/command parsers (`FUN_0072bbf0`, `FUN_0070c2b0`), `.eug` top-level tokens (`FUN_00534a40`), error counter `DAT_00dc4b60`, proxy triggers, carrier commands, and `save_date` / `flags` persistence. |
| **[`movement_and_orders.md`](engine/movement_and_orders.md)** | Land Movement & Orders | Multi-tier movement pipeline (`CAI` 0x006AAFF0, `COrderMove` 0x00431220), `CLandArmy` (`0x007E85C0`), `CMissionController` (`0x007E8754`), `CProvince` array (stride `0x4B2`, base `[0x00AB27B4]`), movement control functions, and instructions for issuing move orders via live memory manipulation. |
| **[`front_ai.md`](engine/front_ai.md)** | Front AI Architecture | Front AI evaluation pipeline (`0x006A6DF0`, `0x006A6A20`), `CFront` objects (`0x007E7D34`) at `pCountry + 0xE86E`, 12-20h tick cadence (`0x006AE0D0`), and salient encirclement analysis. |

---

## 2. Custom Engine Modifications & Binary Patches (`docs/plans/`)

All custom behavioral modifications, binary hooks, and engine enhancements compared to the retail release are isolated in [`docs/plans/`](plans/README.md).

The plans are split by status:
- [`plans/implemented/`](plans/implemented/): plans whose patches are implemented and bundled in the patcher (Patches 1-51).
- [`plans/pending/`](plans/pending/): planned or proposed changes that are not implemented yet.
- [`plans/archive/`](plans/archive/): shelved plans and historical feasibility studies.

For the complete, current patch catalog (hook sites, code caves, `db\mod_settings.ini` keys, and plan document links), see the **[Master Patch Catalog & Verification Matrix](plans/README.md)**.

### Automated Patcher Script
All patches above are bundled into the automated deployment script:
- Root Deployment Script: `patch_darkest_hour.bat`
- Mod Tools Script: [`tools/patch_darkest_hour.bat`](../tools/patch_darkest_hour.bat)

---

## 3. Quick Reference: Core Global Pointers

For rapid lookup during debugging sessions in x32dbg or Ghidra:

```c
// Human vs AI status array (1 = Human, 0 = AI):
int is_human = *(int*)(0x00DC0FD4 + country_tag * 4);

// Country structure base pointer:
Country* pCountry = *(Country**)(0x0089CAD8 + country_tag * 4);

// Simulation date structure base pointer:
uint8_t* pDate = *(uint8_t**)(0x00893530) + 0x14;
// pDate[0] = Hour (0..23)
// pDate[1] = Day (0..29)
// pDate[2] = Month (0..11)
// pDate[4..5] = Year (e.g. 1936)

// Active UI formatted clock string:
const char* clock_str = (const char*)0x00D0B68C; // "H:00 Month D, YYYY"

// Province structure contiguous array base pointer:
uint32_t prov_base = *(uint32_t*)0x00AB27B4; // Province(id) = prov_base + id * 0x4B2

// Event scheduler priority queue heap:
uint32_t event_queue_len = *(uint32_t*)0x00893768; // Heap items at [0x00893760], [0x00893764]

// Map movement arrow renderer:
void* pArrowRenderer = *(void**)0x00D12B40;

// Game loop frame render hook (for clean main-thread injection):
// 0x007902E4: push 0; mov ecx, dword ptr [0x00D13348]; call 0x006D09E0

// Checksum accumulator:
uint32_t checksum_accum = *(uint32_t*)0x00893644;
```
