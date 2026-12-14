cmake_minimum_required(VERSION 3.18)
project(FlatpakFolderIconCheck LANGUAGES CXX)
find_package(Qt6 REQUIRED COMPONENTS Core)
set(platform_dir "${MEGASYNC_SOURCE_DIR}/src/MEGASync/platform/linux")
add_executable(folder-icon-check
    folder-icon-check.cpp
    "${platform_dir}/DolphinFileManager.cpp")
target_include_directories(folder-icon-check PRIVATE "${platform_dir}")
target_link_libraries(folder-icon-check PRIVATE Qt6::Core)
target_compile_features(folder-icon-check PRIVATE cxx_std_17)
enable_testing()
add_test(NAME flatpak-folder-icon COMMAND folder-icon-check)
