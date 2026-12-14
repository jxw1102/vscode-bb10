#ifndef ELECTRON_BB10_NODE_PTY_H
#define ELECTRON_BB10_NODE_PTY_H

#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <process.h>
#include <signal.h>
#include <spawn.h>
#include <stddef.h>
#include <stdio.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/wait.h>
#include <termios.h>
#include <unistd.h>

#include <string>
#include <vector>

namespace bb10_pty {

constexpr auto kNameSize = sizeof("/dev/ttyp0");

inline char* ForegroundProcess(int master) {
    const pid_t foreground = tcgetpgrp(master);
    if (foreground <= 0)
        return nullptr;

    char process[sizeof("/proc//exefile") + 3 * sizeof(pid_t)];
    snprintf(process, sizeof(process), "/proc/%ld/exefile",
             static_cast<long>(foreground));
    const int fd = open(process, O_RDONLY | O_CLOEXEC);
    if (fd == -1)
        return nullptr;

    char executable[PATH_MAX];
    ssize_t length;
    do {
        length = read(fd, executable, sizeof(executable) - 1);
    } while (length < 0 && errno == EINTR);
    close(fd);
    if (length <= 0 ||
        (length == sizeof(executable) - 1 && !memchr(executable, '\0', length)))
        return nullptr;
    executable[length] = '\0';
    executable[strcspn(executable, "\r\n")] = '\0';

    const char* slash = strrchr(executable, '/');
    const char* name = slash ? slash + 1 : executable;
    return *name ? strdup(name) : nullptr;
}

inline int Open(int* master, int* slave, char (&name)[kNameSize],
                const termios* term, const winsize* size) {
    constexpr char groups[] = "pqrstuvwxyzPQRST";
    constexpr char slots[] = "0123456789abcdef";
    constexpr int flags = O_RDWR | O_NOCTTY | O_CLOEXEC;
    int last_error = ENOENT;

    for (const char* group = groups; *group; ++group) {
        for (const char* slot = slots; *slot; ++slot) {
            char controller[] = "/dev/ptyp0";
            controller[8] = *group;
            controller[9] = *slot;
            int controller_fd = open(controller, flags);
            if (controller_fd == -1) {
                if (errno != ENOENT) {
                    last_error = errno;
                }
                continue;
            }

            char worker[] = "/dev/ttyp0";
            worker[8] = *group;
            worker[9] = *slot;
            int worker_fd = open(worker, flags);
            if (worker_fd == -1) {
                last_error = errno;
                close(controller_fd);
                continue;
            }

            if ((term && tcsetattr(worker_fd, TCSANOW, term) == -1) ||
                (size && ioctl(worker_fd, TIOCSWINSZ, size) == -1)) {
                const int error = errno;
                close(worker_fd);
                close(controller_fd);
                errno = error;
                return -1;
            }

            memcpy(name, worker, sizeof(worker));
            *master = controller_fd;
            *slave = worker_fd;
            return 0;
        }
    }

    errno = last_error;
    return -1;
}

inline pid_t Spawn(int* master, char (&name)[kNameSize], const termios* term,
                   const winsize* size, const char* cwd, int uid, int gid,
                   char* const argv[], char* const env[]) {
    const char* executable = _cmdname(nullptr);
    const char* basename = executable ? strrchr(executable, '/') : nullptr;
    if (!basename || executable[0] != '/') {
        errno = ENOENT;
        return -1;
    }
    std::string helper(executable, basename + 1);
    helper += "bin/bb10-spawn-helper";
    std::string uid_arg = uid == -1 ? "" : std::to_string(uid);
    std::string gid_arg = gid == -1 ? "" : std::to_string(gid);
    char mode[] = "--pty-spawn";
    std::vector<char*> command = {
        helper.data(), mode, const_cast<char*>(cwd), uid_arg.data(), gid_arg.data()
    };
    for (size_t arg = 0; argv[arg]; ++arg)
        command.push_back(argv[arg]);
    command.push_back(nullptr);

    int slave;
    if (Open(master, &slave, name, term, size) == -1) {
        return -1;
    }

    int status_pipe[2];
    if (pipe(status_pipe) == -1) {
        const int error = errno;
        close(slave);
        close(*master);
        errno = error;
        return -1;
    }

    // The helper marks descriptor 3 close-on-exec and sends errno there
    // if it cannot configure the terminal or start the requested shell.
    const int descriptors[] = {slave, slave, slave, status_pipe[1]};
    struct inheritance inherit = {};
    inherit.flags = SPAWN_SETSID | SPAWN_SETSIGDEF | SPAWN_SETSIGMASK;
    sigemptyset(&inherit.sigmask);
    sigfillset(&inherit.sigdefault);
    sigdelset(&inherit.sigdefault, SIGKILL);
    sigdelset(&inherit.sigdefault, SIGSTOP);
    pid_t child = -1;
    if (fcntl(status_pipe[0], F_SETFD, FD_CLOEXEC) == 0 &&
        fcntl(status_pipe[1], F_SETFD, FD_CLOEXEC) == 0) {
        child = spawn(helper.c_str(), 4, descriptors, &inherit,
                      command.data(), env);
    }
    int error = errno;
    close(status_pipe[1]);
    close(slave);
    if (child != -1) {
        ssize_t bytes;
        do {
            bytes = read(status_pipe[0], &error, sizeof(error));
        } while (bytes < 0 && errno == EINTR);
        if (bytes != 0) {
            if (bytes != sizeof(error)) {
                error = bytes < 0 ? errno : EIO;
                kill(child, SIGKILL);
            }
            while (waitpid(child, nullptr, 0) == -1 && errno == EINTR) {
            }
            child = -1;
        }
    }
    close(status_pipe[0]);
    if (child == -1) {
        close(*master);
        errno = error;
    }
    return child;
}

}  // namespace bb10_pty

#endif
