#pragma once
// Which build of the game runs: the base executable's (the XBLA package's default.xex),
// or the title update's (that default.xex with title_update/default.xexp applied).
// Breakdown and Lifeline need the title update: its code holds those modes, and only it
// looks for the DLC packages; the story runs on either.
//
// On a PC both are recompiled into this executable when the title update's code was
// generated (SOD_HAS_TU6), and the player's files pick one at startup. The names come from
// DAORecomp, whose update is its Title Update 6: "tu6" here is State of Decay's one title
// update (Title Update 5 by its package's name, version 0x506).
//
// The base game itself exists in two versions: 0.0.0.6 (the package 83B728DD..., media ID
// 25FA348E: "disc" below, config/SoD.toml) and 0.0.0.2 (575B340E..., media ID 6F32E742:
// "v2", config/SoD_v2.toml). They share all but about 130 of their 67,600 functions, at
// other addresses, and every function hooked here is the same code in both. An executable
// holds one of them: SOD_BASE_V2 is the build from version 2's code, where the base game's
// names and addresses are version 2's. The title update is version 6's: there is no build
// of it for version 2.
#include <build_info.h>

#include "kernel/title_update.h"

namespace sod::kernel
{
    enum class GameVersion
    {
        Disc,
        Tu6,
    };

    // SOD_TU_ONLY (XDroid360's phone build): the executable holds only the title update's
    // code, with the base build's names (sub_..., no tu6_ prefix), and runs nothing else. The
    // phone translates the base executable's or the title update's code, not both.
    struct GameBuild
    {
#if SOD_TU_ONLY
        GameVersion version = GameVersion::Tu6;
        SodBuildInfo info = SodBuildTu6;
#else
        GameVersion version = GameVersion::Disc;
        SodBuildInfo info = SodBuildDisc;
#endif
    };

    // Set once by SelectBuild, before the guest starts.
    inline GameBuild g_build;

    // Chooses the title update's build when it's compiled in and the title update is
    // installed (or SOD_BUILD=disc forces the base one). Call before g_memory.Init.
    void SelectBuild(const std::filesystem::path& gameRoot);

    // Whether the title update's code runs.
    inline bool IsTitleUpdate() noexcept
    {
        return g_build.version != GameVersion::Disc;
    }

    // An address in the base game (function or data), by its version: for what only the base
    // game's build uses.
    constexpr uint32_t BaseAddress([[maybe_unused]] uint32_t disc, [[maybe_unused]] uint32_t v2) noexcept
    {
#if SOD_BASE_V2
        return v2;
#else
        return disc;
#endif
    }

    // A guest address (function or data) that differs between the builds. (v2 last, and 0
    // where version 2 has no use for it: the title update came first.)
    struct GameAddress
    {
        uint32_t disc;
        uint32_t tu6;
        uint32_t v2 = 0;

        uint32_t Get() const noexcept
        {
            return IsTitleUpdate() ? tu6 : BaseAddress(disc, v2);
        }
    };
}

#if SOD_BASE_V2 && (SOD_HAS_TU6 || SOD_TU_ONLY)
#error "The title update is version 6's: a version 2 build (SOD_BASE_V2) holds the base game only."
#endif

// Hooks a function of every build with one body: hook(ctx, base, original), where
// original is the recompiled function (__imp__<name>). The title update's name carries
// the prefix of its generated code; version 2's is plain, as it never shares an executable
// with version 6's, e.g.
//   GAME_HOOK(sub_8375C450, tu6_sub_83792040, sub_8375B6B8, FenceWaitStepHook)
// (GAME_HOOK_ONE expands its name first: under SOD_TU_ONLY, tu6_sub_X is a macro for
// sub_X, from the tu6_names.h the build generates.)
// GAME_HOOK_DISC hooks a function only the base game's build has a hook for (in both of
// its versions): nothing under SOD_TU_ONLY, where that function isn't in the executable.
// GAME_HOOK_TU hooks one only the title update's build has a hook for: nothing where its
// code isn't compiled in.
#define GAME_HOOK_ONE_IMPL(name, hook)   \
    extern "C" PPC_FUNC(__imp__##name);  \
    PPC_FUNC(name)                       \
    {                                    \
        hook(ctx, base, __imp__##name);  \
    }
#define GAME_HOOK_ONE(name, hook) GAME_HOOK_ONE_IMPL(name, hook)
#if SOD_BASE_V2
#define GAME_HOOK(disc, tu6, v2, hook) GAME_HOOK_ONE(v2, hook)
#define GAME_HOOK_DISC(disc, v2, hook) GAME_HOOK_ONE(v2, hook)
#define GAME_HOOK_TU(tu6, hook)
#elif SOD_TU_ONLY
#define GAME_HOOK(disc, tu6, v2, hook) GAME_HOOK_ONE(tu6, hook)
#define GAME_HOOK_DISC(disc, v2, hook)
#define GAME_HOOK_TU(tu6, hook) GAME_HOOK_ONE(tu6, hook)
#elif SOD_HAS_TU6
#define GAME_HOOK(disc, tu6, v2, hook) GAME_HOOK_ONE(disc, hook) GAME_HOOK_ONE(tu6, hook)
#define GAME_HOOK_DISC(disc, v2, hook) GAME_HOOK_ONE(disc, hook)
#define GAME_HOOK_TU(tu6, hook) GAME_HOOK_ONE(tu6, hook)
#else
#define GAME_HOOK(disc, tu6, v2, hook) GAME_HOOK_ONE(disc, hook)
#define GAME_HOOK_DISC(disc, v2, hook) GAME_HOOK_ONE(disc, hook)
#define GAME_HOOK_TU(tu6, hook)
#endif
