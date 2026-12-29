// dh_perf.cpp - Zero-dependency 32-bit x86 performance sidecar for Darkest Hour v1.05.2 (Patch 58)
// Strictly preserves gameplay, AI, RNG, g_pGraphTable, and multiplayer lockstep behavior.
// Imports ONLY: KERNEL32.dll, USER32.dll, GDI32.dll.
// If dh_perf.dll is removed, Patch 58's .mod bootstrap falls back cleanly to Patch 57.

#include <windows.h>
#include <emmintrin.h>
#include <intrin.h>
#include <stdint.h>
#include <string.h>
#include <stdio.h>

// ============================================================================
// Game constants & globals (Darkest Hour v1.05.2, checksum TENE + Patches 1..57)
// ============================================================================
static constexpr uintptr_t ADDR_INI_PATH          = 0x00880830;
static constexpr uintptr_t ADDR_PROV_BASE         = 0x00AB27B4;
static constexpr uintptr_t ADDR_PROV_COUNT        = 0x00877690;
static constexpr uintptr_t ADDR_PROV_STRIDE       = 0x4B2;
static constexpr uint32_t  MAX_PROV_ID            = 0x1F54; // 8020

// Display / Present globals
static constexpr uintptr_t ADDR_DRAW_ENABLED      = 0x0087B63C;
static constexpr uintptr_t ADDR_IS_WINDOWED       = 0x0088FAE8;
static constexpr uintptr_t ADDR_MAIN_HWND         = 0x00DC4A58;
static constexpr uintptr_t ADDR_BACKBUFFER_PTR    = 0x00BD1BAC;
static constexpr uintptr_t ADDR_RECT_L            = 0x00BD1530;
static constexpr uintptr_t ADDR_RECT_T            = 0x00BD1534;
static constexpr uintptr_t ADDR_RECT_R            = 0x00BD1538;
static constexpr uintptr_t ADDR_RECT_B            = 0x00BD153C;
static constexpr uintptr_t ADDR_SW_CURSOR_CUR     = 0x00BD1BC0;
static constexpr uintptr_t ADDR_SW_CURSOR_MAX     = 0x00BD1BBC;
static constexpr uintptr_t ADDR_IS_RGB555         = 0x00857744;

// Camera globals (for idle hover hit-test cache)
static constexpr uintptr_t ADDR_MAP_CAM_X         = 0x00847858;
static constexpr uintptr_t ADDR_MAP_CAM_Y         = 0x0084785C;
static constexpr uintptr_t ADDR_MAP_ZOOM          = 0x00A98464;

// Hook targets & fallbacks
static constexpr uintptr_t FN_PRESENT             = 0x00583F10;
static constexpr uintptr_t FN_PRESENT_RECT        = 0x00584050; // loading progress present
static constexpr uintptr_t FN_PROGRESSBAR_ROWLOAD  = 0x006FE11C; // mov edx,[ecx+4] (width)
static constexpr uintptr_t FN_PROGRESSBAR_ROWSTEP  = 0x006FE17F; // lea ebx,[edx+edx]
static constexpr uintptr_t FN_SPRITE_BLIT_8TO16   = 0x00406C00;
static constexpr uintptr_t FN_HOVER_CALLSITE      = 0x006521C5;
static constexpr uintptr_t FN_HITTEST_ENTITIES    = 0x00652570;

static constexpr uintptr_t FN_LIST_CONTAINS_INT   = 0x00417580;
static constexpr uintptr_t FN_LIST_CONTAINS_PTR   = 0x00459ED0;
static constexpr uintptr_t FN_LIST_FINDFROM_INT   = 0x004175C0;
static constexpr uintptr_t FN_LIST_FINDFROM_PTR   = 0x00459F10;
static constexpr uintptr_t VT_CMP_INT             = 0x004173D0;
static constexpr uintptr_t VT_CMP_PTR             = 0x00457E50;
static constexpr uintptr_t P57B_FALLBACK_INT      = 0x00DF2CC8;
static constexpr uintptr_t P57B_FALLBACK_PTR      = 0x00DF2CFB;
static constexpr uintptr_t ADDR_CURSOR_ARRAY      = 0x00BD1960;
static constexpr uintptr_t ADDR_COLORKEY_16       = 0x0088CEE8;

static constexpr uintptr_t FN_STRICMP             = 0x007A8730;
static constexpr uintptr_t FN_STRICMP_CRT_BODY    = 0x007A8735;
static constexpr uintptr_t ADDR_CRT_LOCALE_CTYPE  = 0x00DC5218;

static constexpr uintptr_t FN_UNIT_NAME_PICKER    = 0x005BF525;
static constexpr uintptr_t FN_UNIT_NAME_EXISTS    = 0x005BEAED;

static constexpr uintptr_t FN_IDMGR_FIND          = 0x00429490;
static constexpr uintptr_t FN_IDMGR_INSERT        = 0x004293B0;
static constexpr uintptr_t FN_IDMGR_REMOVE        = 0x00429410;
static constexpr uintptr_t ADDR_IDMGR_INIT_B1     = 0x00428742; // imm32 0x1FFF
static constexpr uintptr_t ADDR_IDMGR_INIT_S1     = 0x00428749; // imm32 0x7FFC
static constexpr uintptr_t ADDR_IDMGR_INIT_S2     = 0x004287A4; // imm32 0x7FFC
static constexpr uintptr_t FN_NEW                 = 0x007A635C;
static constexpr uintptr_t FN_DELETE              = 0x00796CD8;

static constexpr uintptr_t FN_P18_NEIGH_INIT      = 0x00DD010C;
static constexpr uintptr_t FN_P18_NEIGH_NEXT      = 0x00DD0152;

// A* patch sites inside FUN_00431220
static constexpr uintptr_t ADDR_ASTAR_HEAP_PTR    = 0x00893764;
static constexpr uintptr_t ADDR_ASTAR_HEAP_CNT    = 0x00893768;
static constexpr uintptr_t ADDR_ASTAR_SIFTUP1     = 0x0043128F;
static constexpr uintptr_t ADDR_ASTAR_SIFTDN1     = 0x00431326;
static constexpr uintptr_t ADDR_ASTAR_SIFTDN2     = 0x00431348;
static constexpr uintptr_t ADDR_ASTAR_SIFTUP2     = 0x004314B6;
static constexpr uintptr_t ADDR_ASTAR_EDGE_LOOKUP = 0x004313E5;

// Map scroll speed & unfocused cursor freeze sites (Patch 58.2)
static constexpr uintptr_t FN_MAP_SCROLL          = 0x004D8E20;
static constexpr uintptr_t CALL_SCROLL_DRAG       = 0x004D7C3F;
static constexpr uintptr_t CALL_SCROLL_EDGE       = 0x004D7CDD;
static constexpr uintptr_t CALL_SCROLL_MOUSEMOVE  = 0x004D8347;
static constexpr uintptr_t FN_MOUSE_UPDATE        = 0x00581AB0;
static constexpr uintptr_t ADDR_MOUSE_LOCKED_DRAG = 0x00BD13F0;
static constexpr uintptr_t CALL_SWCUR_GETPOS      = 0x0057A2AB;

// Map renderer globals used to guard ScrollMapSurface 1-tile/frame invariant (Patch 58.2b)
static constexpr uintptr_t ADDR_MAP_DIRTY_FLAG    = 0x008477B0; // uint8_t G_MAP_DIRTY_FLAG
static constexpr uintptr_t ADDR_MAP_PREV_X        = 0x008479F8; // int32_t prev_cam_x
static constexpr uintptr_t ADDR_MAP_PREV_Y        = 0x008479FC; // int32_t prev_cam_y
static constexpr int32_t   MAP_WORLD_WIDTH        = 0x7500;     // 29952 px (0x004E0144)

// ============================================================================
// Configuration
// ============================================================================
static int g_cfg_async_present    = 1;
static int g_cfg_fast_hittest     = 1;
static int g_cfg_fast_blit        = 1;
static int g_cfg_fast_list        = 1;
static int g_cfg_fast_stem        = 1;
static int g_cfg_fast_stricmp     = 1;
static int g_cfg_fast_astar_id    = 1;
static int g_cfg_verify_lists     = 0;
static int g_cfg_scroll_speed     = 100; // 100 = ~30 tile-steps/sec, 0 = uncapped
static int g_cfg_freeze_unfocused = 1;   // 1 = freeze cursor & scroll when unfocused

// ============================================================================
// Low-level x86 patching helpers (fail-safe byte validation)
// ============================================================================
static bool WriteBytes(uintptr_t addr, const void* data, size_t len) {
    DWORD oldProt = 0;
    if (!VirtualProtect(reinterpret_cast<void*>(addr), len, PAGE_EXECUTE_READWRITE, &oldProt))
        return false;
    memcpy(reinterpret_cast<void*>(addr), data, len);
    FlushInstructionCache(GetCurrentProcess(), reinterpret_cast<void*>(addr), len);
    DWORD dummy = 0;
    VirtualProtect(reinterpret_cast<void*>(addr), len, oldProt, &dummy);
    return true;
}

static bool MatchBytes(uintptr_t addr, const uint8_t* expected, size_t len) {
    return memcmp(reinterpret_cast<const void*>(addr), expected, len) == 0;
}

static uint8_t g_tramp_buf[4096];
static size_t  g_tramp_off = 0;
static bool    g_tramp_exec = false;

static void* AllocTrampoline(const uint8_t* prologue, size_t pro_len, uintptr_t resume_va) {
    if (!g_tramp_exec) {
        DWORD oldProt = 0;
        VirtualProtect(g_tramp_buf, sizeof(g_tramp_buf), PAGE_EXECUTE_READWRITE, &oldProt);
        g_tramp_exec = true;
    }
    size_t need = pro_len + 5;
    if (g_tramp_off + need > sizeof(g_tramp_buf))
        return nullptr;
    uint8_t* t = g_tramp_buf + g_tramp_off;
    g_tramp_off += (need + 15) & ~size_t(15);
    memcpy(t, prologue, pro_len);
    t[pro_len] = 0xE9;
    int32_t rel = static_cast<int32_t>(resume_va - (reinterpret_cast<uintptr_t>(t) + pro_len + 5));
    memcpy(t + pro_len + 1, &rel, 4);
    FlushInstructionCache(GetCurrentProcess(), t, need);
    return t;
}

static bool InstallJmp(uintptr_t target, const void* detour, size_t patch_len = 5) {
    if (patch_len < 5) return false;
    uint8_t buf[32];
    if (patch_len > sizeof(buf)) return false;
    memset(buf, 0x90, patch_len);
    buf[0] = 0xE9;
    int32_t rel = static_cast<int32_t>(reinterpret_cast<uintptr_t>(detour) - (target + 5));
    memcpy(buf + 1, &rel, 4);
    return WriteBytes(target, buf, patch_len);
}

static bool InstallCall(uintptr_t target, const void* detour) {
    uint8_t buf[5];
    buf[0] = 0xE8;
    int32_t rel = static_cast<int32_t>(reinterpret_cast<uintptr_t>(detour) - (target + 5));
    memcpy(buf + 1, &rel, 4);
    return WriteBytes(target, buf, 5);
}

static bool InstallJmpHookChecked(uintptr_t target, const uint8_t* expected, size_t pro_len,
                                  const void* detour, void** out_tramp) {
    if (!MatchBytes(target, expected, pro_len))
        return false;
    if (out_tramp) {
        void* tr = AllocTrampoline(expected, pro_len, target + pro_len);
        if (!tr) return false;
        *out_tramp = tr;
    }
    return InstallJmp(target, detour, pro_len);
}

// ============================================================================
// Verification logger (used only when VerifyShadowLists = 1)
// ============================================================================
static CRITICAL_SECTION g_log_cs;
static bool g_log_cs_init = false;

static void AppendVerifyLog(const char* line) {
    if (!g_log_cs_init) return;
    EnterCriticalSection(&g_log_cs);
    HANDLE h = CreateFileA("dh_perf_verify.log", FILE_APPEND_DATA, FILE_SHARE_READ,
                           nullptr, OPEN_ALWAYS, FILE_ATTRIBUTE_NORMAL, nullptr);
    if (h != INVALID_HANDLE_VALUE) {
        DWORD wr = 0;
        WriteFile(h, line, static_cast<DWORD>(strlen(line)), &wr, nullptr);
        CloseHandle(h);
    }
    LeaveCriticalSection(&g_log_cs);
}

// ============================================================================
// Module R1: Direct 32-bit GDI Present + Triple-Buffered Async Thread
// ============================================================================
typedef void (__thiscall *FnPresent)(void* self);
typedef void (__stdcall *FnPresentRect)(void* rect);
typedef void* (__thiscall *FnSurfLock)(void* self);
typedef void  (__thiscall *FnSurfUnlock)(void* self);

static FnPresent g_orig_present = nullptr;
static FnPresentRect g_orig_present_rect = nullptr;

// Optional cached custom cursor sprite (bd1960[0], 40x40 16-bit RGB565/555)
static uint16_t  g_cur_px[64 * 64];
static int       g_cur_w = 0;
static int       g_cur_h = 0;
static uint16_t  g_cur_key = 0;
static volatile LONG g_cur_ready = 0;
static volatile LONG g_cur_active = 0;
static void*     g_cur_surf_cached = nullptr;

static uint16_t* g_tb_slots[3] = { nullptr, nullptr, nullptr };
static int       g_tb_w = 0;
static int       g_tb_h = 0;
static int       g_tb_write_idx = 0;
static int       g_tb_read_idx = 1;
static int       g_tb_ready_idx = -1; // -1 = none, else 0..2
static CRITICAL_SECTION g_tb_cs;
static bool      g_tb_cs_init = false;
static volatile LONG g_tb_is555 = 0;
static volatile HWND g_tb_hwnd = nullptr;

static HANDLE    g_present_evt = nullptr;
static HANDLE    g_shutdown_evt = nullptr;
static HANDLE    g_present_thread = nullptr;
static volatile LONG g_present_running = 0;

static HDC       g_dib_dc = nullptr;
static HBITMAP   g_dib_bmp = nullptr;
static uint32_t* g_dib_bits = nullptr;
static int       g_dib_w = 0;
static int       g_dib_h = 0;

static void EnsureDib(int w, int h) {
    if (g_dib_dc && g_dib_bmp && g_dib_w == w && g_dib_h == h)
        return;
    if (g_dib_bmp) {
        DeleteObject(g_dib_bmp);
        g_dib_bmp = nullptr;
        g_dib_bits = nullptr;
    }
    if (!g_dib_dc) {
        g_dib_dc = CreateCompatibleDC(nullptr);
    }
    BITMAPINFO bmi;
    memset(&bmi, 0, sizeof(bmi));
    bmi.bmiHeader.biSize = sizeof(BITMAPINFOHEADER);
    bmi.bmiHeader.biWidth = w;
    bmi.bmiHeader.biHeight = -h; // top-down
    bmi.bmiHeader.biPlanes = 1;
    bmi.bmiHeader.biBitCount = 32;
    bmi.bmiHeader.biCompression = BI_RGB;
    void* bits = nullptr;
    g_dib_bmp = CreateDIBSection(g_dib_dc, &bmi, DIB_RGB_COLORS, &bits, nullptr, 0);
    if (g_dib_bmp && bits) {
        SelectObject(g_dib_dc, g_dib_bmp);
        g_dib_bits = static_cast<uint32_t*>(bits);
        g_dib_w = w;
        g_dib_h = h;
    }
}

static void Convert565ToBGRX32_SSE2(const uint16_t* src, uint32_t* dst, int count) {
    const __m128i m5  = _mm_set1_epi16(0x001F);
    const __m128i m6  = _mm_set1_epi16(0x003F);
    const __m128i alpha = _mm_set1_epi16(static_cast<short>(0xFF00));
    int i = 0;
    for (; i + 8 <= count; i += 8) {
        __m128i p = _mm_loadu_si128(reinterpret_cast<const __m128i*>(src + i));
        __m128i b5 = _mm_and_si128(p, m5);
        __m128i b  = _mm_or_si128(_mm_slli_epi16(b5, 3), _mm_srli_epi16(b5, 2));
        __m128i g6 = _mm_and_si128(_mm_srli_epi16(p, 5), m6);
        __m128i g  = _mm_or_si128(_mm_slli_epi16(g6, 2), _mm_srli_epi16(g6, 4));
        __m128i r5 = _mm_and_si128(_mm_srli_epi16(p, 11), m5);
        __m128i r  = _mm_or_si128(_mm_slli_epi16(r5, 3), _mm_srli_epi16(r5, 2));
        __m128i gb = _mm_or_si128(_mm_slli_epi16(g, 8), b);
        __m128i xr = _mm_or_si128(alpha, r);
        _mm_storeu_si128(reinterpret_cast<__m128i*>(dst + i),     _mm_unpacklo_epi16(gb, xr));
        _mm_storeu_si128(reinterpret_cast<__m128i*>(dst + i + 4), _mm_unpackhi_epi16(gb, xr));
    }
    for (; i < count; ++i) {
        uint32_t p = src[i];
        uint32_t r = (p >> 11) & 31; r = (r << 3) | (r >> 2);
        uint32_t g = (p >> 5)  & 63; g = (g << 2) | (g >> 4);
        uint32_t b =  p        & 31; b = (b << 3) | (b >> 2);
        dst[i] = 0xFF000000u | (r << 16) | (g << 8) | b;
    }
}

static void Convert555ToBGRX32_SSE2(const uint16_t* src, uint32_t* dst, int count) {
    const __m128i m5  = _mm_set1_epi16(0x001F);
    const __m128i alpha = _mm_set1_epi16(static_cast<short>(0xFF00));
    int i = 0;
    for (; i + 8 <= count; i += 8) {
        __m128i p = _mm_loadu_si128(reinterpret_cast<const __m128i*>(src + i));
        __m128i b5 = _mm_and_si128(p, m5);
        __m128i b  = _mm_or_si128(_mm_slli_epi16(b5, 3), _mm_srli_epi16(b5, 2));
        __m128i g5 = _mm_and_si128(_mm_srli_epi16(p, 5), m5);
        __m128i g  = _mm_or_si128(_mm_slli_epi16(g5, 3), _mm_srli_epi16(g5, 2));
        __m128i r5 = _mm_and_si128(_mm_srli_epi16(p, 10), m5);
        __m128i r  = _mm_or_si128(_mm_slli_epi16(r5, 3), _mm_srli_epi16(r5, 2));
        __m128i gb = _mm_or_si128(_mm_slli_epi16(g, 8), b);
        __m128i xr = _mm_or_si128(alpha, r);
        _mm_storeu_si128(reinterpret_cast<__m128i*>(dst + i),     _mm_unpacklo_epi16(gb, xr));
        _mm_storeu_si128(reinterpret_cast<__m128i*>(dst + i + 4), _mm_unpackhi_epi16(gb, xr));
    }
    for (; i < count; ++i) {
        uint32_t p = src[i];
        uint32_t r = (p >> 10) & 31; r = (r << 3) | (r >> 2);
        uint32_t g = (p >> 5)  & 31; g = (g << 3) | (g >> 2);
        uint32_t b =  p        & 31; b = (b << 3) | (b >> 2);
        dst[i] = 0xFF000000u | (r << 16) | (g << 8) | b;
    }
}

static DWORD WINAPI PresentWorkerProc(LPVOID) {
    HANDLE waits[2] = { g_shutdown_evt, g_present_evt };
    for (;;) {
        DWORD wr = WaitForMultipleObjects(2, waits, FALSE, INFINITE);
        if (wr == WAIT_OBJECT_0) break;
        if (wr != WAIT_OBJECT_0 + 1) continue;

        int idx = -1;
        EnterCriticalSection(&g_tb_cs);
        if (g_tb_ready_idx >= 0 && g_tb_ready_idx <= 2) {
            idx = g_tb_ready_idx;
            g_tb_ready_idx = -1;
            g_tb_read_idx = idx;
        }
        LeaveCriticalSection(&g_tb_cs);
        if (idx < 0) continue;
        int w = g_tb_w;
        int h = g_tb_h;
        HWND hwnd = g_tb_hwnd;
        uint16_t* src = g_tb_slots[idx];
        if (!src || w <= 0 || h <= 0 || !hwnd || !IsWindow(hwnd) || IsIconic(hwnd))
            continue;

        EnsureDib(w, h);
        if (!g_dib_bits || !g_dib_dc) continue;

        if (g_tb_is555)
            Convert555ToBGRX32_SSE2(src, g_dib_bits, w * h);
        else
            Convert565ToBGRX32_SSE2(src, g_dib_bits, w * h);

        // Composite DH's custom 40x40 cursor sprite onto the 32-bit DIB if active
        if (g_cur_active && g_cur_ready) {
            static int s_last_cur_x = -1;
            static int s_last_cur_y = -1;
            if (!g_cfg_freeze_unfocused || GetForegroundWindow() == hwnd) {
                POINT pt;
                if (GetCursorPos(&pt) && ScreenToClient(hwnd, &pt)) {
                    s_last_cur_x = pt.x;
                    s_last_cur_y = pt.y;
                }
            }
            if (s_last_cur_x >= 0 && s_last_cur_y >= 0) {
                int cw = g_cur_w, ch = g_cur_h;
                uint16_t ckey = g_cur_key;
                bool is555 = (g_tb_is555 != 0);
                for (int cy = 0; cy < ch; ++cy) {
                    int dy = s_last_cur_y + cy;
                    if (static_cast<unsigned>(dy) >= static_cast<unsigned>(h)) continue;
                    const uint16_t* srow = g_cur_px + cy * cw;
                    uint32_t* drow = g_dib_bits + dy * w;
                    for (int cx = 0; cx < cw; ++cx) {
                        int dx = s_last_cur_x + cx;
                        if (static_cast<unsigned>(dx) >= static_cast<unsigned>(w)) continue;
                        uint16_t p = srow[cx];
                        if (p == ckey) continue;
                        uint32_t r, g, b;
                        if (is555) {
                            r = (p >> 10) & 31; r = (r << 3) | (r >> 2);
                            g = (p >> 5)  & 31; g = (g << 3) | (g >> 2);
                            b =  p        & 31; b = (b << 3) | (b >> 2);
                        } else {
                            r = (p >> 11) & 31; r = (r << 3) | (r >> 2);
                            g = (p >> 5)  & 63; g = (g << 2) | (g >> 4);
                            b =  p        & 31; b = (b << 3) | (b >> 2);
                        }
                        drow[dx] = 0xFF000000u | (r << 16) | (g << 8) | b;
                    }
                }
            }
        }

        HDC hdc = GetDC(hwnd);
        if (hdc) {
            BitBlt(hdc, 0, 0, w, h, g_dib_dc, 0, 0, SRCCOPY);
            ReleaseDC(hwnd, hdc);
        }
    }
    return 0;
}

static bool EnsureTripleBuffer(int w, int h) {
    if (g_tb_slots[0] && g_tb_w == w && g_tb_h == h)
        return true;
    // Wait briefly if worker is running while resizing (rare, only on resolution change)
    if (g_tb_slots[0]) {
        return false; // fall back to vanilla DDraw on dynamic resolution resize
    }
    size_t bytes = static_cast<size_t>(w) * static_cast<size_t>(h) * 2;
    for (int i = 0; i < 3; ++i) {
        g_tb_slots[i] = static_cast<uint16_t*>(VirtualAlloc(nullptr, bytes, MEM_COMMIT | MEM_RESERVE, PAGE_READWRITE));
        if (!g_tb_slots[i]) return false;
    }
    g_tb_w = w;
    g_tb_h = h;
    g_tb_write_idx = 0;
    g_tb_read_idx = 1;
    g_tb_ready_idx = -1;
    if (!g_tb_cs_init) {
        InitializeCriticalSection(&g_tb_cs);
        g_tb_cs_init = true;
    }
    if (!g_present_evt) g_present_evt = CreateEventW(nullptr, FALSE, FALSE, nullptr);
    if (!g_shutdown_evt) g_shutdown_evt = CreateEventW(nullptr, TRUE, FALSE, nullptr);
    if (!g_present_thread && g_present_evt && g_shutdown_evt) {
        g_present_running = 1;
        g_present_thread = CreateThread(nullptr, 64 * 1024, PresentWorkerProc, nullptr, 0, nullptr);
        if (g_present_thread)
            SetThreadPriority(g_present_thread, THREAD_PRIORITY_ABOVE_NORMAL);
    }
    return g_present_thread != nullptr;
}

static void MaybeCacheCursorSprite(uint8_t* curSurf) {
    if (!curSurf || curSurf == g_cur_surf_cached) return;
    int cw = *reinterpret_cast<int*>(curSurf + 0x04);
    int ch = *reinterpret_cast<int*>(curSurf + 0x08);
    int cbpp = *reinterpret_cast<int*>(curSurf + 0x10);
    if (cbpp != 16 || cw <= 0 || ch <= 0 || cw > 64 || ch > 64) return;
    void** cvt = *reinterpret_cast<void***>(curSurf);
    const uint8_t* csrc = static_cast<const uint8_t*>(reinterpret_cast<FnSurfLock>(cvt[2])(curSurf));
    int cpitch = *reinterpret_cast<int*>(curSurf + 0x18);
    if (csrc && cpitch >= cw * 2) {
        for (int y = 0; y < ch; ++y) {
            memcpy(g_cur_px + y * cw, csrc + y * cpitch, static_cast<size_t>(cw) * 2);
        }
        g_cur_w = cw;
        g_cur_h = ch;
        // Bottom-right corner pixel (cw-1, ch-1) on DH's cursor sheet is the transparent colorkey (0x07E0/0x03E0)
        // (top-left (0,0) is the cursor hotspot/tip!).
        g_cur_key = g_cur_px[static_cast<size_t>(cw) * static_cast<size_t>(ch) - 1u];
        g_cur_surf_cached = curSurf;
        InterlockedExchange(&g_cur_ready, 1);
    }
    reinterpret_cast<FnSurfUnlock>(cvt[3])(curSurf);
}

static bool AsyncPresentCore() {
    int windowed = *reinterpret_cast<int*>(ADDR_IS_WINDOWED);
    int sw_cur   = *reinterpret_cast<int*>(ADDR_SW_CURSOR_CUR);
    int sw_max   = *reinterpret_cast<int*>(ADDR_SW_CURSOR_MAX);
    HWND hwnd    = *reinterpret_cast<HWND*>(ADDR_MAIN_HWND);
    uint8_t* bb  = *reinterpret_cast<uint8_t**>(ADDR_BACKBUFFER_PTR);

    if (!windowed || !hwnd || IsIconic(hwnd) || !bb)
        return false;

    int w   = *reinterpret_cast<int*>(bb + 0x04);
    int h   = *reinterpret_cast<int*>(bb + 0x08);
    int bpp = *reinterpret_cast<int*>(bb + 0x10);
    if (bpp != 16 || w <= 0 || h <= 0)
        return false;

    if (!EnsureTripleBuffer(w, h))
        return false;

    // Preserve DAT_00BD1530..153C identically (used by mouse coordinate transforms)
    RECT rc;
    GetWindowRect(hwnd, &rc);
    int top  = GetSystemMetrics(SM_CYFRAME) + GetSystemMetrics(SM_CYCAPTION) + rc.top;
    int left = rc.left + 4;
    *reinterpret_cast<int*>(ADDR_RECT_L) = left;
    *reinterpret_cast<int*>(ADDR_RECT_T) = top;
    *reinterpret_cast<int*>(ADDR_RECT_R) = left + w;
    *reinterpret_cast<int*>(ADDR_RECT_B) = top + h;

    bool has_sw_cur = (sw_cur > 0 && sw_cur < sw_max);
    if (has_sw_cur && !g_cur_ready) {
        uint8_t* curSurf = *reinterpret_cast<uint8_t**>(ADDR_CURSOR_ARRAY);
        MaybeCacheCursorSprite(curSurf);
    }
    g_cur_active = has_sw_cur ? 1 : 0;

    void** vt = *reinterpret_cast<void***>(bb);
    FnSurfLock fnLock = reinterpret_cast<FnSurfLock>(vt[2]);
    FnSurfUnlock fnUnlock = reinterpret_cast<FnSurfUnlock>(vt[3]);
    const uint8_t* src = static_cast<const uint8_t*>(fnLock(bb));
    int pitch = *reinterpret_cast<int*>(bb + 0x18);
    if (!src || pitch < w * 2) {
        fnUnlock(bb);
        return false;
    }

    uint16_t* dst = g_tb_slots[g_tb_write_idx];
    size_t rowBytes = static_cast<size_t>(w) * 2;
    if (pitch == static_cast<int>(rowBytes)) {
        memcpy(dst, src, rowBytes * static_cast<size_t>(h));
    } else {
        uint8_t* d = reinterpret_cast<uint8_t*>(dst);
        for (int y = 0; y < h; ++y) {
            memcpy(d, src, rowBytes);
            d += rowBytes;
            src += pitch;
        }
    }
    fnUnlock(bb);

    g_tb_is555 = (*reinterpret_cast<int*>(ADDR_IS_RGB555) == 1) ? 1 : 0;
    g_tb_hwnd  = hwnd;

    // Race-free triple-buffer handoff (CS only held across 3 int swaps)
    EnterCriticalSection(&g_tb_cs);
    int old_ready = g_tb_ready_idx;
    g_tb_ready_idx = g_tb_write_idx;
    if (old_ready >= 0 && old_ready <= 2) {
        g_tb_write_idx = old_ready;
    } else {
        g_tb_write_idx = 3 - g_tb_read_idx - g_tb_write_idx;
    }
        LeaveCriticalSection(&g_tb_cs);
    SetEvent(g_present_evt);
    return true;
}

static void __fastcall Hook_Present(void* self, void* /*edx*/) {
    if (*reinterpret_cast<int*>(ADDR_DRAW_ENABLED) == 0)
        return;
    if (!AsyncPresentCore())
        g_orig_present(self);
}

// FUN_00584050: Present with update rect. The loading screen progress redraws use
// this instead of FUN_00583F10; it presents via DirectDraw directly, bypassing R1.
// Route it through R1 too so the full backbuffer is shown.
static void __stdcall Hook_PresentRect(void* rect) {
    if (*reinterpret_cast<int*>(ADDR_DRAW_ENABLED) == 0)
        return;
    if (!AsyncPresentCore())
        g_orig_present_rect(rect);
}


// ============================================================================
// Module R2: Idle-Mouse Per-Frame Hover Hit-Test Cache (0x006521C5)
// ============================================================================
typedef uint32_t (__thiscall *FnHitTestEntities)(void* self, int mx, int my);
static FnHitTestEntities g_orig_hittest = reinterpret_cast<FnHitTestEntities>(FN_HITTEST_ENTITIES);

static void*    g_ht_self = nullptr;
static int      g_ht_mx = -99999, g_ht_my = -99999;
static int      g_ht_camx = 0, g_ht_camy = 0, g_ht_zoom = 0;
static DWORD    g_ht_tick = 0;
static uint32_t g_ht_ret = 0;
static bool     g_ht_was_empty = false;

static uint32_t __fastcall Hook_HoverHitTest(void* self, void* /*edx*/, int mx, int my) {
    int camx = *reinterpret_cast<int*>(ADDR_MAP_CAM_X);
    int camy = *reinterpret_cast<int*>(ADDR_MAP_CAM_Y);
    int zoom = *reinterpret_cast<int*>(ADDR_MAP_ZOOM);
    DWORD now = GetTickCount();

    if (g_ht_was_empty &&
        self == g_ht_self && mx == g_ht_mx && my == g_ht_my &&
        camx == g_ht_camx && camy == g_ht_camy && zoom == g_ht_zoom &&
        (now - g_ht_tick) < 150) {
        return g_ht_ret;
    }

    uint32_t r = g_orig_hittest(self, mx, my);
    g_ht_self = self;
    g_ht_mx = mx;
    g_ht_my = my;
    g_ht_camx = camx;
    g_ht_camy = camy;
    g_ht_zoom = zoom;
    g_ht_tick = now;
    g_ht_ret = r;
    // Skip redundant global scans only when no unit counter was hit (no dangling pointer risk)
    g_ht_was_empty = (r != 1u && r != 2u && r != 3u && r != 4u && r != 13u);
    return r;
}

// ============================================================================
// Module R4: Fast 8-bit->16-bit Software Sprite Blitter (FUN_00406C00)
// Eliminates memory store-forwarding stalls on lut[0] / lut[1] in inner loop
// ============================================================================
static void __fastcall Hook_SpriteBlit8to16(uint8_t* self, void* /*edx*/,
    uint32_t dx, int dy, uint32_t sx, int sy, uint32_t sx2, int sy2, uint8_t* dstSurf)
{
    void** svt = *reinterpret_cast<void***>(self);
    void** dvt = *reinterpret_cast<void***>(dstSurf);
    uint8_t* srcBase = static_cast<uint8_t*>(reinterpret_cast<FnSurfLock>(svt[2])(self));
    uint8_t* dstBase = static_cast<uint8_t*>(reinterpret_cast<FnSurfLock>(dvt[2])(dstSurf));

    int palMode = *reinterpret_cast<int*>(self + 0x24E);
    uint32_t palOff = (palMode == 1) ? 0x904u : ((palMode == 2) ? 0xD04u : 0x504u);
    const uint32_t* lut = reinterpret_cast<const uint32_t*>(
        *reinterpret_cast<uintptr_t*>(self + 0x242) + palOff);

    int srcPitch = *reinterpret_cast<int*>(self + 0x18);
    int dstPitch = *reinterpret_cast<int*>(dstSurf + 0x18);
    int width  = static_cast<int>((sx2 & ~1u) - (sx & ~1u));
    int height = sy2 - sy;
    dx &= ~1u;

    if (width <= 1 || height <= 1 || !srcBase || !dstBase) {
        reinterpret_cast<FnSurfUnlock>(svt[3])(self);
        reinterpret_cast<FnSurfUnlock>(dvt[3])(dstSurf);
        return;
    }

    int dstW = *reinterpret_cast<int*>(dstSurf + 0x04);
    int dstH = *reinterpret_cast<int*>(dstSurf + 0x08);
    int wrapX = 0;
    if (dstW < static_cast<int>(dx) + width) {
        wrapX = width - dstW + static_cast<int>(dx);
        width -= wrapX;
    }
    int wrapY = 0;
    if (dstH < dy + height) {
        wrapY = height - dstH + dy;
        height -= wrapY;
    }

    const uint8_t* srcRow = srcBase + sy * srcPitch + static_cast<int>(sx & ~1u);
    uint8_t* dstRow = dstBase + dy * dstPitch + static_cast<int>(dx) * 2;
    uint16_t mask16 = (*reinterpret_cast<int*>(ADDR_IS_RGB555) == 1) ? 0x7BDEu : 0xF7DEu;

    auto blitSpan = [lut, mask16](const uint8_t* s, uint16_t* d, int px) {
        int i = 0;
        for (; i + 1 < px; i += 2) {
            uint16_t pair = *reinterpret_cast<const uint16_t*>(s + i);
            if (pair == 0) continue;
            uint8_t b0 = static_cast<uint8_t>(pair & 0xFF);
            uint8_t b1 = static_cast<uint8_t>(pair >> 8);
            uint16_t out0, out1;
            if (b0 >= 2 && b1 >= 2) {
                out0 = static_cast<uint16_t>(lut[b0]);
                out1 = static_cast<uint16_t>(lut[b1] >> 16);
                *reinterpret_cast<uint32_t*>(d + i) = static_cast<uint32_t>(out0) | (static_cast<uint32_t>(out1) << 16);
            } else {
                uint32_t cur = *reinterpret_cast<const uint32_t*>(d + i);
                uint16_t c0 = static_cast<uint16_t>(cur);
                uint16_t c1 = static_cast<uint16_t>(cur >> 16);
                out0 = (b0 == 0) ? c0 : ((b0 == 1) ? static_cast<uint16_t>((c0 & mask16) >> 1) : static_cast<uint16_t>(lut[b0]));
                out1 = (b1 == 0) ? c1 : ((b1 == 1) ? static_cast<uint16_t>((c1 & mask16) >> 1) : static_cast<uint16_t>(lut[b1] >> 16));
                *reinterpret_cast<uint32_t*>(d + i) = static_cast<uint32_t>(out0) | (static_cast<uint32_t>(out1) << 16);
            }
        }
    };

    int remY = wrapY;
    for (;;) {
        int curRem = remY;
        for (int y = 0; y < height; ++y) {
            uint16_t* d = reinterpret_cast<uint16_t*>(dstRow);
            if (width > 0)
                blitSpan(srcRow, d, width);
            if (wrapX != 0)
                blitSpan(srcRow + width, d + width - dstW, wrapX);
            dstRow += dstPitch;
            srcRow += srcPitch;
        }
        if (curRem == 0) break;
        dstRow -= dstH * dstPitch;
        height = curRem;
        remY = 0;
    }

    reinterpret_cast<FnSurfUnlock>(svt[3])(self);
    reinterpret_cast<FnSurfUnlock>(dvt[3])(dstSurf);
}

// ============================================================================
// Module Sim #1: Self-Validating O(1) Shadow Cache for FUN_00417580 & FUN_00459ED0
// ============================================================================
struct DHNode {
    uint32_t val;
    DHNode*  prev;
    DHNode*  next;
};

struct DHList {
    uintptr_t vtable;
    DHNode*   head;
    DHNode*   tail;
    uint32_t  count;
};

static constexpr uint32_t INT_CACHE_SLOTS = 128;
static constexpr uint32_t PTR_CACHE_SLOTS = 128;
static constexpr uint32_t OVERFLOW_CAP    = 256; // power-of-2
static constexpr uint32_t PTR_HT_CAP      = 512; // power-of-2 (loads up to ~350 elems)

struct IntShadowSlot {
    const void* list_ptr;
    const void* head;
    const void* tail;
    uint32_t    count;
    uint32_t    head_val;
    uint32_t    tail_val;
    uint32_t    overflow_used;
    uint64_t    dirty_lo;
    uint64_t    dirty_hi;
    uint64_t    bits[128]; // 0..8191
    uint32_t    ov_keys[OVERFLOW_CAP];
    uint8_t     ov_occ[OVERFLOW_CAP];
};

struct PtrShadowSlot {
    const void* list_ptr;
    const void* head;
    const void* tail;
    uint32_t    count;
    uint32_t    head_val;
    uint32_t    tail_val;
    uint32_t    keys[PTR_HT_CAP];
    uint8_t     occ[PTR_HT_CAP];
    bool        valid;
};

static IntShadowSlot g_int_cache[INT_CACHE_SLOTS];
static PtrShadowSlot g_ptr_cache[PTR_CACHE_SLOTS];

// Verification stats
static volatile LONG g_v_int_hits = 0, g_v_int_inc = 0, g_v_int_miss = 0, g_v_int_err = 0;
static volatile LONG g_v_ptr_hits = 0, g_v_ptr_inc = 0, g_v_ptr_miss = 0, g_v_ptr_err = 0;

static __forceinline uint32_t HashU32(uint32_t x) {
    x ^= x >> 16;
    x *= 0x7FEB352Du;
    x ^= x >> 15;
    x *= 0x846CA68Bu;
    x ^= x >> 16;
    return x;
}

static __forceinline void IntSlotClear(IntShadowSlot* s) {
    uint64_t lo = s->dirty_lo;
    uint64_t hi = s->dirty_hi;
    unsigned long idx;
    uint32_t lo0 = static_cast<uint32_t>(lo);
    while (_BitScanForward(&idx, lo0)) { s->bits[idx] = 0; lo0 &= lo0 - 1; }
    uint32_t lo1 = static_cast<uint32_t>(lo >> 32);
    while (_BitScanForward(&idx, lo1)) { s->bits[32 + idx] = 0; lo1 &= lo1 - 1; }
    uint32_t hi0 = static_cast<uint32_t>(hi);
    while (_BitScanForward(&idx, hi0)) { s->bits[64 + idx] = 0; hi0 &= hi0 - 1; }
    uint32_t hi1 = static_cast<uint32_t>(hi >> 32);
    while (_BitScanForward(&idx, hi1)) { s->bits[96 + idx] = 0; hi1 &= hi1 - 1; }
    s->dirty_lo = 0;
    s->dirty_hi = 0;
    if (s->overflow_used != 0) {
        memset(s->ov_occ, 0, sizeof(s->ov_occ));
        s->overflow_used = 0;
    }
}

static __forceinline void IntSlotInsert(IntShadowSlot* s, uint32_t v) {
    if (v < 8192u) {
        uint32_t w = v >> 6;
        s->bits[w] |= (1ull << (v & 63u));
        if (w < 64u) s->dirty_lo |= (1ull << w);
        else         s->dirty_hi |= (1ull << (w - 64u));
        return;
    }
    if (s->overflow_used >= (OVERFLOW_CAP * 3 / 4)) {
        s->list_ptr = nullptr; // mark overflowed; caller falls back to linear
        return;
    }
    uint32_t idx = HashU32(v) & (OVERFLOW_CAP - 1);
    while (s->ov_occ[idx]) {
        if (s->ov_keys[idx] == v) return;
        idx = (idx + 1) & (OVERFLOW_CAP - 1);
    }
    s->ov_occ[idx] = 1;
    s->ov_keys[idx] = v;
    s->overflow_used++;
}

static __forceinline bool IntSlotQuery(const IntShadowSlot* s, uint32_t v) {
    if (v < 8192u)
        return ((s->bits[v >> 6] >> (v & 63u)) & 1ull) != 0;
    if (s->overflow_used == 0) return false;
    uint32_t idx = HashU32(v) & (OVERFLOW_CAP - 1);
    while (s->ov_occ[idx]) {
        if (s->ov_keys[idx] == v) return true;
        idx = (idx + 1) & (OVERFLOW_CAP - 1);
    }
    return false;
}

static __forceinline bool LinearScanList(const DHNode* head, uint32_t needle) {
    for (const DHNode* n = head; n; n = n->next) {
        if (n->val == needle) return true;
    }
    return false;
}

static bool __fastcall Impl_ContainsInt(DHList* self, uint32_t needle, void* caller) {
    DHNode* head = self->head;
    if (!head) return false;
    uint32_t cnt = self->count;
    if (cnt <= 8) {
        return LinearScanList(head, needle);
    }
    DHNode* tail = self->tail;
    if (!tail) return LinearScanList(head, needle);

    IntShadowSlot* s = &g_int_cache[(reinterpret_cast<uintptr_t>(self) >> 4) & (INT_CACHE_SLOTS - 1)];
    uint32_t hval = head->val;
    uint32_t tval = tail->val;
    bool res = false;
    bool used_cache = false;
    bool was_inc = false;

    if (s->list_ptr == self && s->head == head && s->head_val == hval) {
        if (s->tail == tail && s->count == cnt && s->tail_val == tval) {
            res = IntSlotQuery(s, needle);
            used_cache = true;
            if (g_cfg_verify_lists) {
                LONG h = InterlockedIncrement(&g_v_int_hits);
                if ((h & 0xFFFF) == 0) {
                    char buf[220];
                    _snprintf_s(buf, sizeof(buf), _TRUNCATE,
                        "PROGRESS INT: hits=%ld inc=%ld miss=%ld err=%ld | PTR: hits=%ld inc=%ld miss=%ld err=%ld\r\n",
                        h, g_v_int_inc, g_v_int_miss, g_v_int_err,
                        g_v_ptr_hits, g_v_ptr_inc, g_v_ptr_miss, g_v_ptr_err);
                    AppendVerifyLog(buf);
                }
            }
        } else if (cnt == s->count + 1 && tail->prev == s->tail && tail->prev->val == s->tail_val) {
            IntSlotInsert(s, tval);
            if (s->list_ptr == self) {
                s->tail = tail;
                s->tail_val = tval;
                s->count = cnt;
                res = IntSlotQuery(s, needle);
                used_cache = true;
                was_inc = true;
                if (g_cfg_verify_lists) InterlockedIncrement(&g_v_int_inc);
            }
        }
    }

    if (!used_cache) {
        if (g_cfg_verify_lists) InterlockedIncrement(&g_v_int_miss);
        IntSlotClear(s);
        s->list_ptr = self;
        s->head = head;
        s->tail = tail;
        s->count = cnt;
        s->head_val = hval;
        s->tail_val = tval;
        for (const DHNode* n = head; n; n = n->next) {
            uint32_t v = n->val;
            if (v == needle) res = true;
            IntSlotInsert(s, v);
            if (s->list_ptr == nullptr) {
                return res || LinearScanList(n->next, needle);
            }
        }
        return res;
    }

    if (g_cfg_verify_lists) {
        bool truth = LinearScanList(head, needle);
        if (truth != res) {
            LONG e = InterlockedIncrement(&g_v_int_err);
            if (e <= 32) {
                char buf[160];
                _snprintf_s(buf, sizeof(buf), _TRUNCATE,
                    "MISMATCH INT caller=%p list=%p needle=%u cnt=%u inc=%d got=%d truth=%d\r\n",
                    caller, self, needle, cnt, was_inc ? 1 : 0, res ? 1 : 0, truth ? 1 : 0);
                AppendVerifyLog(buf);
            }
            return truth;
        }
    }
    return res;
}

static __forceinline bool PtrSlotInsert(PtrShadowSlot* s, uint32_t v) {
    uint32_t idx = HashU32(v) & (PTR_HT_CAP - 1);
    while (s->occ[idx]) {
        if (s->keys[idx] == v) return true;
        idx = (idx + 1) & (PTR_HT_CAP - 1);
    }
    s->occ[idx] = 1;
    s->keys[idx] = v;
    return true;
}

static __forceinline bool PtrSlotQuery(const PtrShadowSlot* s, uint32_t v) {
    uint32_t idx = HashU32(v) & (PTR_HT_CAP - 1);
    while (s->occ[idx]) {
        if (s->keys[idx] == v) return true;
        idx = (idx + 1) & (PTR_HT_CAP - 1);
    }
    return false;
}

static bool __fastcall Impl_ContainsPtr(DHList* self, uint32_t needle, void* caller) {
    DHNode* head = self->head;
    if (!head) return false;
    uint32_t cnt = self->count;
    if (cnt <= 8 || cnt > 320) {
        return LinearScanList(head, needle);
    }
    DHNode* tail = self->tail;
    if (!tail) return LinearScanList(head, needle);

    PtrShadowSlot* s = &g_ptr_cache[(reinterpret_cast<uintptr_t>(self) >> 4) & (PTR_CACHE_SLOTS - 1)];
    uint32_t hval = head->val;
    uint32_t tval = tail->val;
    bool res = false;
    bool used_cache = false;
    bool was_inc = false;

    if (s->valid && s->list_ptr == self && s->head == head && s->head_val == hval) {
        if (s->tail == tail && s->count == cnt && s->tail_val == tval) {
            res = PtrSlotQuery(s, needle);
            used_cache = true;
            if (g_cfg_verify_lists) InterlockedIncrement(&g_v_ptr_hits);
        } else if (cnt == s->count + 1 && tail->prev == s->tail && tail->prev->val == s->tail_val) {
            PtrSlotInsert(s, tval);
            s->tail = tail;
            s->tail_val = tval;
            s->count = cnt;
            res = PtrSlotQuery(s, needle);
            used_cache = true;
            was_inc = true;
            if (g_cfg_verify_lists) InterlockedIncrement(&g_v_ptr_inc);
        }
    }

    if (!used_cache) {
        if (g_cfg_verify_lists) InterlockedIncrement(&g_v_ptr_miss);
        memset(s->occ, 0, sizeof(s->occ));
        s->list_ptr = self;
        s->head = head;
        s->tail = tail;
        s->count = cnt;
        s->head_val = hval;
        s->tail_val = tval;
        s->valid = true;
        for (const DHNode* n = head; n; n = n->next) {
            uint32_t v = n->val;
            if (v == needle) res = true;
            PtrSlotInsert(s, v);
        }
        return res;
    }

    if (g_cfg_verify_lists) {
        bool truth = LinearScanList(head, needle);
        if (truth != res) {
            LONG e = InterlockedIncrement(&g_v_ptr_err);
            if (e <= 32) {
                char buf[160];
                _snprintf_s(buf, sizeof(buf), _TRUNCATE,
                    "MISMATCH PTR caller=%p list=%p needle=%p cnt=%u inc=%d got=%d truth=%d\r\n",
                    caller, self, reinterpret_cast<void*>(needle), cnt, was_inc ? 1 : 0, res ? 1 : 0, truth ? 1 : 0);
                AppendVerifyLog(buf);
            }
            return truth;
        }
    }
    return res;
}

static __declspec(naked) void Hook_ContainsInt_Naked() {
    __asm {
        mov eax, [ecx]
        cmp dword ptr [eax + 0x0C], 0x004173D0
        jne fallback_int
        mov edx, [esp + 4]
        push dword ptr [esp]
        call Impl_ContainsInt
        ret 4
    fallback_int:
        mov eax, P57B_FALLBACK_INT
        jmp eax
    }
}

static __declspec(naked) void Hook_ContainsPtr_Naked() {
    __asm {
        mov eax, [ecx]
        cmp dword ptr [eax + 0x0C], 0x00457E50
        jne fallback_ptr
        mov edx, [esp + 4]
        push dword ptr [esp]
        call Impl_ContainsPtr
        ret 4
    fallback_ptr:
        mov eax, P57B_FALLBACK_PTR
        jmp eax
    }
}

// Sim #1b: Devirtualized + shadow-cached FindFrom (0x00459F10 & 0x004175C0)
typedef void (__thiscall *FnFindFrom)(DHList* self, DHNode** out_node, DHNode* start_node, uint32_t val);
static FnFindFrom g_orig_findfrom_int = nullptr;
static FnFindFrom g_orig_findfrom_ptr = nullptr;

static DHNode** __fastcall Hook_FindFromInt(DHList* self, void* /*edx*/, DHNode** out_node, DHNode* start_node, uint32_t val) {
    if (*reinterpret_cast<uint32_t*>(self->vtable + 0x0C) != VT_CMP_INT) {
        g_orig_findfrom_int(self, out_node, start_node, val);
        return out_node;
    }
    if (start_node && start_node == self->head && self->count > 8) {
        if (!Impl_ContainsInt(self, val, _ReturnAddress())) {
            *out_node = nullptr;
            return out_node;
        }
    }
    DHNode* n = start_node;
    while (n) {
        if (n->val == val) break;
        n = n->next;
    }
    *out_node = n;
    return out_node;
}

static DHNode** __fastcall Hook_FindFromPtr(DHList* self, void* /*edx*/, DHNode** out_node, DHNode* start_node, uint32_t val) {
    if (*reinterpret_cast<uint32_t*>(self->vtable + 0x0C) != VT_CMP_PTR) {
        g_orig_findfrom_ptr(self, out_node, start_node, val);
        return out_node;
    }
    if (start_node && start_node == self->head && self->count > 8) {
        if (!Impl_ContainsPtr(self, val, _ReturnAddress())) {
            *out_node = nullptr;
            return out_node;
        }
    }
    DHNode* n = start_node;
    while (n) {
        if (n->val == val) break;
        n = n->next;
    }
    *out_node = n;
    return out_node;
}

// ============================================================================
// Module Sim #2: Patch 18 STEM CSR Land-Adjacency Table (0x00DD010C / 0x00DD0152)
// Preserves exact custom Patch 18 register ABI across all 11 callers!
// ============================================================================
static uintptr_t g_csr_prov_base = 0;
static int       g_csr_prov_count = 0;
static uint32_t  g_csr_off[MAX_PROV_ID + 2];
static uint16_t  g_csr_dst[131072];

static void RebuildCSR(uintptr_t provBase, int provCount) {
    uint32_t pos = 0;
    int limit = provCount - 1;
    if (limit > static_cast<int>(MAX_PROV_ID)) limit = static_cast<int>(MAX_PROV_ID);
    g_csr_off[0] = 0;
    for (int p = 1; p <= static_cast<int>(MAX_PROV_ID); ++p) {
        g_csr_off[p] = pos;
        if (p <= limit && provBase != 0) {
            uint8_t* prov = reinterpret_cast<uint8_t*>(provBase + static_cast<uintptr_t>(p) * ADDR_PROV_STRIDE);
            uint32_t ec = *reinterpret_cast<uint32_t*>(prov + 0x290);
            uint8_t* edges = *reinterpret_cast<uint8_t**>(prov + 0x298);
            if (edges && ec > 0 && ec <= 64) {
                for (uint32_t i = 0; i < ec && pos < 131072u; ++i) {
                    uint32_t etype = *reinterpret_cast<uint32_t*>(edges + i * 12 + 4);
                    if (etype == 4u) continue;
                    uint32_t target = *reinterpret_cast<uint32_t*>(edges + i * 12);
                    if (target >= 1u && target <= MAX_PROV_ID) {
                        g_csr_dst[pos++] = static_cast<uint16_t>(target);
                    }
                }
            }
        }
    }
    g_csr_off[MAX_PROV_ID + 1] = pos;
    g_csr_prov_base = provBase;
    g_csr_prov_count = provCount;
}

static uint32_t __fastcall CSR_GetSlice(uint32_t provId, uint32_t* outCount) {
    uintptr_t pb = *reinterpret_cast<uintptr_t*>(ADDR_PROV_BASE);
    int pc = *reinterpret_cast<int*>(ADDR_PROV_COUNT);
    if (pb != g_csr_prov_base || pc != g_csr_prov_count) {
        RebuildCSR(pb, pc);
    }
    uint32_t start = g_csr_off[provId];
    uint32_t cnt = g_csr_off[provId + 1] - start;
    *outCount = cnt;
    return reinterpret_cast<uintptr_t>(&g_csr_dst[start]);
}

// ABI of 0x00DD010C:
//   IN:  esi = prov_id, [ebp-4] = g_pGraphTable
//   OUT: [ebp-0x18] = ptr to uint16_t neighbors, [ebp-0x1c] = count, ebx = 0
//        edx = [ebp-4], ZF=1 if empty else ZF=0 (ecx != 0)
static __declspec(naked) void Hook_P18_NeighInit() {
    __asm {
        test esi, esi
        jz empty_init
        cmp esi, 0x1F54
        ja empty_init
        mov eax, dword ptr ds:[0x00AB27B4]
        cmp eax, g_csr_prov_base
        jne slow_rebuild
        mov eax, dword ptr ds:[0x00877690]
        cmp eax, g_csr_prov_count
        jne slow_rebuild
        mov eax, dword ptr [g_csr_off + esi*4]
        mov ecx, dword ptr [g_csr_off + esi*4 + 4]
        sub ecx, eax
        jz empty_init
        lea edx, [g_csr_dst + eax*2]
        mov [ebp - 0x18], edx
        mov [ebp - 0x1C], ecx
        xor ebx, ebx
        mov edx, [ebp - 4]
        or ecx, 1
        ret
    slow_rebuild:
        push eax
        lea edx, [ebp - 0x1C]
        mov ecx, esi
        call CSR_GetSlice
        pop ecx
        mov ecx, [ebp - 0x1C]
        test ecx, ecx
        jz empty_init
        mov [ebp - 0x18], eax
        xor ebx, ebx
        mov edx, [ebp - 4]
        or ecx, 1
        ret
    empty_init:
        mov edx, [ebp - 4]
        xor ecx, ecx
        ret
    }
}

// Note: 0x00DD0152 is patched in-place inside DHPerf_Init (23-byte CSR loop) for zero cross-module jump.

// ============================================================================
// Module Sim #3: Full-String Inline ASCII _stricmp + Scoped Unit-Name Hash Set
// ============================================================================
static __declspec(naked) void Hook_FastStricmp() {
    __asm {
        cmp dword ptr ds:[0x00DC5218], 0
        jne stricmp_crt
        mov eax, [esp + 4]
        mov ecx, [esp + 8]
        test eax, eax
        jz stricmp_crt
        test ecx, ecx
        jz stricmp_crt
        push esi
    stricmp_loop:
        movzx edx, byte ptr [eax]
        movzx esi, byte ptr [ecx]
        test dl, 0x80
        jnz stricmp_pop_crt
        test esi, 0x80
        jnz stricmp_pop_crt
        cmp dl, 'A'
        jb no_lo_d
        cmp dl, 'Z'
        ja no_lo_d
        add dl, 0x20
    no_lo_d:
        cmp esi, 'A'
        jb no_lo_s
        cmp esi, 'Z'
        ja no_lo_s
        add esi, 0x20
    no_lo_s:
        cmp edx, esi
        jne stricmp_diff
        test edx, edx
        je stricmp_eq
        inc eax
        inc ecx
        jmp stricmp_loop
    stricmp_diff:
        sub edx, esi
        mov eax, edx
        pop esi
        ret
    stricmp_eq:
        xor eax, eax
        pop esi
        ret
    stricmp_pop_crt:
        pop esi
    stricmp_crt:
        push ebp
        mov ebp, esp
        push edi
        push esi
        mov eax, 0x007A8735
        jmp eax
    }
}

// Scoped unit-name cache for FUN_005BF525 -> FUN_005BEAED (BOTH are __thiscall!)
typedef void (__thiscall *FnUnitNamePicker)(void* self, void* unit);
typedef uint32_t (__thiscall *FnUnitNameExists)(void* self, void* country, const char* name, int type);
typedef const char* (__thiscall *FnGetName)(void* obj);
typedef char (__thiscall *FnIsUnitType)(void* obj);

static FnUnitNamePicker g_orig_name_picker = nullptr;
static FnUnitNameExists g_orig_name_exists = nullptr;

static int      g_name_scope_depth = 0;
static void*    g_ns_country = nullptr;
static int      g_ns_type = -999;
static int      g_ns_calls = 0;
static bool     g_ns_built = false;
static bool     g_ns_ascii_only = true;

static constexpr uint32_t NAME_HT_CAP = 1024;
static constexpr uint32_t NAME_ARENA_CAP = 32768;
static uint32_t g_ns_ht_hash[NAME_HT_CAP];
static uint32_t g_ns_ht_off[NAME_HT_CAP]; // 0 = empty, else offset+1 into arena
static char     g_ns_arena[NAME_ARENA_CAP];
static uint32_t g_ns_arena_pos = 0;

static __forceinline bool LowerAsciiCopyHash(const char* s, uint32_t* outHash, char* outBuf, size_t cap, size_t* outLen) {
    uint32_t h = 2166136261u;
    size_t i = 0;
    while (s[i]) {
        uint8_t c = static_cast<uint8_t>(s[i]);
        if (c >= 0x80) return false;
        if (c >= 'A' && c <= 'Z') c += 0x20;
        if (i + 1 >= cap) return false;
        outBuf[i] = static_cast<char>(c);
        h ^= c;
        h *= 16777619u;
        ++i;
    }
    outBuf[i] = '\0';
    *outHash = h ? h : 1u;
    *outLen = i;
    return true;
}

static void NameSetInsert(const char* s) {
    if (!s || !g_ns_ascii_only) return;
    char tmp[128];
    uint32_t h = 0;
    size_t len = 0;
    if (!LowerAsciiCopyHash(s, &h, tmp, sizeof(tmp), &len)) {
        g_ns_ascii_only = false;
        return;
    }
    if (g_ns_arena_pos + len + 1 >= NAME_ARENA_CAP) {
        g_ns_ascii_only = false;
        return;
    }
    uint32_t idx = h & (NAME_HT_CAP - 1);
    while (g_ns_ht_off[idx]) {
        if (g_ns_ht_hash[idx] == h && strcmp(g_ns_arena + g_ns_ht_off[idx] - 1, tmp) == 0)
            return;
        idx = (idx + 1) & (NAME_HT_CAP - 1);
    }
    uint32_t pos = g_ns_arena_pos;
    memcpy(g_ns_arena + pos, tmp, len + 1);
    g_ns_arena_pos += static_cast<uint32_t>(len + 1);
    g_ns_ht_hash[idx] = h;
    g_ns_ht_off[idx] = pos + 1;
}

static int NameSetQuery(const char* s) {
    if (!s || !g_ns_ascii_only) return -1;
    char tmp[128];
    uint32_t h = 0;
    size_t len = 0;
    if (!LowerAsciiCopyHash(s, &h, tmp, sizeof(tmp), &len))
        return -1;
    uint32_t idx = h & (NAME_HT_CAP - 1);
    while (g_ns_ht_off[idx]) {
        if (g_ns_ht_hash[idx] == h && strcmp(g_ns_arena + g_ns_ht_off[idx] - 1, tmp) == 0)
            return 1;
        idx = (idx + 1) & (NAME_HT_CAP - 1);
    }
    return 0;
}

static void BuildNameSetForCountry(void* country, int type) {
    memset(g_ns_ht_off, 0, sizeof(g_ns_ht_off));
    g_ns_arena_pos = 0;
    g_ns_ascii_only = true;
    g_ns_built = true;
    g_ns_country = country;
    g_ns_type = type;

    if (type != -1 && type != -2 && type != -3) {
        g_ns_ascii_only = false; // only accelerate the 3 corps/fleet/airfleet modes used by FUN_005BF525
        return;
    }
    uint32_t vtIdx = (type == -1) ? (0x28 / 4) : ((type == -2) ? (0x2C / 4) : (0x30 / 4));
    DHNode* n = *reinterpret_cast<DHNode**>(reinterpret_cast<uint8_t*>(country) + 0x4508);
    while (n) {
        void* unit = reinterpret_cast<void*>(n->val);
        if (unit) {
            void** vt = *reinterpret_cast<void***>(unit);
            if (reinterpret_cast<FnIsUnitType>(vt[vtIdx])(unit)) {
                const char* nm = reinterpret_cast<FnGetName>(vt[0x0C / 4])(unit);
                NameSetInsert(nm);
                if (!g_ns_ascii_only) return;
            }
        }
        n = n->next;
    }
}

static void __fastcall Hook_UnitNamePicker(void* self, void* /*edx*/, void* unit) {
    g_name_scope_depth++;
    bool is_outer = (g_name_scope_depth == 1);
    if (is_outer) {
        g_ns_country = nullptr;
        g_ns_type = -999;
        g_ns_calls = 0;
        g_ns_built = false;
    }
    g_orig_name_picker(self, unit);
    if (is_outer) {
        g_ns_built = false;
        g_ns_country = nullptr;
    }
    g_name_scope_depth--;
}

static uint32_t __fastcall Hook_UnitNameExists(void* self, void* /*edx*/, void* country, const char* name, int type) {
    if (g_name_scope_depth == 1 && (type == -1 || type == -2 || type == -3)) {
        if (country != g_ns_country || type != g_ns_type) {
            g_ns_country = country;
            g_ns_type = type;
            g_ns_calls = 1;
            g_ns_built = false;
        } else {
            g_ns_calls++;
            if (!g_ns_built && g_ns_calls >= 2) {
                BuildNameSetForCountry(country, type);
            }
            if (g_ns_built && g_ns_ascii_only) {
                int q = NameSetQuery(name);
                if (q >= 0) return static_cast<uint32_t>(q);
            }
        }
    }
    return g_orig_name_exists(self, country, name, type);
}

// ============================================================================
// Module Sim #4: CIdManager Fast Hash (65536 Power-of-2 Buckets) & A* Inline
// ============================================================================
struct CIdHashNode {
    uint8_t*     obj;
    CIdHashNode* next;
};
struct CIdHashTable {
    uint32_t      count;
    uint32_t      nbuckets;
    CIdHashNode** buckets;
};

typedef void* (__cdecl *FnOpNew)(size_t);
typedef void  (__cdecl *FnOpDelete)(void*);
static FnOpNew    g_dh_new = reinterpret_cast<FnOpNew>(FN_NEW);
static FnOpDelete g_dh_del = reinterpret_cast<FnOpDelete>(FN_DELETE);

static __forceinline uint32_t FastModBuckets(uint32_t h, uint32_t n) {
    if ((n & (n - 1u)) == 0)
        return h & (n - 1u);
    if (n == 0x1FFFu) {
        uint32_t r = (h & 0x1FFFu) + (h >> 13);
        r = (r & 0x1FFFu) + (r >> 13);
        return (r >= 0x1FFFu) ? (r - 0x1FFFu) : r;
    }
    return h % n;
}

static uint8_t* __fastcall Hook_IdMgrFind(CIdHashTable* self, void* /*edx*/, int id_packed, uint16_t type_hi) {
    uint16_t id_lo = static_cast<uint16_t>(id_packed);
    uint32_t hi32 = (static_cast<uint32_t>(type_hi) << 16) | (static_cast<uint32_t>(id_packed) >> 16);
    uint32_t h = (static_cast<uint32_t>(id_lo) << 16) + hi32;
    uint32_t bi = FastModBuckets(h, self->nbuckets);
    CIdHashNode* n = self->buckets[bi];
    while (n) {
        uint8_t* o = n->obj;
        if (*reinterpret_cast<uint32_t*>(o + 6) == hi32 && *reinterpret_cast<uint16_t*>(o + 4) == id_lo)
            return o;
        n = n->next;
    }
    return nullptr;
}

static void __fastcall Hook_IdMgrInsert(CIdHashTable* self, void* /*edx*/, uint8_t* obj) {
    uint32_t id_lo = *reinterpret_cast<uint16_t*>(obj + 4);
    uint32_t hi32  = *reinterpret_cast<uint32_t*>(obj + 6);
    uint32_t h = (id_lo << 16) + hi32;
    uint32_t bi = FastModBuckets(h, self->nbuckets);
    CIdHashNode* node = static_cast<CIdHashNode*>(g_dh_new(sizeof(CIdHashNode)));
    if (node) {
        node->obj = obj;
        node->next = self->buckets[bi];
        self->buckets[bi] = node;
    } else {
        self->buckets[bi] = nullptr;
    }
    self->count++;
}

static uint8_t __fastcall Hook_IdMgrRemove(CIdHashTable* self, void* /*edx*/, int id_packed, uint16_t type_hi) {
    uint16_t id_lo = static_cast<uint16_t>(id_packed);
    uint32_t hi32 = (static_cast<uint32_t>(type_hi) << 16) | (static_cast<uint32_t>(id_packed) >> 16);
    uint32_t h = (static_cast<uint32_t>(id_lo) << 16) + hi32;
    uint32_t bi = FastModBuckets(h, self->nbuckets);
    CIdHashNode* prev = nullptr;
    CIdHashNode* cur = self->buckets[bi];
    while (cur) {
        uint8_t* o = cur->obj;
        if (*reinterpret_cast<uint32_t*>(o + 6) == hi32 && *reinterpret_cast<uint16_t*>(o + 4) == id_lo)
            break;
        prev = cur;
        cur = cur->next;
    }
    if (!cur) return 0;
    if (!prev) self->buckets[bi] = cur->next;
    else prev->next = cur->next;
    g_dh_del(cur);
    self->count--;
    return 1;
}

// A* inline comparator: returns AL=1 iff a->f < b->f (strictly, false on NaN/tie), exact match of 0x00430C40
static __declspec(naked) void AStar_SiftUp1_Inline() {
    __asm {
        // Replaces 0x0043128F..0x004312AC: eax = esi (rounded toward 0), edi = node, esi = idx
        mov ebp, eax
        sar ebp, 1
        mov eax, dword ptr ds:[0x00893764]
        mov ecx, [eax + ebp*4]
        fld dword ptr [edi + 0x47C]
        fld dword ptr [ecx + 0x47C]
        fcompp
        fnstsw ax
        test ah, 0x41
        jnz su1_stop
        mov eax, 0x004312AE
        jmp eax
    su1_stop:
        mov eax, 0x004312C0
        jmp eax
    }
}

static __declspec(naked) void AStar_SiftDn1_Inline() {
    __asm {
        // Replaces 0x00431326..0x00431341: compare heap[esi+1]->f < heap[esi]->f
        // If true, inc esi. Resume at 0x00431342.
        mov eax, [ebp + esi*4]     // left child (b)
        mov ecx, [ebp + esi*4 + 4] // right child (a)
        fld dword ptr [ecx + 0x47C]
        fld dword ptr [eax + 0x47C]
        fcompp
        fnstsw ax
        test ah, 0x41
        jnz sd1_noinc
        inc esi
    sd1_noinc:
        mov eax, 0x00431342
        jmp eax
    }
}

static __declspec(naked) void AStar_SiftDn2_Inline() {
    __asm {
        // Replaces 0x00431348..0x00431361: compare [esp+0x18]->f < heap[esi]->f
        // If true, jump 0x00431381 else resume 0x00431363.
        mov eax, [ebp + esi*4]
        mov ecx, [esp + 0x18]
        fld dword ptr [ecx + 0x47C]
        fld dword ptr [eax + 0x47C]
        fcompp
        fnstsw ax
        test ah, 0x41
        jz sd2_stop
        mov eax, 0x00431363
        jmp eax
    sd2_stop:
        mov eax, 0x00431381
        jmp eax
    }
}

static __declspec(naked) void AStar_SiftUp2_Inline() {
    __asm {
        // Replaces 0x004314B6..0x004314CB: ecx = DAT_00893764, ebp = edi (rounded toward 0), esi = node
        sar ebp, 1
        mov edx, [ecx + ebp*4]
        fld dword ptr [esi + 0x47C]
        fld dword ptr [edx + 0x47C]
        fcompp
        fnstsw ax
        test ah, 0x41
        jnz su2_stop
        mov eax, 0x004314CD
        jmp eax
    su2_stop:
        mov eax, 0x004314DF
        jmp eax
    }
}

// Inline replacement for `push eax; call 0x004E9370; mov ecx,[ebp+0x298]; mov edx,[ebx]; add esp,4`
static __declspec(naked) void AStar_EdgeLookup_Inline() {
    __asm {
        cmp eax, dword ptr ds:[0x00877690]
        jae bad_prov
        imul eax, eax, 0x4B2
        add eax, dword ptr ds:[0x00AB27B4]
    done_prov:
        mov ecx, [ebp + 0x298]
        mov edx, [ebx]
        push 0x004313F6
        ret
    bad_prov:
        xor eax, eax
        jmp done_prov
    }
}

// ============================================================================
// Module UX: Frame-Rate-Independent Map Scroll Speed & Unfocused Cursor Freeze
// ============================================================================
typedef uint8_t (__cdecl *FnMapScroll)(int dx, int dy);
typedef void    (__cdecl *FnMouseUpdate)(void);

static FnMapScroll   g_orig_map_scroll   = reinterpret_cast<FnMapScroll>(FN_MAP_SCROLL);
static FnMouseUpdate g_orig_mouse_update = nullptr;

static LARGE_INTEGER g_qpc_freq          = {};
static bool          g_scroll_active     = false;
static LONGLONG      g_scroll_last_qpc   = 0;
static LONGLONG      g_scroll_last_nz    = 0;
static double        g_scroll_accum      = 0.0;

static POINT         g_last_screen_pt    = {};
static bool          g_has_screen_pt     = false;

static void EnsureScrollSurfaceValid() {
    int32_t cam_x  = *reinterpret_cast<int32_t*>(ADDR_MAP_CAM_X);
    int32_t cam_y  = *reinterpret_cast<int32_t*>(ADDR_MAP_CAM_Y);
    int32_t prev_x = *reinterpret_cast<int32_t*>(ADDR_MAP_PREV_X);
    int32_t prev_y = *reinterpret_cast<int32_t*>(ADDR_MAP_PREV_Y);
    int32_t zoom   = *reinterpret_cast<int32_t*>(ADDR_MAP_ZOOM);
    int32_t dx = cam_x - prev_x;
    if (dx >  (MAP_WORLD_WIDTH / 2)) dx -= MAP_WORLD_WIDTH;
    if (dx < -(MAP_WORLD_WIDTH / 2)) dx += MAP_WORLD_WIDTH;
    int32_t dy = cam_y - prev_y;
    int32_t sdx = dx >> (zoom & 31);
    int32_t sdy = dy >> (zoom & 31);
    if (sdx < -32 || sdx > 32 || sdy < -32 || sdy > 32) {
        *reinterpret_cast<uint8_t*>(ADDR_MAP_DIRTY_FLAG) = 1;
    }
}

static uint8_t __cdecl Hook_MouseMapScroll(int dx, int dy) {
    if (g_cfg_freeze_unfocused) {
        HWND hwnd = *reinterpret_cast<HWND*>(ADDR_MAIN_HWND);
        if (hwnd && GetForegroundWindow() != hwnd) {
            dx = 0;
            dy = 0;
        }
    }

    if (dx == 0 && dy == 0) {
        if (g_scroll_active && g_qpc_freq.QuadPart > 0) {
            LARGE_INTEGER now;
            QueryPerformanceCounter(&now);
            double idle_s = static_cast<double>(now.QuadPart - g_scroll_last_nz) /
                            static_cast<double>(g_qpc_freq.QuadPart);
            if (idle_s > 0.12) {
                g_scroll_active = false;
                g_scroll_accum = 0.0;
            }
        }
        return g_orig_map_scroll(0, 0);
    }

    if (g_cfg_scroll_speed <= 0) {
        uint8_t r = g_orig_map_scroll(dx, dy);
        EnsureScrollSurfaceValid();
        return r;
    }

    if (g_qpc_freq.QuadPart == 0) {
        QueryPerformanceFrequency(&g_qpc_freq);
    }
    LARGE_INTEGER now;
    QueryPerformanceCounter(&now);

    if (!g_scroll_active) {
        g_scroll_active = true;
        g_scroll_last_qpc = now.QuadPart;
        g_scroll_last_nz = now.QuadPart;
        g_scroll_accum = 0.0;
        uint8_t r = g_orig_map_scroll(dx, dy);
        EnsureScrollSurfaceValid();
        return r;
    }

    double steps_per_sec = 30.0 * (static_cast<double>(g_cfg_scroll_speed) / 100.0);
    if (steps_per_sec < 1.0) steps_per_sec = 1.0;
    if (steps_per_sec > 500.0) steps_per_sec = 500.0;

    double dt = static_cast<double>(now.QuadPart - g_scroll_last_qpc) /
                static_cast<double>(g_qpc_freq.QuadPart);
    if (dt < 0.0) dt = 0.0;
    if (dt > 0.25) dt = 0.25;
    g_scroll_last_qpc = now.QuadPart;
    g_scroll_last_nz = now.QuadPart;

    g_scroll_accum += dt * steps_per_sec;
    if (g_scroll_accum < 1.0) {
        return g_orig_map_scroll(0, 0);
    }
    // Emit at most 1 tile step per call: ScrollMapSurface (0x004DFE00) hard-clamps
    // ring-buffer shifts to +/-32 px and MapDrawMain skips dirty fill at >=128 px.
    g_scroll_accum -= 1.0;
    if (g_scroll_accum > 1.0) g_scroll_accum = 1.0;
    uint8_t r = g_orig_map_scroll(dx, dy);
    EnsureScrollSurfaceValid();
    return r;
}

static void __cdecl Hook_MouseUpdate() {
    if (g_cfg_freeze_unfocused) {
        HWND hwnd = *reinterpret_cast<HWND*>(ADDR_MAIN_HWND);
        if (hwnd && GetForegroundWindow() != hwnd) {
            *reinterpret_cast<uint8_t*>(ADDR_MOUSE_LOCKED_DRAG) = 0;
            return;
        }
    }
    g_orig_mouse_update();
}

static BOOL WINAPI Hook_SwCursor_GetCursorPos(LPPOINT lpPoint) {
    if (!lpPoint) return FALSE;
    if (g_cfg_freeze_unfocused) {
        HWND hwnd = *reinterpret_cast<HWND*>(ADDR_MAIN_HWND);
        if (hwnd && GetForegroundWindow() != hwnd && g_has_screen_pt) {
            *lpPoint = g_last_screen_pt;
            return TRUE;
        }
    }
    BOOL ok = GetCursorPos(lpPoint);
    if (ok) {
        g_last_screen_pt = *lpPoint;
        g_has_screen_pt = true;
    }
    return ok;
}

// ============================================================================
// Initialization & Shutdown
// ============================================================================
static volatile LONG g_initialized = 0;

static void ReadConfig() {
    const char* ini = reinterpret_cast<const char*>(ADDR_INI_PATH);
    g_cfg_async_present    = GetPrivateProfileIntA("Engine", "EnableAsyncPresent", 1, ini);
    g_cfg_fast_hittest     = GetPrivateProfileIntA("Engine", "EnableFastHitTest", 1, ini);
    g_cfg_fast_blit        = GetPrivateProfileIntA("Engine", "EnableFastSpriteBlit", 1, ini);
    g_cfg_fast_list        = GetPrivateProfileIntA("Engine", "EnableFastListLookup", 1, ini);
    g_cfg_fast_stem        = GetPrivateProfileIntA("Engine", "EnableFastStemGraph", 1, ini);
    g_cfg_fast_stricmp     = GetPrivateProfileIntA("Engine", "EnableFastStricmpAndNames", 1, ini);
    g_cfg_fast_astar_id    = GetPrivateProfileIntA("Engine", "EnableFastAStarAndIdHash", 1, ini);
    g_cfg_verify_lists     = GetPrivateProfileIntA("Engine", "VerifyShadowLists", 0, ini);
    g_cfg_scroll_speed     = GetPrivateProfileIntA("Engine", "MouseMapScrollSpeed", 100, ini);
    g_cfg_freeze_unfocused = GetPrivateProfileIntA("Engine", "FreezeCursorWhenUnfocused", 1, ini);
}

extern "C" void __cdecl DHPerf_Init() {
    if (InterlockedCompareExchange(&g_initialized, 1, 0) != 0)
        return;

    const char* ini = reinterpret_cast<const char*>(ADDR_INI_PATH);
    if (GetPrivateProfileIntA("Engine", "EnablePerfDll", 1, ini) == 0)
        return;

    ReadConfig();

    if (g_cfg_verify_lists) {
        InitializeCriticalSection(&g_log_cs);
        g_log_cs_init = true;
        AppendVerifyLog("=== dh_perf VerifyShadowLists started ===\r\n");
    }

    // R1: Async 32-bit GDI Present
    if (g_cfg_async_present) {
        static const uint8_t sig_present[] = { 0xA1, 0x3C, 0xB6, 0x87, 0x00, 0x83, 0xEC, 0x20 };
        InstallJmpHookChecked(FN_PRESENT, sig_present, sizeof(sig_present),
                              reinterpret_cast<void*>(Hook_Present),
                              reinterpret_cast<void**>(&g_orig_present));
        // Loading progress redraws call FUN_00584050 (Present with update rect),
        // which bypasses FUN_00583F10 and presents via DirectDraw. Hook it too.
        InstallJmpHookChecked(FN_PRESENT_RECT, sig_present, sizeof(sig_present),
                              reinterpret_cast<void*>(Hook_PresentRect),
                              reinterpret_cast<void**>(&g_orig_present_rect));
    }

    // Progress bar stride fix (FUN_006FE0B0): step rows by surface pitch
    // [backbuffer+0x18] instead of width*2, which slants the bar when pitch is padded.
    {
        static const uint8_t bar_sig1[]   = { 0x8B, 0x51, 0x04, 0x89, 0x54, 0x24, 0x14 };
        static const uint8_t bar_patch1[] = { 0x8B, 0x51, 0x18, 0x89, 0x54, 0x24, 0x14 };
        if (MatchBytes(FN_PROGRESSBAR_ROWLOAD, bar_sig1, sizeof(bar_sig1)))
            WriteBytes(FN_PROGRESSBAR_ROWLOAD, bar_patch1, sizeof(bar_patch1));
        static const uint8_t bar_sig2[]   = { 0x8D, 0x1C, 0x12 };
        static const uint8_t bar_patch2[] = { 0x8B, 0xDA, 0x90 };
        if (MatchBytes(FN_PROGRESSBAR_ROWSTEP, bar_sig2, sizeof(bar_sig2)))
            WriteBytes(FN_PROGRESSBAR_ROWSTEP, bar_patch2, sizeof(bar_patch2));
    }

    // R2: Idle hover hit-test cache
    if (g_cfg_fast_hittest) {
        static const uint8_t sig_ht[] = { 0xE8, 0xA6, 0x03, 0x00, 0x00 };
        if (MatchBytes(FN_HOVER_CALLSITE, sig_ht, sizeof(sig_ht))) {
            InstallCall(FN_HOVER_CALLSITE, reinterpret_cast<void*>(Hook_HoverHitTest));
        }
    }

    // R4: Fast 8->16 sprite blitter
    if (g_cfg_fast_blit) {
        static const uint8_t sig_blit[] = { 0x55, 0x8B, 0xEC, 0x83, 0xEC, 0x24 };
        InstallJmpHookChecked(FN_SPRITE_BLIT_8TO16, sig_blit, sizeof(sig_blit),
                              reinterpret_cast<void*>(Hook_SpriteBlit8to16), nullptr);
    }

    // Sim #1: O(1) shadow caches for FUN_00417580, FUN_00459ED0, FUN_004175C0, FUN_00459F10
    if (g_cfg_fast_list) {
        static const uint8_t sig_int[] = { 0x8B, 0x01, 0x81, 0x78, 0x0C, 0xD0, 0x73, 0x41, 0x00 };
        static const uint8_t sig_ptr[] = { 0x8B, 0x01, 0x81, 0x78, 0x0C, 0x50, 0x7E, 0x45, 0x00 };
        static const uint8_t sig_ff[]  = { 0x53, 0x56, 0x8B, 0x74, 0x24, 0x10 };
        if (MatchBytes(FN_LIST_CONTAINS_INT, sig_int, sizeof(sig_int)))
            InstallJmp(FN_LIST_CONTAINS_INT, reinterpret_cast<void*>(Hook_ContainsInt_Naked), 5);
        if (MatchBytes(FN_LIST_CONTAINS_PTR, sig_ptr, sizeof(sig_ptr)))
            InstallJmp(FN_LIST_CONTAINS_PTR, reinterpret_cast<void*>(Hook_ContainsPtr_Naked), 5);
        InstallJmpHookChecked(FN_LIST_FINDFROM_INT, sig_ff, sizeof(sig_ff),
                              reinterpret_cast<void*>(Hook_FindFromInt),
                              reinterpret_cast<void**>(&g_orig_findfrom_int));
        InstallJmpHookChecked(FN_LIST_FINDFROM_PTR, sig_ff, sizeof(sig_ff),
                              reinterpret_cast<void*>(Hook_FindFromPtr),
                              reinterpret_cast<void**>(&g_orig_findfrom_ptr));
    }

    // Sim #2: Patch 18 STEM CSR land-adjacency (0x00DD0152 patched IN-PLACE for zero cross-module jump!)
    if (g_cfg_fast_stem) {
        static const uint8_t sig_init[] = { 0x85, 0xF6, 0x74, 0x3C, 0x81, 0xFE, 0x54, 0x1F, 0x00, 0x00 };
        static const uint8_t sig_next[] = { 0x3B, 0x5D, 0xE4, 0x73, 0x23, 0x8B, 0x55, 0xE8 };
        if (MatchBytes(FN_P18_NEIGH_INIT, sig_init, sizeof(sig_init)))
            InstallJmp(FN_P18_NEIGH_INIT, reinterpret_cast<void*>(Hook_P18_NeighInit), 5);
        if (MatchBytes(FN_P18_NEIGH_NEXT, sig_next, sizeof(sig_next))) {
            // 23-byte in-place CSR read (fits inside 46-byte 0x00DD0152..0x00DD017F cave):
            //   cmp ebx, [ebp-0x1C]       ; 3B 5D E4
            //   jae +0x0E (done)          ; 73 0E
            //   mov edx, [ebp-0x18]       ; 8B 55 E8
            //   movzx eax, word [edx+ebx*2]; 0F B7 04 5A
            //   inc ebx                   ; 43
            //   mov edx, [ebp-0x04]       ; 8B 55 FC
            //   test eax, eax             ; 85 C0
            //   ret                       ; C3
            // done:
            //   mov edx, [ebp-0x04]       ; 8B 55 FC
            //   xor eax, eax              ; 31 C0
            //   ret                       ; C3
            static const uint8_t csr_next_inline[] = {
                0x3B, 0x5D, 0xE4,
                0x73, 0x0E,
                0x8B, 0x55, 0xE8,
                0x0F, 0xB7, 0x04, 0x5A,
                0x43,
                0x8B, 0x55, 0xFC,
                0x85, 0xC0,
                0xC3,
                0x8B, 0x55, 0xFC,
                0x31, 0xC0,
                0xC3
            };
            WriteBytes(FN_P18_NEIGH_NEXT, csr_next_inline, sizeof(csr_next_inline));
        }
    }

    // Sim #3: Full-string ASCII _stricmp + scoped unit-name hash set
    if (g_cfg_fast_stricmp) {
        uint8_t first = *reinterpret_cast<const uint8_t*>(FN_STRICMP);
        if (first == 0xE9) {
            InstallJmp(FN_STRICMP, reinterpret_cast<void*>(Hook_FastStricmp), 5);
        }
        static const uint8_t sig_picker[] = { 0x55, 0x8B, 0xEC, 0x6A, 0xFF };
        static const uint8_t sig_exists[] = { 0x55, 0x8B, 0xEC, 0x81, 0xEC, 0xE0, 0x00, 0x00, 0x00 };
        if (MatchBytes(FN_UNIT_NAME_PICKER, sig_picker, sizeof(sig_picker)) &&
            MatchBytes(FN_UNIT_NAME_EXISTS, sig_exists, sizeof(sig_exists))) {
            InstallJmpHookChecked(FN_UNIT_NAME_PICKER, sig_picker, sizeof(sig_picker),
                                  reinterpret_cast<void*>(Hook_UnitNamePicker),
                                  reinterpret_cast<void**>(&g_orig_name_picker));
            InstallJmpHookChecked(FN_UNIT_NAME_EXISTS, sig_exists, sizeof(sig_exists),
                                  reinterpret_cast<void*>(Hook_UnitNameExists),
                                  reinterpret_cast<void**>(&g_orig_name_exists));
        }
    }

    // Sim #4: CIdManager 65536 power-of-2 buckets + A* inline comparator
    if (g_cfg_fast_astar_id) {
        static const uint8_t sig_find[] = { 0x56, 0x8B, 0x74, 0x24, 0x0A, 0x57 };
        static const uint8_t sig_ins[]  = { 0x53, 0x56, 0x57, 0x8B, 0x7C, 0x24, 0x10 };
        static const uint8_t sig_rem[]  = { 0x53, 0x55, 0x8B, 0x6C, 0x24, 0x0C };
        if (MatchBytes(FN_IDMGR_FIND, sig_find, sizeof(sig_find)) &&
            MatchBytes(FN_IDMGR_INSERT, sig_ins, sizeof(sig_ins)) &&
            MatchBytes(FN_IDMGR_REMOVE, sig_rem, sizeof(sig_rem))) {
            static const uint8_t exp_b1[] = { 0xFF, 0x1F, 0x00, 0x00 };
            static const uint8_t exp_s[]  = { 0xFC, 0x7F, 0x00, 0x00 };
            if (MatchBytes(ADDR_IDMGR_INIT_B1, exp_b1, 4) &&
                MatchBytes(ADDR_IDMGR_INIT_S1, exp_s, 4) &&
                MatchBytes(ADDR_IDMGR_INIT_S2, exp_s, 4)) {
                uint32_t nb = 0x10000u;
                uint32_t bytes = nb * 4u;
                WriteBytes(ADDR_IDMGR_INIT_B1, &nb, 4);
                WriteBytes(ADDR_IDMGR_INIT_S1, &bytes, 4);
                WriteBytes(ADDR_IDMGR_INIT_S2, &bytes, 4);
            }
            InstallJmp(FN_IDMGR_FIND, reinterpret_cast<void*>(Hook_IdMgrFind), 5);
            InstallJmp(FN_IDMGR_INSERT, reinterpret_cast<void*>(Hook_IdMgrInsert), 5);
            InstallJmp(FN_IDMGR_REMOVE, reinterpret_cast<void*>(Hook_IdMgrRemove), 5);
        }

        // A* inline comparator & edge lookup
        static const uint8_t sig_su1[] = { 0x8B, 0x15, 0x60, 0x37, 0x89, 0x00 };
        static const uint8_t sig_sd1[] = { 0x8B, 0x44, 0xB5, 0x00, 0x8B, 0x4C, 0xB5, 0x04 };
        static const uint8_t sig_sd2[] = { 0x8B, 0x44, 0xB5, 0x00, 0x8B, 0x4C, 0x24, 0x18 };
        static const uint8_t sig_su2[] = { 0xA1, 0x60, 0x37, 0x89, 0x00, 0xD1, 0xFD };
        static const uint8_t sig_el[]  = { 0x50, 0xE8, 0x85, 0x7F, 0x0B, 0x00 };
        if (MatchBytes(ADDR_ASTAR_SIFTUP1, sig_su1, sizeof(sig_su1)))
            InstallJmp(ADDR_ASTAR_SIFTUP1, reinterpret_cast<void*>(AStar_SiftUp1_Inline), 6);
        if (MatchBytes(ADDR_ASTAR_SIFTDN1, sig_sd1, sizeof(sig_sd1)))
            InstallJmp(ADDR_ASTAR_SIFTDN1, reinterpret_cast<void*>(AStar_SiftDn1_Inline), 5);
        if (MatchBytes(ADDR_ASTAR_SIFTDN2, sig_sd2, sizeof(sig_sd2)))
            InstallJmp(ADDR_ASTAR_SIFTDN2, reinterpret_cast<void*>(AStar_SiftDn2_Inline), 5);
        if (MatchBytes(ADDR_ASTAR_SIFTUP2, sig_su2, sizeof(sig_su2)))
            InstallJmp(ADDR_ASTAR_SIFTUP2, reinterpret_cast<void*>(AStar_SiftUp2_Inline), 5);
        if (MatchBytes(ADDR_ASTAR_EDGE_LOOKUP, sig_el, sizeof(sig_el)))
            InstallJmp(ADDR_ASTAR_EDGE_LOOKUP, reinterpret_cast<void*>(AStar_EdgeLookup_Inline), 6);
    }

    // UX: Frame-rate-independent map scroll speed (always hooked when > 0 or FreezeCursorWhenUnfocused == 1)
    if (g_cfg_scroll_speed > 0 || g_cfg_freeze_unfocused) {
        static const uint8_t sig_s1[] = { 0xE8, 0xDC, 0x11, 0x00, 0x00 };
        static const uint8_t sig_s2[] = { 0xE8, 0x3E, 0x11, 0x00, 0x00 };
        static const uint8_t sig_s3[] = { 0xE8, 0xD4, 0x0A, 0x00, 0x00 };
        if (MatchBytes(CALL_SCROLL_DRAG, sig_s1, sizeof(sig_s1)))
            InstallCall(CALL_SCROLL_DRAG, reinterpret_cast<void*>(Hook_MouseMapScroll));
        if (MatchBytes(CALL_SCROLL_EDGE, sig_s2, sizeof(sig_s2)))
            InstallCall(CALL_SCROLL_EDGE, reinterpret_cast<void*>(Hook_MouseMapScroll));
        if (MatchBytes(CALL_SCROLL_MOUSEMOVE, sig_s3, sizeof(sig_s3)))
            InstallCall(CALL_SCROLL_MOUSEMOVE, reinterpret_cast<void*>(Hook_MouseMapScroll));
    }

    // UX: Freeze in-game cursor when DH window is unfocused
    if (g_cfg_freeze_unfocused) {
        static const uint8_t sig_mu[] = { 0x64, 0xA1, 0x00, 0x00, 0x00, 0x00 };
        InstallJmpHookChecked(FN_MOUSE_UPDATE, sig_mu, sizeof(sig_mu),
                              reinterpret_cast<void*>(Hook_MouseUpdate),
                              reinterpret_cast<void**>(&g_orig_mouse_update));

        static const uint8_t sig_gcp[] = { 0xFF, 0x15, 0x34, 0x32, 0x7E, 0x00 };
        if (MatchBytes(CALL_SWCUR_GETPOS, sig_gcp, sizeof(sig_gcp))) {
            uint8_t patch[6];
            patch[0] = 0xE8;
            int32_t rel = static_cast<int32_t>(
                reinterpret_cast<uintptr_t>(Hook_SwCursor_GetCursorPos) - (CALL_SWCUR_GETPOS + 5));
            memcpy(patch + 1, &rel, 4);
            patch[5] = 0x90;
            WriteBytes(CALL_SWCUR_GETPOS, patch, sizeof(patch));
        }
    }
}

BOOL WINAPI DllMain(HINSTANCE hinst, DWORD reason, LPVOID lpvReserved) {
    if (reason == DLL_PROCESS_ATTACH) {
        DisableThreadLibraryCalls(hinst);
    } else if (reason == DLL_PROCESS_DETACH) {
        if (g_cfg_verify_lists && g_log_cs_init) {
            char buf[256];
            _snprintf_s(buf, sizeof(buf), _TRUNCATE,
                "SUMMARY INT: hits=%ld inc=%ld miss=%ld err=%ld | PTR: hits=%ld inc=%ld miss=%ld err=%ld\r\n",
                g_v_int_hits, g_v_int_inc, g_v_int_miss, g_v_int_err,
                g_v_ptr_hits, g_v_ptr_inc, g_v_ptr_miss, g_v_ptr_err);
            AppendVerifyLog(buf);
        }
        if (lpvReserved == nullptr && g_present_thread && g_shutdown_evt) {
            SetEvent(g_shutdown_evt);
            WaitForSingleObject(g_present_thread, 250);
            CloseHandle(g_present_thread);
            g_present_thread = nullptr;
        }
    }
    return TRUE;
}
