# Darkest Hour Engine Architecture & Reverse Engineering Reference Library

**Target Engine**: Darkest Hour / Europa Engine (v1.05.2, 32-bit x86 PE)  
**Binary Executable**: `Darkest Hour.exe` (Size: `4,730,956` bytes, Image Base: `0x00400000`, Vanilla Checksum: `TENE`)  
**Scope**: Authoritative reference library documenting the unmodified retail engine architecture, memory layouts, simulation subsystems, calling conventions, and reverse engineering workflows.

---

## Modular Category Guides

This reference library is divided into specialized modular guides:

### 1. [Binary Format & Memory Model](architecture_and_memory.md)
* PE file structure, vanilla sections (`.text`, `.rdata`, `.data`, `.rsrc`), custom injected `.mod` section, and virtual memory mapping.
* Checksum calculation pipeline and executable universality across mods.
* MSVC compiler ABI, 16-byte function alignment, and code cave discovery patterns.
* Simulation tick architecture (hourly loop and midnight daily update).

### 2. [Core Data Structures & Global Tables](data_structures.md)
* Primary engine pointer tables (`DAT_00dc0fd4`, `DAT_0089cad8`, `pDateStruct`, `TokenTable`).
* Universal internal Country Tags enumeration compiled into `FUN_004ab800`.
* In-memory structure definitions: `Country`, `CGarrisonAI`, `CFront`, `CArmy`, and `Date/Time`.
* Singly-linked list traversal patterns used across simulation objects.

### 3. [Subsystems & Calling Conventions](subsystems_and_calling.md)
* Standard MSVC x86 ABI: Caller-saved (`EAX`, `ECX`, `EDX`) vs Callee-saved (`EBX`, `ESI`, `EDI`, `EBP`, `ESP`).
* Calling conventions in the engine: `__thiscall`, `__cdecl`, `__stdcall`, `__fastcall`.
* Comprehensive directory of core engine routines, virtual addresses, parameter signatures, and purposes.

### 4. [Reverse Engineering Workflows & Automation](reverse_engineering_tools.md)
* Dynamic debugging workflows in x32dbg via the x64dbg MCP.
* Static analysis with Ghidra MCP (decompilation, xref analysis, function tagging).
* Windows UI automation pitfalls and avoiding the DirectDraw message pump deadlock trap.
* Static UI coordinate reference for 1024x768 windowed execution.
* Binary instrumentation patterns: short jumps, 5-byte near jumps, and code cave trampolines.

### 5. [Garrison AI Architecture & Formulas](garrison_ai.md)
* Detailed mathematical breakdown of `CGarrisonAI::UpdateGarrisons` (`0x0068BA50`).
* Base province counting, emergency homeland defense collapse check, and geometry modifiers.
* Wartime threat scaling: front area enemy border concentration and the rear-area "invisible factor" ($\div 2$).
* Reinforcement dispatch priority queue and province-level allocation within areas.

### 6. [Diplomacy Subsystem & Command Architecture](diplomacy.md)
* Deterministic command queue and packet serialization model (`CCountry::ExecuteDiplomacyAction`).
* Complete catalog and analysis of all 28 hardcoded diplomatic actions and unused legacy strings.
* Embargo data structures (`+0x1C0`, `+0x204`) and verification routines.
* Vanilla puppet trade restrictions and the 0.0 - 1.0 bilateral trade efficiency pipeline (`m_TradeEfficiency`).

### 7. [Naval Straits Subsystem (Vanilla)](straits.md)
* The 5 hardcoded vanilla straits in machine code (Gibraltar, Suez, Panama, Danish Belts, Bosphorus).
* Movement evaluation pipeline in `IsStraitBlocked` (`FUN_004ed1c0` @ `0x004ED1C0`).
* Province 397 (Bosphorus) hardcoded allied-only exception and single-controller limitations.

### 8. [Map & Lightmap Engine](map_and_lightmap_engine.md)
* Coordinate system, $32 \times 32$ tile grid, and $29,952 \times 11,520$ E3 map dimensions.
* Zoom level indexing (`DAT_00a98464`), `lightmap1.tbl` to `lightmap4.tbl` scale factors.
* Binary archive layout, 16-bit header word packing, and 6-bit province reference bitfield.
* Root cause specification of the 60-entry tile header limit and access violation crash at `0x004DB0DF`.
* Complete mod audit of 17 failing tiles in `lightmap3.tbl`.
* Complete tile record grammar (LSB-first quadtree, leaf index bit widths, 6-bit shade stream) with a whole-file byte-exact codec for all four lightmaps.
* Shade interpolation (`FUN_004dc010`), colour-table/ramp lookup (`colorscales.csv` 32 ramps, transform formula, `0x00A44C34` RGB565 table, `0x00AA41CB` LUT), and live map-mode globals/buttons.
* `tiles.bmp` / `index.tbl` overlay atlas semantics: 256 x 59 cells of 32 x 32, column-major tile lookup, river-only network.
* Georeferencing sources (`Province.csv`, `distances.csv`), topographic relief editing workflow, tools in `tools/map_topo/`, validation rules, and open questions.

### 9. [Naval AI Architecture & Base Fallbacks](naval_ai.md)
* Base fleet construction pipeline (`0x00663BA0`) and empty fleet pruning exemption.
* Base population logic (`FUN_00664400` @ `0x00664400`) and the `admiral = { base = { ... } }` script query.
* Hardcoded vanilla HoI2 province fallbacks for Germany (5, 21), Great Britain (32, 365), and USA (633, 765, 663).
* Root cause of the USA "ghost fleet" (`location = 0`, `base = 633`) due to E3Map province ID remapping (633 = Richmond, 632 = Norfolk).
* Mod-level resolution and engine binary patch specification (`0x006644CB`).

### 10. [Scripting Parser & Backwards Compatibility](scripting_and_parser_compatibility.md)
* DHFScript parser error reporting pipeline, `savedebug.txt` formatting, and the `DAT_00dc4b60` error counter.
* The "Unfamiliar Keyword Crash": why raw unknown tokens trigger fatal MessageBox popups at `0x00794285`.
* The "Proxy Trigger" pattern: using string-accepting native triggers (`flag`, `local_flag`) to evaluate custom conditions in modified binaries while remaining 100% error-free in retail.
* Carrier Commands: why `which` is optional in `FUN_0070c2b0`, catalog of benign carrier commands (`protect`, `songs`), and runtime command shielding with `trigger = { year = 9999 }`.
* Scenario & Savegame (`.eug`) parser (`FUN_00534a40`): the 17 allowed top-level tokens, native integer storage in `save_date = { }`, and string flag payloads in `globaldata = { flags = { } }`.
* Unit block (`landunit = { }` / `division = { }`) persistence: the two-level parser split (`FUN_0053F730` silently skips unknown keys, `FUN_00552C70` aborts on them), why `aiowner = 1` kills a save, the unbounded array readers and their overflow targets, and close-of-block validation rules.
* Complete field maps for the three persisted division arrays - `mod` (9 ints @ `+0x130`), `all` (17 floats @ `+0xEC`) and `land` (13 floats @ `+0x2CC`) - with the key id that writes each slot, plus the audit of which slots are actually free.

### 11. [Nuclear Strike AI Architecture & Targeting Engine](nuclear_ai.md)
* AI nuclear strike target selection and 2-step rebase-then-strike pipeline (`sub_66D190`, `sub_66DA10`, `sub_673090`, `sub_4A52E0`, `sub_4EE170`).
* Data structures: `CCountry` (+6, +0x120, +0x12DA, +0xE8B2, +0x117E2, +0x11848), `CAirbase` (+0x08, +0x34, +0x36, +0x44, +0x45), `CProvince` (+18, +450, +458..+494, +624..+640, +980, +984), and `CAirMarshal` (`nukestrikedesirability` @ +0x4C, `nukestriketolerance` @ +0x50).
* Vanilla engine parameters & hidden mechanics: `nukestriketolerance` (+1.0 starting base score floor), `CoreValueWeight` (10.0, core provinces only), `DivisionWeight` (0.5), `NuclearReactorWeight` (20.0), `NonBelligerentOwnerMultiplier` (0.5), `AlliedOwnerMultiplier` (0.2), and candidate step stride (`rand() % 10 + 1`).
* Failure mode case studies: the Palembang (`1358`) immediate strike mystery, frontline troop concentration bias (Indochina pathology), range starvation defects, and the unoccupied island airbase supply Catch-22 (`0x0066D430`).

### 12. [Land Movement, Orders & Pathfinding Subsystem](movement_and_orders.md)
* Multi-tiered movement pipeline connecting `CAI` (`0x006AAFF0`), `CAI::ProcessOrderMove` (`0x006AABA0`), `CArmy::CanMove` (`0x0051A4C0`), `COrderMove` (`0x00431220`), and the discrete event scheduler (`0x00893768`).
* Memory layout and field offsets: `CLandArmy` (`0x007E85C0`), `CDivision` (`+0xF0` Strength, `+0xF4` Organization), `CMissionController` (`0x007E8754`), `CPathList` (`+0x232` head / `+0x236` tail), and `CProvince` array (stride `0x4B2`, base `*(DWORD*)0x00AB27B4`).
* Movement and combat retreat routines: `CLandCombatSide::OrderRetreat` (`0x004BE920`), `CLandArmy::OrderRetreat` (`0x00522930`), `CLandArmy::StartMoving` (`0x00523250`), `CLandArmy::StopMovement` (`0x0050BCA0`), `CLandArmy::ShowMovementArrows` (`0x00522680`).
* Savegame reload AI mission lifecycle (`CMilitaryAI::Activate` `0x0068FCA0`, initial `CFrontAI`/`CGarrisonAI` adoption, Hook 22B dual-caller invariant, Patch 52).

### 13. [Front AI Architecture & Evaluation Engine](front_ai.md)
* True retail `CFrontAI` operational architecture (`vtable: 0x007F3868`, list at `pCountry + 0xE86E`): `CFrontAI::Execute` (`0x006811B0`), `CFrontAI::MoveUnitsToFront` (`0x006829B0`), `CFrontAI::ManageSalientUnits` (`0x00681CD0`), and `CFrontAI::ExecuteTactical` (`0x006853C0`).
* Retail salient withdrawal mechanics: how `[CFrontAI + 0xC8]` (`m_SalientEvacuatingUnits`) protects retreating units from `StopMovement` (`0x0050BCA0`) at `0x0068416A`, and why retail's 2-unit, 1-hop limit fails on multi-province salients.
* Complete specification of Patch 18 (STEM) and post-mortem reference of earlier debugging pitfalls.

### 14. [Air Marshal AI Architecture & Mission Pipeline](air_ai.md)
* End-to-end `CAirMarshalAI` architecture: `CAirMarshalPrefs` (`CAI + 0x24C`), `CTaskForceType` allowlists (`+0x7C..+0x8B`), assignment (`FUN_0066af70`), update cadence & `+1.0` plan-replacement hysteresis (`FUN_0066c690`), and airbase safety/supply gating (`FUN_0066d190`).
* Complete catalog of all 15 air plans (`0x44..0x53`), scoring wrapper (`0x00671F90`), `1 + rand() % 10` candidate stride (`0x0066E3FB`), and invasion-only priority overlays (`FUN_0066ead0` / `FUN_0066eba0` via `FUN_00666ee0`).
* `air_superiority` (`0x004A4C10`) formula, AA tie-breaker (`FUN_004ed1a0`), modder config lever audit, automatic `air_scramble` (`0x16`) upgrade conditions (`0x00672579`), and `CInvasionAI`-only `airborne_assault` (`0x52`) coupling.
* Catalog of vanilla Air AI bugs: State-3 expired-mission deadlock (`0x006723AB`), neutral-airspace / empty-sea-zone `air_superiority`, 1% `FUN_006acce0` intel sampling roll, random province stride, and overseas airbase supply Catch-22.

---

## Custom Engine Modifications & Patch Plans

For custom engine modifications, binary hooks, and behavioral patches introduced compared to retail release, consult the dedicated plans in:
* **[Custom Modifications & Patch Plans Index](../plans/README.md)**


