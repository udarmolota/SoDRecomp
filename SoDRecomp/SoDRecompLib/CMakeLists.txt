# The recompiled game code (generated into SOD_PPC_DIR by XenonRecomp with config/SoD.toml),
# and the title update's (SOD_PPC_TU6_DIR, scripts/recomp_tu.py) when it was generated.
project(SoDRecompLib CXX)

# One library per build. Each sees only its own generated headers; build_info.cpp
# describes the build to the runtime (build_info.h).
function(sod_recomp_library target dir info mappings)
    file(GLOB sources CONFIGURE_DEPENDS
        ${dir}/ppc_recomp.*.cpp
        ${dir}/ppc_func_mapping.cpp)

    add_library(${target} STATIC ${sources} ${CMAKE_CURRENT_SOURCE_DIR}/build_info.cpp)

    target_include_directories(${target} PRIVATE
        ${dir}
        ${XENON_ROOT}/thirdparty/simde)

    target_compile_definitions(${target} PRIVATE
        SOD_BUILD_INFO=${info}
        SOD_BUILD_MAPPINGS=${mappings})

    target_compile_options(${target} PRIVATE
        -fno-strict-aliasing
        /fp:strict
        -Wno-unused-label
        -Wno-unused-variable
        -Wno-unused-but-set-variable
        /FI${CMAKE_CURRENT_SOURCE_DIR}/mmio_hook.h)

    target_precompile_headers(${target} PRIVATE ${dir}/ppc_recomp_shared.h)
endfunction()

sod_recomp_library(SoDRecompLib ${SOD_PPC_DIR} SodBuildDisc PPCFuncMappings)

# The runtime builds on the disc's generated headers (ppc_context.h; the
# per-build values come from build_info.h).
target_include_directories(SoDRecompLib PUBLIC
    ${SOD_PPC_DIR}
    ${XENON_ROOT}/thirdparty/simde
    ${CMAKE_CURRENT_SOURCE_DIR})

if (SOD_BASE_V2)
    # Version 2 of the base game (SOD_PPC_DIR is its code): no title update's build beside it.
    target_compile_definitions(SoDRecompLib INTERFACE SOD_BASE_V2=1)
    message(STATUS "Base game: version 2 (${SOD_PPC_DIR}); no title update build")
elseif (EXISTS ${SOD_PPC_TU6_DIR}/ppc_func_mapping.cpp)
    sod_recomp_library(SoDRecompLibTU6 ${SOD_PPC_TU6_DIR} SodBuildTu6 PPCFuncMappings_tu6)
    target_link_libraries(SoDRecompLib INTERFACE SoDRecompLibTU6)
    target_compile_definitions(SoDRecompLib INTERFACE SOD_HAS_TU6=1)
    message(STATUS "Title update build: ${SOD_PPC_TU6_DIR}")
else()
    message(STATUS "Title update build: not generated (scripts/recomp_tu.py)")
endif()
