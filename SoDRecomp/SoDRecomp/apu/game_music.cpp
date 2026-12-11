// (SoD) A guard in the game's music system (FMOD Event's music engine: fmod_musicsystemi.cpp,
// fmod_compositioncore.cpp in the game's strings).
//
// The function hooked here is a virtual method (slot 1 of the vtable at 0x82164660 in the title
// update's image) that walks a music object's parts: it reads a pointer at object + 0x150, the
// part count at that pointer + 0xC8, then calls a method for each part stored from
// object + 0x258. With no parts it returns 0.
//
// A player's phone (MediaTek MT6897, sod-17, 2026-12-04) crashed in it 42 s into the game,
// 13 s after FMOD's non-blocking loader started: the pointer at + 0x150 was still null and the
// read of the count hit guest address 0xC8. Most likely the music asked about an object whose
// data hadn't loaded yet. Here a null pointer counts as no parts: the function's own way out
// for that case. It is logged, as it shouldn't happen.
#include "stdafx.h"
#include "kernel/function.h"
#include "kernel/game_build.h"

namespace
{
    // object + 0x150: the parts' table (its count at + 0xC8).
    constexpr uint32_t kPartsOffset = 0x150;

    void MusicPartsHook(PPCContext& ctx, uint8_t* base, PPCFunc* original)
    {
        const uint32_t object = ctx.r4.u32;
        if (object && !PPC_LOAD_U32(object + kPartsOffset))
        {
            static std::atomic<uint32_t> s_count{ 0 };
            const uint32_t n = ++s_count;
            if (n <= 3 || n % 1000 == 0)
                LOGW("Game music: an object without its parts' table ({:08X}, lr {:08X}): skipped (#{})", object,
                    uint32_t(ctx.lr), n);
            ctx.r3.u64 = 0;
            return;
        }
        original(ctx, base);
    }
}

// Version 6, the title update, version 2 (scripts/match_build.py: the same code in each).
GAME_HOOK(sub_83730CA8, tu6_sub_837668C8, sub_8372FF50, MusicPartsHook)
