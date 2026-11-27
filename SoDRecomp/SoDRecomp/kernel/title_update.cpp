#include "stdafx.h"
#include "kernel/title_update.h"
#include "hash.h"

namespace fs = std::filesystem;

namespace sod::kernel
{
    namespace
    {
        // State of Decay's default.xex (XBLA package 584111E8): the one this build's code is
        // recompiled from, version 6 or, in a SOD_BASE_V2 build, version 2 (kernel/game_build.h).
#if SOD_BASE_V2
        constexpr std::string_view kGameXexSha1 = "EDB64FD924D5CCEFAF440A9857DFEAF20A923006";
#else
        constexpr std::string_view kGameXexSha1 = "F75024457E30940E3CC79E0B56F4FA82D06DD039";
#endif
        // The title updates the code can be built for, by their default.xexp's SHA-1 and
        // their number. One so far: Title Update 5 (its package's name; the image's version
        // becomes 0x506), as found in a Russian edition of it. Another default.xexp gives
        // another image: it needs its own config/SoD_tu*.toml and hook addresses.
        struct KnownUpdate
        {
            std::string_view xexpSha1;
            int number;
        };
        constexpr KnownUpdate kKnownUpdates[] = {
            { "C5B829330279B97DF8D5266AD8AEDC60F0DA9CD4", 5 },
        };

        int NumberOf(std::string_view sha1)
        {
            for (const KnownUpdate& update : kKnownUpdates)
            {
                if (sha1 == update.xexpSha1)
                    return update.number;
            }
            return 0;
        }
    }

    fs::path UpdateRoot(const fs::path& gameRoot)
    {
        // Not update/: the launcher's updater empties that at every start.
        return gameRoot.parent_path() / "title_update";
    }

    int TitleUpdateNumber(const fs::path& xexp)
    {
        return NumberOf(FileSha1(xexp));
    }

    int TitleUpdateNumber(std::span<const uint8_t> xexp)
    {
        return NumberOf(Sha1(xexp));
    }

    bool IsGameXex(std::span<const uint8_t> xex)
    {
        return Sha1(xex) == kGameXexSha1;
    }
}
