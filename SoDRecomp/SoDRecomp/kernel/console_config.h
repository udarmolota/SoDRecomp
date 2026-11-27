#pragma once
// The console settings the game reads (XGetLanguage, ExGetXConfigSetting) that come
// from the player's config.toml.
#include "settings.h"

namespace sod::kernel
{
    // The console's language numbers (the Xbox 360 SDK's XC_LANGUAGE_*, as Xenia's
    // XLanguage has them: English 1, German 3, French 4, Spanish 5, Italian 6), in Language's order.
    // The game picks its text by them. (SoD) French: where the install built the Russian text,
    // it takes French's place (kernel/vfs.h, VfsMountRussianText).
    inline constexpr uint32_t kConsoleLanguages[] = { 1, 6, 5, 4, 3 };
    static_assert(std::size(kConsoleLanguages) == size_t(kMaxLanguage) + 1);

    // (SoD) The title update's build, with the Russian edition of the title update (the one
    // the install could build the Russian text from): its English text file holds the Russian
    // text, and its real English is the Australian file. Set once before the game starts
    // (VfsMountRussianText). With it, "Russian" (French in config.toml) runs as English, and
    // English loads the Australian file (kernel/text_db.cpp).
    inline bool g_updateEnglishIsRussian = false;

    // Settings::language as the console's language number.
    inline uint32_t ConsoleLanguage()
    {
        if (g_updateEnglishIsRussian && GetSettings().language == Language::French)
            return kConsoleLanguages[size_t(Language::English)];
        return kConsoleLanguages[size_t(GetSettings().language)];
    }
}
