#include "DolphinFileManager.h"

#include <QCoreApplication>
#include <QDir>
#include <QFile>
#include <QSettings>
#include <QTemporaryDir>

namespace
{
void require(bool condition, const char* message)
{
    if (!condition)
    {
        qFatal("%s", message);
    }
}

void write(const QString& path, const QByteArray& content)
{
    QFile file(path);
    require(file.open(QIODevice::WriteOnly), "Cannot create test metadata");
    require(file.write(content) == content.size(), "Cannot write test metadata");
}

QByteArray read(const QString& path)
{
    QFile file(path);
    require(file.open(QIODevice::ReadOnly), "Cannot read test metadata");
    return file.readAll();
}
}

int main(int argc, char** argv)
{
    QCoreApplication app(argc, argv);
    qputenv("FLATPAK_ID", "nz.mega.MEGAsync");
    QTemporaryDir fixture;
    require(fixture.isValid(), "Cannot create folder fixture");
    const auto folder = fixture.path();
    const auto path = QDir(folder).filePath(QStringLiteral(".directory"));
    const auto brokenIcon =
        QStringLiteral("/app/share/icons/hicolor/256x256/apps/nz.mega.MEGAsync.png");

    DolphinFileManager::changeFolderIcon(folder, brokenIcon);
    require(!QFile::exists(path), "A new sync must retain Dolphin's default folder icon");

    write(path, "# User comment\n[Desktop Entry]\n"
                "Icon=/app/share/icons/hicolor/256x256/apps/nz.mega.MEGAsync.png\n"
                "Comment=Keep this folder description\n"
                "[Dolphin]\nViewMode=1\nSortOrder=1\n");
    DolphinFileManager::changeFolderIcon(folder, brokenIcon);
    {
        QSettings metadata(path, QSettings::IniFormat);
        require(!metadata.contains(QStringLiteral("Desktop Entry/Icon")),
                "The old sandbox-only icon was not removed");
        require(metadata.value(QStringLiteral("Desktop Entry/Comment")).toString() ==
                    QStringLiteral("Keep this folder description"),
                "Folder description changed");
        require(metadata.value(QStringLiteral("Dolphin/ViewMode")).toInt() == 1 &&
                    metadata.value(QStringLiteral("Dolphin/SortOrder")).toInt() == 1,
                "Dolphin view preferences changed");
    }
    const auto cleaned = read(path);
    require(cleaned.contains("# User comment"), "User comment was lost");
    DolphinFileManager::changeFolderIcon(folder, brokenIcon);
    require(read(path) == cleaned, "Repeated sync startup modified clean metadata");

    const QByteArray custom("# Custom folder\n[Desktop Entry]\nIcon=folder-blue\n"
                            "Comment=User choice\n[Dolphin]\nViewMode=2\n");
    write(path, custom);
    DolphinFileManager::changeFolderIcon(folder, brokenIcon);
    require(read(path) == custom, "Sync startup overwrote the user's custom icon");
    DolphinFileManager::changeFolderIcon(folder);
    require(read(path) == custom, "Sync removal overwrote the user's custom icon");

    write(path, "[Desktop Entry]\nIcon=/app/share/icons/hicolor/256x256/apps/nz.mega.MEGAsync.png\n");
    DolphinFileManager::changeFolderIcon(folder);
    {
        QSettings metadata(path, QSettings::IniFormat);
        require(!metadata.contains(QStringLiteral("Desktop Entry/Icon")),
                "Sync removal did not repair the known broken icon");
    }

    write(path, "[Dolphin]\nViewMode=2\n");
    const auto unrelated = read(path);
    DolphinFileManager::changeFolderIcon(folder, brokenIcon);
    require(read(path) == unrelated, "Metadata without an Icon override changed");

    write(path, "# Preserve CRLF\r\n[Desktop Entry]\r\n"
                "Icon=/app/share/icons/hicolor/256x256/apps/nz.mega.MEGAsync.png\r\n"
                "Name[$e]=Keep $HOME\r\n[Other]\r\n"
                "Icon=/app/share/icons/hicolor/256x256/apps/nz.mega.MEGAsync.png");
    DolphinFileManager::changeFolderIcon(folder, brokenIcon);
    require(read(path) ==
                "# Preserve CRLF\r\n[Desktop Entry]\r\n"
                "Name[$e]=Keep $HOME\r\n[Other]\r\n"
                "Icon=/app/share/icons/hicolor/256x256/apps/nz.mega.MEGAsync.png",
            "Cleanup changed unrelated bytes, line endings or another group's Icon");
    qInfo("Folder icon checks passed: default fallback, old override repair, "
          "idempotence and custom metadata preservation");
}
