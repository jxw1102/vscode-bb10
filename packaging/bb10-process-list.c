/* Read the Code - OSS process tree from BlackBerry 10 procfs. */

#include <devctl.h>
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/mman.h>
#include <sys/procfs.h>
#include <time.h>
#include <unistd.h>

struct process {
    procfs_info info;
    struct timespec sampled_at;
    bool selected;
};

static pid_t parse_pid(const char *text)
{
    if (*text < '1' || *text > '9')
        return -1;
    char *end;
    errno = 0;
    long value = strtol(text, &end, 10);
    if (errno || *end || value <= 0 || value > INT_MAX)
        return -1;
    return (pid_t)value;
}

static int open_proc(pid_t pid, const char *entry)
{
    char path[64];
    snprintf(path, sizeof(path), "/proc/%d/%s", (int)pid, entry);
    return open(path, O_RDONLY | O_CLOEXEC);
}

static bool read_info(int fd, procfs_info *info)
{
    return devctl(fd, DCMD_PROC_INFO, info, sizeof(*info), NULL) == EOK;
}

static bool collect_processes(struct process **processes, size_t *count)
{
    DIR *directory = opendir("/proc");
    if (!directory)
        return false;

    size_t capacity = 0;
    const pid_t self = getpid();
    for (struct dirent *entry; (entry = readdir(directory)) != NULL;) {
        pid_t pid = parse_pid(entry->d_name);
        if (pid <= 0 || pid == self)
            continue;
        int fd = open_proc(pid, "as");
        if (fd < 0)
            continue;
        procfs_info info;
        struct timespec sampled_at;
        bool readable = read_info(fd, &info) &&
                        clock_gettime(CLOCK_MONOTONIC, &sampled_at) == 0;
        close(fd);
        if (!readable || info.pid != pid)
            continue;
        if (*count == capacity) {
            if (capacity > SIZE_MAX / 2 / sizeof(**processes)) {
                closedir(directory);
                return false;
            }
            capacity = capacity ? capacity * 2 : 32;
            struct process *grown = realloc(*processes, capacity * sizeof(**processes));
            if (!grown) {
                closedir(directory);
                return false;
            }
            *processes = grown;
        }
        (*processes)[(*count)++] = (struct process){
            .info = info,
            .sampled_at = sampled_at,
            .selected = false,
        };
    }
    closedir(directory);
    return true;
}

static uint64_t resident_bytes(int fd)
{
    enum { extra_mappings = 32 };
    for (unsigned attempt = 0; attempt < 3; ++attempt) {
        int count = 0;
        if (devctl(fd, DCMD_PROC_PAGEDATA, NULL, 0, &count) != EOK ||
            count < 0 ||
            count > INT_MAX / (int)sizeof(procfs_mapinfo) - extra_mappings)
            return 0;
        int capacity = count + extra_mappings;
        size_t bytes = (size_t)capacity * sizeof(procfs_mapinfo);
        procfs_mapinfo *pages = malloc(bytes);
        if (!pages)
            return 0;
        int error = devctl(fd, DCMD_PROC_PAGEDATA, pages, bytes, &count);
        if (error == ENOSPC || (error == EOK && count >= capacity)) {
            free(pages);
            continue;
        }
        uint64_t resident = 0;
        if (error == EOK && count >= 0) {
            for (int i = 0; i < count; ++i) {
                if (pages[i].flags & PG_HWMAPPED)
                    resident += pages[i].size;
            }
        }
        free(pages);
        return resident;
    }
    return 0;
}

static void write_command(pid_t pid)
{
    char command[8192];
    ssize_t length = 0;
    int fd = open_proc(pid, "cmdline");
    if (fd >= 0) {
        length = read(fd, command, sizeof(command));
        close(fd);
    }
    if (length <= 0) {
        fd = open_proc(pid, "exefile");
        if (fd >= 0) {
            length = read(fd, command, sizeof(command));
            close(fd);
        }
    }
    putchar('"');
    while (length > 0) {
        unsigned char end = (unsigned char)command[length - 1];
        if (end != '\0' && end != '\n' && end != '\r')
            break;
        --length;
    }
    for (ssize_t i = 0; i < length; ++i) {
        unsigned char ch = (unsigned char)command[i];
        if (ch == '\0')
            putchar(' ');
        else if (ch == '"' || ch == '\\') {
            putchar('\\');
            putchar(ch);
        } else if (ch < 32)
            printf("\\u%04x", (unsigned)ch);
        else
            putchar(ch);
    }
    putchar('"');
}

static bool select_tree(struct process *processes, size_t count, pid_t root)
{
    bool found = false;
    for (size_t i = 0; i < count; ++i) {
        if (processes[i].info.pid == root) {
            processes[i].selected = true;
            found = true;
            break;
        }
    }
    if (!found)
        return false;

    bool added;
    do {
        added = false;
        for (size_t i = 0; i < count; ++i) {
            if (processes[i].selected)
                continue;
            for (size_t parent = 0; parent < count; ++parent) {
                if (processes[parent].selected &&
                    processes[parent].info.pid == processes[i].info.parent &&
                    processes[parent].info.start_time <= processes[i].info.start_time) {
                    processes[i].selected = true;
                    added = true;
                    break;
                }
            }
        }
    } while (added);
    return true;
}

int main(int argc, char **argv)
{
    const pid_t root = argc == 2 ? parse_pid(argv[1]) : -1;
    if (root <= 0) {
        fputs("Expected a root process ID.\n", stderr);
        return 2;
    }

    struct process *processes = NULL;
    size_t count = 0;
    if (!collect_processes(&processes, &count) ||
        !select_tree(processes, count, root)) {
        free(processes);
        fputs("Could not read the root process.\n", stderr);
        return 1;
    }

    struct timespec delay = {.tv_sec = 1, .tv_nsec = 0};
    while (nanosleep(&delay, &delay) != 0 && errno == EINTR) {}

    bool first = true;
    putchar('[');
    for (size_t i = 0; i < count; ++i) {
        if (!processes[i].selected)
            continue;
        const procfs_info *previous = &processes[i].info;
        const pid_t pid = previous->pid;
        int fd = open_proc(pid, "as");
        if (fd < 0)
            continue;
        procfs_info current;
        struct timespec finish;
        if (!read_info(fd, &current) || current.start_time != previous->start_time ||
            clock_gettime(CLOCK_MONOTONIC, &finish) != 0) {
            close(fd);
            continue;
        }
        uint64_t memory = resident_bytes(fd);
        close(fd);
        const struct timespec start = processes[i].sampled_at;
        double elapsed = (finish.tv_sec - start.tv_sec) +
                         (finish.tv_nsec - start.tv_nsec) / 1e9;
        uint64_t before = previous->utime + previous->stime;
        uint64_t after = current.utime + current.stime;
        double load = elapsed > 0 && after >= before ? (after - before) / elapsed / 1e7 : 0;
        printf("%s{\"pid\":%d,\"ppid\":%d,\"load\":%.3f,\"mem\":%llu,\"cmd\":",
               first ? "" : ",", (int)pid, (int)current.parent, load,
               (unsigned long long)memory);
        write_command(pid);
        putchar('}');
        first = false;
    }
    puts("]");
    free(processes);
    return ferror(stdout) ? 1 : 0;
}
