find_package(PkgConfig REQUIRED)
pkg_check_modules(LibRaw REQUIRED IMPORTED_TARGET libraw)
set(LibRaw_LIBRARIES PkgConfig::LibRaw)
