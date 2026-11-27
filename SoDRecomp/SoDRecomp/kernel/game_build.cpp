#include "stdafx.h"
#include "game_build.h"
#include "hash.h"
#include "text.h"

namespace fs = std::filesystem;

namespace sod::kernel
{

    void SelectBuild(const fs::path& gameRoot)
    {
        std::error_code ec;
        const fs::path xexp = UpdateRoot(gameRoot) / "default.xexp";
        const bool installed = fs::is_regular_file(xexp, ec);
        const char* forced = getenv("SOD_BUILD");
        const bool disc = forced && _stricmp(forced, "disc") == 0;
#if SOD_TU_ONLY
        // Only the title update's code is here: without its default.xexp the image can't be
        // loaded (LoadXex says so), and the base game's can't run.
        const int update = installed ? TitleUpdateNumber(xexp) : 0;
        g_build = { GameVersion::Tu6, SodBuildTu6 };
        if (!update)
        {
            LOGE("Game build: this game was built with the title update, but {} is {}", Utf8(xexp),
                installed ? "another file (SHA-1 " + FileSha1(xexp) + ")" : "missing");
        }
        else
        {
            LOGI("Game build: Title Update {} ({})", update, Utf8(UpdateRoot(gameRoot)));
        }
        (void)disc;
        return;
#elif SOD_HAS_TU6
        const int update = installed && !disc ? TitleUpdateNumber(xexp) : 0;
        if (installed && !disc && !update)
        {
            LOGW("Game build: {} (SHA-1 {}) isn't a title update this build knows; running the base game", Utf8(xexp),
                FileSha1(xexp));
        }
        else if (update)
        {
            g_build = { GameVersion::Tu6, SodBuildTu6 };
            LOGI("Game build: Title Update {} ({})", update, Utf8(UpdateRoot(gameRoot)));
            return;
        }
#else
        // The base game's code only. A title update that is there isn't used: say which one,
        // by its hash, so a report shows whether it is one a build could be made for.
        if (installed)
        {
            const int update = TitleUpdateNumber(xexp);
            if (update)
                LOGW("Game build: Title Update {} is installed, but this game was built without it", update);
            else
                LOGW("Game build: a title update this build doesn't know is installed (default.xexp SHA-1 {}); "
                     "the base game runs", FileSha1(xexp));
        }
#endif
        g_build = { GameVersion::Disc, SodBuildDisc };
        // (Which of the base game's two versions the code is from: game_build.h.)
        LOGI("Game build: base game, version {}{}", BaseAddress(6, 2), installed && disc ? " (SOD_BUILD=disc)" : "");
    }
}
