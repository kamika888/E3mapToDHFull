# Darkest Hour Scripting Engine, Parser Internals & Backwards Compatibility

**Target Engine**: Darkest Hour / Europa Engine (v1.05.2, 32-bit x86 PE)  
**Binary Executable**: `Darkest Hour.exe` (Size: `4,730,956` bytes, Image Base: `0x00400000`, Vanilla Checksum: `TENE`)  
**Scope**: In-depth reverse engineering reference for the DHFScript event parser, scenario/savegame (`.eug`) parser, error reporting mechanisms, and verified compatibility design patterns (Proxy Triggers, Carrier Commands, and Payload Carriers).

---

## 1. Parser Architecture & Error Handling Pipeline

When extending Darkest Hour with custom engine binary modifications, modders frequently face the challenge of **dual compatibility**: introducing new script features (such as dynamic strait controls, custom economic modifiers, or specialized AI routines) that the updated custom binary can execute, while ensuring the unmodified retail binary (`Darkest Hour.exe`) can parse the exact same mod files without crashing, throwing warning popups, or corrupting runtime state.

Understanding how the engine parses external scripts and when it triggers fatal errors is the foundation for designing clean, non-intrusive extensions.

```mermaid
flowchart TD
    A["Script / Scenario Token Stream"] --> B["Token Dictionary Lookup\n(FUN_0052bb4a)"]
    B -->|Recognized Token| C["Type-Specific Parser Branch\n(Triggers / Commands / Eug Blocks)"]
    B -->|Unrecognized Token| D["Fallback Error Handler\n(e.g., 0x0072d8d0 in FUN_0072bbf0)"]
    D --> E["Log to savedebug.txt\n(FUN_00429a00)"]
    D --> F["Increment Global Error Counter\nINC [0x00DC4B60]"]
    C --> G["Scenario Loading Completion Check\n(0x00794285)"]
    F --> G
    G -->|"DAT_00dc4b60 == 0"| H["Game Loads Successfully (Main Menu / Simulation)"]
    G -->|"DAT_00dc4b60 > 0"| I["Fatal MessageBoxA Popup:\n'Critical error! %d error(s) found in external files!'"]
```

### Key Engine Global Variables & Functions

| Symbol / Address | Type / Signature | Description |
|---|---|---|
| `DAT_00dc4b60` (`0x00DC4B60`) | `int32_t` | **External File Parse Error Counter**. Initialized to 0. Incremented whenever an unrecognized trigger keyword, malformed block, or syntax error is encountered during scenario and event parsing. |
| `DAT_00dc4b5f` (`0x00DC4B5F`) | `uint8_t` | **Interactive Prompt Flag**. If non-zero, causes the engine to spawn an immediate interactive dialog box on error instead of deferring. |
| `DAT_00dc4b5e` (`0x00DC4B5E`) | `uint8_t` | **Debug Log Suppression Flag**. Controls whether error strings are mirrored to stdout/console. |
| `FUN_0052bb4a` (`0x0052BB4A`) | `void()` | **Token Dictionary Initializer**. Calls `FUN_005348d0(token_id, token_string)` to register all ~1,700 recognized DHFScript keywords and string tokens. |
| `FUN_00429a00` (`0x00429A00`) | `void(const char* fmt, ...)` | **`savedebug.txt` Logger**. Appends formatted debug and error messages into the active `savedebug.txt` file in the game root. |
| `0x00794285` | Instruction | **Scenario Validation Guard**. Evaluates `CMP DWORD PTR [0x00DC4B60], 0`. If greater than zero, invokes `FUN_00429a50` which calls `MessageBoxA` with `"Critical error! %d error(s) found in external files! Please check savedebug.txt"`. |

---

## 2. Event Triggers: Mechanics & The Proxy Pattern

### 2.1 The Unfamiliar Keyword Trap

In `FUN_0072bbf0` (the event trigger block parser), incoming tokens inside a `trigger = { ... }` block are evaluated against a jump table and lookup comparison. If an author writes an unfamiliar token directly:

```text
# FAILS IN RETAIL:
trigger = {
    unfamiliar_custom_trigger = 42
}
```

The trigger parser falls through to `0x0072d8d0`:
```c
// Decompiled from 0x0072d8d0 in FUN_0072bbf0:
FUN_00429a00(s_ERROR_Unknown_trigger_type_008729c8, token_name, filename, line_num);
DAT_00dc4b60 = DAT_00dc4b60 + 1; // Error count incremented!
```
This logs `ERROR : Unknown trigger type [unfamiliar_custom_trigger] in <file>, line <line>!` to `savedebug.txt` and increments `DAT_00dc4b60`, inevitably causing the scenario load to abort or display the critical error popup.

### 2.2 The Solution: The "Proxy Trigger" Pattern

Because retail rejects unknown token identifiers, all forward-compatible custom triggers must use **pre-existing, valid tokens that accept arbitrary string values**.

The engine's flag triggers are ideally suited for this purpose:
* Global scope: `flag = { which = "<STRING>" value = <INT> }`
* Country scope: `local_flag = { which = "<STRING>" value = <INT> }`

#### Example Syntax:
```text
trigger = {
    flag = { which = "TRIGGER:STRAIT_OPEN:2490" value = 1 }
}
```

#### Dual Engine Execution Behavior:

```mermaid
sequenceDiagram
    participant S as Event Script
    participant R as Retail Darkest Hour.exe
    participant U as Custom Binary Engine

    Note over S: trigger = { flag = { which = "TRIGGER:STRAIT_OPEN:2490" value = 1 } }
    
    rect rgb(240, 240, 240)
        Note over R: Retail Evaluation (FUN_00721240)
        S->>R: Evaluates flag trigger
        R->>R: Queries global flags hash table (DAT_00dc30a0)
        R-->>S: Flag not present -> Returns FALSE (or TRUE in NOT = {})
        Note over R: Result: 0 Errors Logged, 0 Popups, Completely Benign
    end

    rect rgb(230, 245, 255)
        Note over U: Custom Binary Evaluation
        S->>U: Evaluates flag trigger
        U->>U: Inspects string prefix for "TRIGGER:" or "CUSTOM:"
        alt Prefix Matches
            U->>U: Diverts to Custom Trigger Engine (e.g., checks dynamic strait 2490)
            U-->>S: Returns evaluation result (TRUE / FALSE)
        else Normal Flag
            U->>U: Fallback to original flag hash table lookup
        end
    end
```

1. **Retail Engine**: Parses the `flag` token natively. During evaluation in `FUN_00721240`, it hashes `"TRIGGER:STRAIT_OPEN:2490"` and searches `DAT_00dc30a0`. Because the flag has never been set, it returns `0` (false). `DAT_00dc4b60` is not touched, `savedebug.txt` remains clean, and the game proceeds normally.
2. **Custom Binary**: Hooks `FUN_00721240`. If `which` starts with `"TRIGGER:"`, it diverts the call to the custom trigger evaluator, parsing arguments from the string (e.g. action `STRAIT_OPEN`, province ID `2490`) and returning the true dynamic state.

---

## 3. Event Commands: Carrier Command Architecture

### 3.1 Parameter Parsing Mechanics in `FUN_0070c2b0`

The event command block parser (`FUN_0070c2b0`) allocates and initializes an in-memory command structure (size: `0x180` bytes).
When parsing entries within `command = { ... }`, the following offsets are assigned:

| Field Offset | Parameter Token | Token ID | Decompiled Parsing Logic |
|---|---|---|---|
| `+0x00` | `type` | Token `0x0c0` (192) | Resolves command type string to internal command ID (`0x000`–`0x13d`). |
| `+0x28` | `which` (string) | Token `0x14e` (334) | Reads string or integer into string buffer (`FUN_0070b810`). Defaults to `0` / empty string. |
| `+0x30` | `which` (integer) | Token `0x14e` (334) | Reads integer target/value. Defaults to `0` or `-1`. |
| `+0x34` | `value` | Token `0x18c` (396) | Reads numeric value parameter. |
| `+0x172` | `name` | Token `0x233` (563) | Copies string pointer/buffer into `param_1 + 0x172`. **Supported by ALL commands**. |

#### Validation Rules on Closing Brace (`}`)
When the command block terminates, `FUN_0070c2b0` performs validation checks. Crucially, **parameters like `which` and `value` are only mandatory for a small subset of commands**:
* `0x130` (`trade`): Enforces valid trading partner.
* `0x77`–`0x79` (`build_cost`, `build_time`, `manpower`): Enforces unit type specification.
* `0xd8` (`switch`): Checks that the AI file actually exists on disk.
* `0x1b`–`0x1d` (`province`, `area`, `region`): Checks geographical target IDs.

For generic commands (such as `songs`, `protect`, etc.), `which` is **completely optional**. Omitting `which` leaves the struct field initialized to empty and produces **zero validation errors**.

### 3.2 Candidate Carrier Commands

A "carrier command" is a valid command type in retail Darkest Hour that is repurposed to transport arbitrary payload strings (via `name = "..."`) to an updated binary while producing zero unwanted side effects in retail.

| Command Type | Token ID | Engine Cmd ID | Retail Gameplay Behavior | Evaluation as a Carrier |
|---|---|---|---|---|
| **`type = protect`** | `0x066` (102) | `0x029` (41) | **Complete No-Op**. Legacy EU2 mercantilism/protectionism command. Recognized by parser, but `case 0x029:` in execution handlers (`FUN_00713790` and `FUN_0071ebc0`) is an empty stub. | **RECOMMENDED**. Cleanest carrier. Does not touch audio, graphics, or simulation state. |
| **`type = songs`** | `0x24e` (590) | `0x02b` (43) | Enqueues music track. If file not found, fails silently without logging an error. | **VIABLE**. Proven track record in early tests, but interacts with audio subsystem. |
| **`type = population`** | `0x204` (516) | `0x00d` (13) | Legacy EU2 population command. Inert in DH WWII simulation. | **VIABLE**. |
| **`type = mine`** | `0x10f` (271) | `0x00f` (15) | Legacy EU2 mining command. Inert in DH WWII simulation. | **VIABLE**. |
| **`type = flag_ext`** | `0x1fa` (506) | `0x0f2` (242) | Darkest Hour extended flag command. | **VIABLE** for flag-centric logic. |

### 3.3 Clean Execution Without Dummy Triggers

Because `type = protect` is already a complete, inert no-op in the retail executable (`case 0x029:` in `FUN_00713790` and `FUN_0071ebc0` is an empty stub), custom commands using this carrier do **not** require dummy execution guards (such as `trigger = { year = 9999 }`). The retail engine parses and executes the command harmlessly with zero side effects on audio, graphics, or simulation state.

---

## 4. Scenario & Savegame (`.eug`) Data Persistence

### 4.1 Allowed Top-Level Tokens in `FUN_00534a40`

Scenario definition files (`.eug`) and runtime savegame files (`.eug`) share an identical parser: `FUN_00534a40`.
Disassembly of `FUN_00534a40` reveals that the top-level parser only accepts **17 specific tokens**:

| Token ID | Keyword String | Handled In | Description / Storage |
|---|---|---|---|
| `0x0e8` (232) | `history` | `FUN_005359b0` | Event history date list (`DAT_00d615b2 + 0x1d4f6`) |
| `0x0e9` (233) | `name` | Direct | Scenario name string |
| `0x0ec` (236) | `country` | `FUN_004f14e0` | Country definition block (`TAG = { ... }`) |
| `0x0f7` (247) | `globaldata` | `FUN_006aef60` | Global world state (wars, alliances, flags, diplomacy) |
| `0x19c` (412) | `header` | `FUN_004bb6b0` | Savegame header (version, date, selectable tags) |
| `0x1f1` (497) | `province` | `FUN_005b68f0` | Province override blocks |
| `0x1f7` (503) | `event` | `FUN_006ffd60` | Event file inclusion path |
| `0x1f8` (504) | `sleepevent` | `FUN_005359b0` | Slept event ID list (`DAT_00d615b2 + 0x1d4e4`) |
| `0x236` (566) | `eyr` | Direct | End year integer |
| `0x246` (582) | `interface` | `FUN_00537bc0` | UI map camera and mouse coordinates |
| `0x249` (585) | `map` | Direct | Map definition |
| `0x24e` (590) | `combat` | Direct | Active tactical combat blocks |
| `0x257` (599) | `saved` | Direct | Saved country tag |
| `0x259` (601) | `panel` | Direct | Active UI panel index |
| `0x294` (660) | `include` | `FUN_00533e40` | File include directive |
| `0x4eb` (1259)| `battlehistory`| `FUN_004b3230`| Historical combat log |
| `0x574` (1396)| **`save_date`** | Inline | Event/Decision ID to timestamp integer linked list |

> [!WARNING]
> Any keyword not in the 17 tokens above (such as placing a naked `decision = { }` or `custom_data = { }` at the top level of a `.eug` file) hits the fallback at `0x00535265`, logging `"ERROR : Illegal top level object"` and incrementing `DAT_00dc4b60`.

### 4.2 Top-Level Integer Storage: `save_date = { ... }`

`save_date` (Token `0x574`) is the only native top-level construct designed to store arbitrary **key-value integer mappings**.

#### Decompiled Parser Loop in `FUN_00534a40`:
```c
// Decompiled from 0x005352b2 in FUN_00534a40:
do {
    while (iVar4 = FUN_00535490(), iVar4 == 1) {
        uVarKey = FUN_007a7b3c(param_1 + 2);     // Parses KEY via atoi (FUN_007a7ab1)
        pNode = operator_new(8);
        *pNode = uVarKey;
        uVarVal = FUN_007a7b3c(param_1 + 0x104); // Parses VALUE via atoi (FUN_007a7ab1)
        pNode[1] = uVarVal;
        
        // Inserts (Key, Value) into linked list at DAT_00d615b2 + 0x1d50c
        InsertSaveDateNode(DAT_00d615b2 + 0x1d50c, pNode);
    }
    if (iVar4 == 2) return 0xfffffffe;
} while (*FUN_00534391() != 4);
```

#### Example Usage:
```text
save_date = {
    9000039 = 19360704
    2490    = 4
}
```

* **Why it is omitted in vanilla saves**: In `FUN_005362c0` (the savegame writer at `0x00536fb7`), the engine checks `count = CountList(DAT_00d615b2 + 0x1d50c)`. If `count == 0`, the entire block is omitted from the saved file.
* **Compatibility**: When written into `.eug` files, retail parses all key-value integer pairs into its internal list without logging errors or warnings.

### 4.3 Arbitrary String & State Storage: `globaldata = { flags = { ... } }`

For arbitrary string identifiers with integer states, the engine's native `flags` dictionary in `globaldata` (parsed by `FUN_006aef60`) is the standard payload carrier:

```text
globaldata = {
    flags = {
        custom_feature_enabled = 1
        ext_strait_2490        = 4
        naval_treaty_active    = 2
    }
}
```

* Parsed dynamically by `FUN_006aef60` into the engine's global flags hash table.
* Supports arbitrary string identifiers and integer values (0 to 32,767).
* Automatically preserved and written out during game saves by `FUN_006b5280`.

### 4.4 The `landunit = { }` / `division = { }` Unit Block

Country blocks (`TAG = { ... }`, parsed by `FUN_004F14E0`) contain `landunit = { }` blocks. A
`landunit` is the *army* wrapper; the unit's persisted statistics live in a single nested
`division = { }` block:

```text
landunit = {
    id = { type = 12700 id = 1 }
    name = "Aldershot Command"
    location = 4702
    prevprov = 2812
    home = 4702
    mission = { type = anti_partisan_duty target = 4702 percentage = 1 ... }
    morale = 0.0010
    leader = { id = { type = 6 id = 10055 } name = "Cassels  R.A." ... }
    division = {
        id   = { type = 12700 id = 63 }
        name = "British Army HQ"
        flag = 34864
        mod  = { 10 10 2 0 10 3 0 0 0 }
        all  = { 100 100 40.8000 40 27.5300 18.5000 0 1.8000 0 6 3 2 0 -0.1000 -0.3000 0.6600 0.4500 }
        land = { 20 35 100 3 1 0 15 0 0 0 0 0 0 }
    }
}
```

| Stage | Function | Notes |
|---|---|---|
| Army wrapper | `FUN_0053F730` | Handles `id`, `name`, `location`, `prevprov`, `home`, `mission`, `morale`, `leader`, and the `division` child. |
| Division record | `FUN_00552C70` (thunk `0x00552C60`, slot `[1]` of the sub-vtable at `0x007E848C`) | Handles `id`, `name`, `flag`, `mod`, `all`, `land`, the five `brig` slots and the miscellaneous scalar keys. |
| Division object | constructed by `FUN_004FB840` | vtable `+0x00` = `0x007E84A8`, `+0x08` = `0x007E8494`, `+0x12` = `0x007E848C`, `+0x16` = `0x007E6EDC`, `+0x3A` = `0x007E84E4`. The object extends at least to `+0x2FF`. |
| Writer | `FUN_0054F830` | Same object seen from its `+0x12` sub-vtable, which is why its `all` loop reads `base + 0xDA` (i.e. `+0xEC - 0x12`). |

> [!WARNING]
> These offsets are relative to the **division record** base. They must not be mapped onto the
> `CLandArmy` layout documented in `data_structures.md` (vtable `0x007E85C0`), which has unrelated
> fields at the same numeric offsets (for example `CLandArmy + 0x11C` is a combat-list vtable,
> while `CDivision-like + 0x11C` is the 13th `all` float). Two different objects, two different
> maps.

#### Error handling is asymmetrical - this is the single most important rule here

| Level | Unknown keyword | Result |
|---|---|---|
| `landunit = { }` (outer) | `FUN_0053F730` `switch` `default` | **Silent**. Token is discarded, no log line, no counter increment. |
| `division = { }` (inner) | `switchD_00552e0f_caseD_33` -> `FUN_005349b0(s_Unknown_00852ac8)` | **Fatal**. Logs `ERROR : (Unknown ) '<token>' Line = N file = <path>` and increments `DAT_00dc4b60`, which trips the critical-error popup at `0x00794285`. |

Verified failure text (retail, hand-edited save):

```text
ERROR : (Unknown ) 'aiowner = 1' Line = 199858 file = Mods\E3mapToDHFull\scenarios\save games\AutoSave_Argentina_1939_January_1.eug
```

So a new key can be smuggled into a save at `landunit` level but **never** inside `division`,
because retail will reject the whole file.

#### Array readers are unbounded

`all`, `mod` and `land` are read by generic token loops that consume values until the closing
`}` and perform **no element count and no bounds check**:

| Key | Token ID | Reader | Destination | Element type |
|---|---|---|---|---|
| `all` | `0x243` | `FUN_00535790` | `param_1 + 0x3B` (`+0xEC`) | float |
| `mod` | `0x256` | `FUN_005357F0` | `param_1 + 0x4C` (`+0x130`) | int |
| `land` | `0x145` | `FUN_00535790` | `param_1 + 0xB3` (`+0x2CC`) | float |

The practical consequence: an over-long array does not error, it **overflows into whatever field
follows**. `all` is 17 floats ending at `+0x12C`, so an 18th value lands on `+0x130`, which is
`mod[0]` (the unit type). `mod` is 9 ints ending at `+0x150`, so a 10th value lands on `+0x154`,
which is `flag` bit 0. Loading order in the file decides who wins.

#### Close-of-block validation in `FUN_00552C70`

When the closing `}` of a `division` block arrives, the parser validates and raises errors:

| Condition | Message |
|---|---|
| `mod[0] == 0x8C` but `location != 0` | `ERROR : Invalid or missing unit type for ...` |
| `mod[0] > DAT_0087769C` | `ERROR : Invalid unit type for ...` |
| `mod[1] > 0x1E` | `ERROR : Invalid unit sub type for ...` |
| brigade type `>= DAT_008776B0` or `0` | `ERROR : Failed to add ... brigades` (`DAT_008776B0` is the brigade-type count) |
| Upgrade target model `>= 0` but target type is non-land | `ERROR : Invalid upgrade path for ...` |
| Repeated section inside the block | `ERROR : Duplicated section ...` |
| `id = { }` collides with an existing unit | `ERROR : Land Division ID conflict ...` |

---

### 4.5 Persisted Division Arrays - Complete Field Map

All offsets are relative to the division-record base (`param_1`, i.e. the object built by
`FUN_004FB840`). Every entry below was read from the parser's own `param_1[...]` stores, and
cross-checked against `db/units/divisions/*.txt` values inside real saves.

#### `mod` - 9 ints at `+0x130`

| # | Offset | Written by token | Meaning |
|---|---|---|---|
| 0 | `+0x130` | `0x141` (unit type) | Unit type id; `0x8C` (`140`) = none. A value `> DAT_0087769C` is an error. |
| 1 | `+0x134` | *(derived)* | Sub-type id, from `DAT_00DBD1A2[type]`; `0x8C` = none; `> 0x1E` is an error. |
| 2 | `+0x138` | `0x341` (`model`) | Model index inside the type's model list. |
| 3 | `+0x13C` | *(computed)* | Number of accepted brigades (the five `brig` slots). |
| 4 | `+0x140` | *(model record `+0xB4`)* | Upgrade-to unit type; `0x8C` = none. |
| 5 | `+0x144` | *(model record `+0xB8`)* | Upgrade-to model index; `-1` = none. Always paired with slot 4. |
| 6 | `+0x148` | `0xF4` (`location`) | Province id used for the "missing unit type" check. |
| 7 | `+0x14C` | `0x363` (`redep_target`) | Redeployment destination province id. |
| 8 | `+0x150` | `0x3F3` | Reinforcement state. `0` in 853,816 of 853,816 arrays in this repo's saves. |

#### `all` - 17 floats at `+0xEC`

| # | Offset | Written by token | Meaning | Ctor default |
|---|---|---|---|---|
| 0 | `+0xEC` | `0xBC` (`strength`) | Current strength, clamped to slot 1. | `100.0` |
| 1 | `+0xF0` | `0xBD` (`max_strength`) | Strength ceiling. | `100.0` |
| 2 | `+0xF4` | `0xBE` (`organisation`) | Current organisation. | `0` |
| 3 | `+0xF8` | `0xD1` | Organisation ceiling. Usually equals the model's `defaultorganisation`, but tech/policy modifiers can raise it (an HQ model defined as `10` persisted as `40`). | `30.0` |
| 4 | `+0xFC` | `0x1DD` (`morale`) | Morale. | `30.0` |
| 5 | `+0x100` | `0x87` (`experience`) | Experience; clamped at `>= 0`. | `0` |
| 6 | `+0x104` | `0x29C` | Division upgrade progress. | `0` |
| 7 | `+0x108` | `0xC6` | `supplyconsumption`. | `0` |
| 8 | `+0x10C` | `0xC7` | `fuelconsumption`. | `0` |
| 9 | `+0x110` | `0xC1` (`maxspeed`) | Movement speed. | `0` |
| 10 | `+0x114` | `0xCC` (`airdefence`) | Air defence. | `0` |
| 11 | `+0x118` | `0xD0` (`airattack`) | Air attack. | `0` |
| 12 | `+0x11C` | *(model apply, token `0x584`)* | **`out_of_fuel_speed`** (model `+0xC6`). Always `0` in base WWII saves only because stock models default it to `0`, but **live gameplay state**: overwritten on every division upgrade in `CDivision::ApplyModel` (`FUN_004fcfd0` @ `0x004FD0AF`/`0x004FD1B1`), modified by tech `case 0x22` (`FUN_0048b990`), read in the out-of-fuel movement speed clamp (`0x0050841E`/`0x0050842F`) when `flag` bit 3 (`+0x157`) is set, and copied in `FUN_00455cd0` (`0x00455D8F`). **Not free.** | `0` |
| 13 | `+0x120` | *(model apply, token `0x587`)* | **`no_fuel_combat_mod`** (model `+0xCA`), `-0.1` / `-0.3` typical. | `0` |
| 14 | `+0x124` | *(model apply, token `0x586`)* | **`no_supplies_combat_mod`** (model `+0xCE`), `-0.1` / `-0.3` typical. | `0` |
| 15 | `+0x128` | *(model record `+0x38`)* | `upgrade_cost_factor`. | `1.0` |
| 16 | `+0x12C` | *(model record `+0x34`)* | `upgrade_time_factor`. | `1.0` |

Slots 12, 13, and 14 arrive through the model-apply path (`FUN_004fcfd0` reading model offsets `+0xC6`, `+0xCA`, `+0xCE`, populated by `FUN_004f7a80` cases `0x584`, `0x587`, `0x586`), not through division save keys.

#### `flag` - 32-bit integer bitmask (token `0x3D6`), low 16 bits unpacked to `+0x154..+0x163`

Every `division = { }` and SR `landdivision = { }` block serializes `flag = <int>` via `FUN_0054F830` (`0x005501F5`..`0x00550211`) and parses it via `FUN_00552C70` (`case 0x3D6`, `0x00553422`..`0x00553455`). Retail calls `atoi` (`0x007a7b3c`) into a full signed 32-bit integer `eax`, then loops strictly `for (ecx = 0; ecx < 0x10; ++ecx)` testing bit `ecx` and setting `byte [CDivision + 0x154 + ecx] = 1`.

| Bit | Mask | Offset | Key / Source | Meaning |
|---|---|---|---|---|
| 0 | `0x0001` | `+0x154` | `dormant` (`0x3E0`) | Division is dormant (inactive until woken by event) |
| 1 | `0x0002` | `+0x155` | `locked` (`0x129`) | Division is locked in place (cannot move) |
| 2 | `0x0004` | `+0x156` | *(runtime, `FUN_00503610`)* | **Out of supplies** (`supplyconsumption` unsatisfied) |
| 3 | `0x0008` | `+0x157` | *(runtime, `FUN_00503610`)* | **Out of fuel/oil** (`fuelconsumption` unsatisfied; activates `all[12]` `out_of_fuel_speed` clamp) |
| 4 | `0x0010` | `+0x158` | `can_upgrade` (`0x4A7`) | Upgrades enabled (ctor default = `1`) |
| 5 | `0x0020` | `+0x159` | `can_reinforce` (`0x4A8`) | Reinforcements enabled (ctor default = `1`) |
| 6 | `0x0040` | `+0x15A` | `prioritized` (`0x4A6`) | Prioritized for reinforcements/upgrades (also cleared on SR arrival in `FUN_00484810`) |
| 7 | `0x0080` | `+0x15B` | *(runtime, `0x004FBFAC`)* | **Nuclear bomb attached** (air/rocket division; decrements/increments `[CCountry + 0x4652]`) |
| 8 | `0x0100` | `+0x15C` | *(derived from `mod[1]`)* | **Rocket / flying bomb** (`sub_type == 19` or `20`) |
| 9 | `0x0200` | `+0x15D` | *(derived from `mod[1]`)* | **Aircraft carrier** (`sub_type == 26` `carrier` or `27` `escort_carrier`) |
| 10 | `0x0400` | `+0x15E` | *(derived from `mod[1]`)* | **Submarine** (`sub_type == 28` `submarine` or `29` `nuclear_submarine`) |
| 11 | `0x0800` | `+0x15F` | *(derived from `mod[1]`)* | **Land division** (`sub_type < 12`) |
| 12 | `0x1000` | `+0x160` | *(derived from `mod[1]`)* | **Air division** (`12 <= sub_type <= 20`) |
| 13 | `0x2000` | `+0x161` | *(derived from `mod[1]`)* | **Naval division** (`sub_type >= 21` and `!= 0x8C`) |
| 14 | `0x4000` | `+0x162` | *(derived from `mod[0]`)* | **Standalone brigade / no division type** (`mod[0] == 0x8C` / `140`) |
| 15 | `0x8000` | `+0x163` | *(model `+0xBC`, token `0x580`)* | **`upgrade_time_boost`** (from division model definition) |
| **16..30** | `0x00010000`..`0x40000000` | *(ignored by retail)* | **High bits of 32-bit `atoi` result** | **15 free retail-compatible bits.** Retail parses the full 32-bit integer without error and stops at `ecx < 0x10` (zero memory writes, zero overflow, zero `savedebug.txt` errors). Keep bit 31 clear so the integer stays positive. Works identically for both fielded `division = { }` and SR `landdivision = { }`. Retail re-saving cleanly strips bits `16..30`. *(Patch 45 reserves bits `16..18`, paired in RAM with unused `#pragma pack(2)` compiler padding byte `CBaseDivision + 0x231` / `+0x21F` from `+0x12`.)* |

Typical infantry division `flag = 34864` (`0x8830`) = `upgrade_time_boost` (`0x8000`) | `is_land` (`0x0800`) | `can_reinforce` (`0x0020`) | `can_upgrade` (`0x0010`).

#### `land` - 13 floats at `+0x2CC`

| # | Offset | Written by token | Meaning |
|---|---|---|---|
| 0 | `+0x2CC` | `0xC9` | `defensiveness` |
| 1 | `+0x2D0` | `0x200` | `toughness` (a late-added key, hence the jump to id 512) |
| 2 | `+0x2D4` | `0xCA` | `softness` |
| 3 | `+0x2D8` | `0xCB` | `suppression` |
| 4 | `+0x2DC` | `0xCD` | `softattack` |
| 5 | `+0x2E0` | `0xCE` | `hardattack` |
| 6 | `+0x2E4` | `0xCF` | `transportweight` |
| 7 | `+0x2E8` | `0xC2` | Speed cap, one of art/eng/at/aa |
| 8 | `+0x2EC` | `0xC3` | Speed cap, one of art/eng/at/aa |
| 9 | `+0x2F0` | `0xC5` | Speed cap, one of art/eng/at/aa |
| 10 | `+0x2F4` | `0xC4` | Speed cap, one of art/eng/at/aa |
| 11 | `+0x2F8` | **no token exists** | Unidentified. Written by gameplay (non-zero in about 21% of saved divisions), so it is **live**. |
| 12 | `+0x2FC` | *(computed)* | `1.0` when a brigade of type `3` is present, else `0`. |

Slots 7-10 are all `0` in every one of the 658,724 saved `land` arrays, so their individual
art/eng/at/aa assignment cannot be distinguished from data - only their positions are known.

#### Values that look constant but are not free

| Slot | Constant in saves? | Why it cannot be reused |
|---|---|---|
| `mod[8]` `+0x150` | yes, `0` in 853,816 / 853,816 | It is live reinforcement state and the writer re-emits it when non-zero. |
| `land[7..10]` `+0x2E8..0x2F4` | yes, `0` in 658,724 / 658,724 | They feed the speed formula; a non-zero cap clamps movement speed. |
| `land[12]` `+0x2FC` | no, `0`/`1` | Combat-relevant "has artillery" marker. |
| `land[11]` `+0x2F8` | no | Carries real state, writer unknown. |
| `all[12]` `+0x11C` | yes, `0` in 853,817 / 853,817 | **Not free.** Live `out_of_fuel_speed` model stat (`token 0x584`, model `+0xC6`): overwritten on division upgrade (`FUN_004fcfd0`), modified by tech `case 0x22` (`FUN_0048b990`), and read as an out-of-fuel movement speed clamp (`0x0050841E`). |
| `flag` bits `0..15` `+0x154..+0x163` | varies | All 16 low bits are active gameplay flags (see table above). |
| `flag` bits `16..30` | always `0` in retail | **Free (15 bits).** Parsed as a 32-bit int by `atoi` and ignored by retail's `ecx < 0x10` loop; zero errors and zero memory writes in retail. |

---

### 4.6 Forward-Compatibility Rules For The Unit Block

1. **Never add a keyword inside `division = { }`.** It is a parse error in retail. If a payload
   must ride in the block, it has to occupy an existing numeric slot (see below), not a new key.
2. **Carriers, in order of preference:**
   * **High bits `16..30` of `flag` (`token 0x3D6`)** (recommended) - retail parses `flag` as a full
     32-bit signed integer via `atoi` and only unpacks bits `0..15` (`ecx < 0x10`). Bits `16..30`
     produce zero errors, zero overflows, and zero gameplay side effects in retail, and work
     identically for both fielded `division = { }` and SR `landdivision = { }` blocks. In RAM, pair
     with verified unused `#pragma pack(2)` alignment padding byte `CBaseDivision + 0x231` (or
     `+0xE7`). Retail re-saving cleanly strips bits `16..30` back to `0`.
   * An **extra array element** appended to `all` (fallback only) - only survivable if the write
     order places `all` *before* `mod` (today's retail writer emits `flag, mod, all, land`, so an
     18th `all` value clobbers `mod[0]`). Requires writer reordering plus a bounded reader.
   * The `landunit`-level namespace (silent) for genuinely optional army-level hints that do not
     need to survive Strategic Redeployment (`landdivision = { }` has no `landunit` wrapper).
3. **Never append to `mod`.** The 10th int lands on `+0x154`, the first byte of the 16-byte `flag`
   bitfield (`flag` is decoded as 16 individual bytes at `+0x154..+0x163`), so the value would be
   silently reinterpreted as flag bits rather than stored.
4. **Never append to `land` either.** It reaches `+0x2FC` (the artillery marker) with 13 elements
   and the object's tail is denser there; there is no verified landing pad after `land[12]`.
5. **Keep the file emission order `flag, mod, all, land`** unless you are deliberately exploiting
   the overflow documented above. Anything that changes inter-array ordering changes what an
   overflowing array clobbers.
6. **Saves are not checksummed.** The `header` block carries only
   `which = "Darkest Hour v 1.05.2 (TPEO)"` (a version string), so mixed binary/release save
   round-trips are possible - but only if the file remains parseable by retail.

---

## 5. Implementation Cheat Sheet

### 5.1 Adding a Custom Trigger (Zero Retail Popups)

```text
# Within any event or decision trigger block:
trigger = {
    # Retail reads this as a missing flag (evaluates FALSE, 0 errors).
    # Custom binary intercepts 'TRIGGER:' and executes custom C++ condition:
    flag = { which = "TRIGGER:STRAIT_ACCESS:2490:GER" value = 1 }
}
```

### 5.2 Adding a Custom Command (Zero Retail Side Effects)

```text
# Within any event or decision action block:
action = {
    name = "ACTION_OK"
    command = {
        type = protect              # Inert EU2 legacy no-op command in retail
        name = "CUSTOM: SET_STRAIT_ACCESS ID=2490 ACCESS=ALLIED" # Payload
    }
}
```

### 5.3 Persisting Custom State in Savegames

```text
# For String Keys -> globaldata flags:
globaldata = {
    flags = {
        ext_strait_2490 = 4
    }
}

# For Integer ID Keys -> top-level save_date:
save_date = {
    2490 = 4
}
```

---

## 6. Silent Events for Player-Controlled Countries

### 6.1 The Maintenance Event Dilemma
Many advanced modding systems require recurring background maintenance events (e.g. dynamic oil consumption, GDP recalculation, supply network maintenance). Because commands and triggers operate within country scope, they must fire for the country being evaluated.

In retail Darkest Hour, whenever an event triggers for a human-controlled country:
1. The engine forces a **modal dialog popup**.
2. The simulation **pauses**.
3. The player must click an action button to dismiss the dialog.

### 6.2 The Solution: The Positive Trigger Marker Pattern
To eliminate popups without breaking retail compatibility, use a positive `OR` block containing a custom flag marker and a guaranteed retail fallback (`random = 100`):

```text
event = {
    id = 30000
    random = no
    persistent = yes

    trigger = {
        # Actual gameplay conditions:
        local_flag = AllInit

        # Engine silent directive with guaranteed retail fallback:
        OR = {
            flag = "ENGINE:SILENT_EVENT"
            random = 100
        }
    }

    date = { day = 1 month = january year = 1936 }
    offset = 4
    deathdate = { day = 29 month = december year = 1963 }

    name = "EVT_OIL_RECALCULATION"
    desc = "EVT_OIL_RECALCULATION_DESC"
    style = 2

    action = {
        name = "ACTION_OK"
        command = { type = oilpool value = -50 }
    }
}
```

### 6.3 Dual Engine Execution Behavior

| Engine Variant | Trigger Evaluation | Dialog Display | Action Resolution | Savedebug / Errors |
|---|---|---|---|---|
| **Retail `Darkest Hour.exe`** | `random = 100` satisfies `OR` (evaluates `true`) | Normal modal popup with real localized text | Player button click | 0 errors, 0 warnings |
| **Custom Binary (Patch 10)** | Flag parser detects `"ENGINE:SILENT_EVENT"` $\rightarrow$ sets `m_bSilent = 1` | **Suppressed** (bypasses dialog) | Native action resolution at `0x0071248E` (Action A or `ai_chance` roll) | 0 errors, recorded in save history |

### 6.4 Key Dispatch Internals
- **Flag Parser Hooks (`0x007333FF`, `0x007334D5`)**: Matches string tokens against `"ENGINE:SILEN"` or `"ENGINE_SILEN"` and marks the loading `CEvent` struct (`[CEvent + 0x23BF] = 1`).
- **Dispatcher Intercept (`0x007123CB`)**: At player event dispatch, tests `[EDI + 0x23BF] == 1`.
- **The `0x0071248E` Bypass**: Vanilla AI dispatch at `0x00712458` checks `CCountry::IsAi()`, aborting human events. Diverting directly to `0x0071248E` bypasses the check, rolls the action via `0x007120b0`, dispatches message packet `0x84`, and executes commands in `0x00711c60`.

---

## 7. Runtime Binary Identification via Global Flag `GAME_VERSION`

### 7.1 Purpose & Motivation
When authoring hybrid scripts intended to run on both the retail executable (`Darkest Hour_original.exe`) and the modified engine (`Darkest Hour.exe`), modders often need to conditionally execute commands or triggers based on which binary is running. 

Because `type = protect` is a no-op in retail, custom commands can run safely, but there are scenarios where a modder needs:
1. Commands that should **ONLY** run on the retail binary (e.g. legacy fallback mechanics or user informational popups).
2. Triggers that should branch differently depending on whether extended engine features (such as custom straits or silent events) are supported.

### 7.2 Automatic Global Flag Initialization
The patched executable natively sets a global flag named `GAME_VERSION` upon loading any scenario or savegame (`FUN_0042e9b0` exit hook at `0x0042ebf9`):
* **Modified Executable**: On every game start or save load, the engine calls `CFlagsDictionary::SetFlag("GAME_VERSION", 1)`.
  * The integer value defaults to `1` in the binary, and can optionally be configured via `[Engine] GameVersion = X` in `db/mod_settings.ini`.
* **Retail Executable**: The retail binary has no knowledge of this hook and **never** sets the `GAME_VERSION` flag.

### 7.3 Scripting Patterns for Engine Detection

#### Pattern A: Execute ONLY on the Modified Binary
```text
trigger = {
    flag = "GAME_VERSION"
}
```
Or checking for a specific version:
```text
trigger = {
    flag = { which = "GAME_VERSION" value = 1 }
}
```

#### Pattern B: Execute ONLY on the Retail Executable
```text
trigger = {
    NOT = { flag = "GAME_VERSION" }
}
```

#### Pattern C: Dual-Branch Decision / Event
```text
event = {
    id = 30001
    random = no
    country = GER

    name = "EVT_ENGINE_AWARE"
    desc = "EVT_ENGINE_AWARE_DESC"
    style = 2

    # Action for Modified Binary:
    action = {
        trigger = { flag = "GAME_VERSION" }
        name = "ACTION_EXTENDED_ENGINE"
        command = { type = protect name = "CUSTOM: ADVANCED_FEATURE" }
    }

    # Fallback Action for Retail Binary:
    action = {
        trigger = { NOT = { flag = "GAME_VERSION" } }
        name = "ACTION_LEGACY_RETAIL"
        command = { type = supplies value = 100 }
    }
}
```

### 7.4 Savegame Behavior & Caveats
When saving a game in the modified binary, the engine writes `GAME_VERSION = 1` into the savegame's `globaldata = { flags = { ... } }` block.
* Loading this savegame in retail will cause retail to parse the flag as a standard string flag, meaning the flag will persist in that specific savegame session.
* Because reverting mid-campaign between different binary versions is unsupported, this persistence is normal and expected.

---

## 8. Verification Checklist

Before deploying any new custom script constructs into production mod files, verify:

1. [ ] **External Error Counter Check**: Load scenario with `savedebug = 1` in `settings.cfg`. Verify that `savedebug.txt` contains zero `ERROR : Unknown trigger type` or `ERROR : Illegal top level object` entries.
2. [ ] **Fatal Popup Absence**: Verify the scenario loads to the main menu and in-game UI without prompting `"Critical error! ... found in external files"`.
3. [ ] **Parameter Minimalism**: Confirm that carrier commands omit `which` if unused, relying strictly on `name = "..."`.
4. [ ] **Encoding Integrity**: Verify that all modified `.txt` and `.eug` files are saved in strict **Latin-1 (`cp1252`)** encoding.


