#include <sys/inotify.h>
#include <sys/stat.h>
#include <unistd.h>
#include <poll.h>

#include <array>
#include <cerrno>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <string>

int main(int argc, char** argv)
{
    if (argc != 4)
    {
        std::fprintf(stderr, "Usage: direct-path-check ROOT HOST_DEVICE HOST_INODE\n");
        return 2;
    }
    const std::string root(argv[1]);
    struct stat metadata{};
    if (stat(root.c_str(), &metadata) != 0)
    {
        std::perror("stat selected root");
        return 1;
    }
    if (metadata.st_dev != std::strtoull(argv[2], nullptr, 10) ||
        metadata.st_ino != std::strtoull(argv[3], nullptr, 10))
    {
        std::fprintf(stderr, "Sandbox root is not the host filesystem inode\n");
        return 1;
    }

    const auto nested = root + "/nested/deeper";
    const int fd = inotify_init1(IN_NONBLOCK | IN_CLOEXEC);
    if (fd < 0)
    {
        std::perror("inotify_init1");
        return 1;
    }
    // Match the pinned SDK's directory watch mask.
    const auto mask = IN_ATTRIB | IN_CLOSE_WRITE | IN_CREATE | IN_DELETE | IN_DELETE_SELF |
                      IN_EXCL_UNLINK | IN_MOVED_FROM | IN_MOVED_TO | IN_ONLYDIR;
    if (inotify_add_watch(fd, nested.c_str(), mask) < 0)
    {
        std::perror("inotify_add_watch");
        close(fd);
        return 1;
    }
    {
        std::ofstream ready(root + "/watcher-ready");
        ready << "ready\n";
        if (!ready)
        {
            std::fprintf(stderr, "Selected root is not writable\n");
            close(fd);
            return 1;
        }
    }
    pollfd descriptor{fd, POLLIN, 0};
    for (int attempt = 0; attempt < 30; ++attempt)
    {
        const auto result = poll(&descriptor, 1, 1000);
        if (result < 0)
        {
            if (errno == EINTR)
            {
                continue;
            }
            std::perror("poll");
            close(fd);
            return 1;
        }
        if (!result)
        {
            continue;
        }
        alignas(inotify_event) std::array<char, 4096> buffer{};
        const auto size = read(fd, buffer.data(), buffer.size());
        if (size < 0)
        {
            std::perror("read inotify");
            close(fd);
            return 1;
        }
        for (ssize_t offset = 0; offset < size;)
        {
            const auto* event = reinterpret_cast<const inotify_event*>(buffer.data() + offset);
            if ((event->mask & IN_CLOSE_WRITE) && event->len &&
                std::strcmp(event->name, "host-change.txt") == 0)
            {
                std::ifstream file(nested + "/host-change.txt");
                std::string content;
                std::getline(file, content);
                close(fd);
                if (content != "host change")
                {
                    std::fprintf(stderr, "Host-written content is not visible\n");
                    return 1;
                }
                std::puts("Direct host inode, writable root and nested host-change notification verified");
                return 0;
            }
            offset += sizeof(inotify_event) + event->len;
        }
    }
    std::fprintf(stderr, "No notification for the nested host-side write\n");
    close(fd);
    return 1;
}
