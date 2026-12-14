#include "../ports/node-pty/bb10-pty.h"

#include <signal.h>
#include <stdio.h>
#include <sys/select.h>
#include <sys/wait.h>

extern char** environ;

int main(int argc, char** argv) {
    constexpr char message[] = "BB10_PTY_OK";
    constexpr size_t length = sizeof(message) - 1;
    if (argc == 2 && strcmp(argv[1], "--child") == 0) {
        if (!isatty(STDIN_FILENO) || tcgetpgrp(STDIN_FILENO) != getpgrp() ||
            write(STDOUT_FILENO, message, length) != length)
            return 1;
        char reply;
        return read(STDIN_FILENO, &reply, 1) == 1 && reply == '\n' ? 0 : 1;
    }

#if defined(BB10_PROBE_LOG)
    if (!freopen("bb10-pty.log", "w", stdout) ||
        !freopen("bb10-pty-errors.log", "w", stderr))
        return 1;
#endif

    char child_mode[] = "--child";
    char* child_args[] = {_cmdname(nullptr), child_mode, nullptr};
    if (!child_args[0])
        return 1;

    const winsize size{24, 80, 0, 0};
    char name[bb10_pty::kNameSize];
    int master;
    const pid_t child = bb10_pty::Spawn(&master, name, nullptr, &size, "", -1, -1,
                                       child_args, environ);
    if (child == -1) {
        perror("PTY setup");
        return 1;
    }
    fd_set readers;
    FD_ZERO(&readers);
    FD_SET(master, &readers);
    timeval timeout{5, 0};
    char output[length];
    const bool ready = select(master + 1, &readers, nullptr, nullptr, &timeout) > 0;
    const ssize_t received = ready ? read(master, output, sizeof(output)) : -1;
    const char* expected = strrchr(child_args[0], '/');
    expected = expected ? expected + 1 : child_args[0];
    char* foreground = received == length ? bb10_pty::ForegroundProcess(master) : nullptr;
    const bool matched = foreground && strcmp(foreground, expected) == 0 &&
                         memcmp(output, message, length) == 0 &&
                         write(master, "\n", 1) == 1;
    if (!matched)
        fprintf(stderr, "Foreground executable '%s', expected '%s'.\n",
                foreground ? foreground : "(unavailable)", expected);
    free(foreground);
    if (!matched) {
        kill(child, SIGKILL);
    }
    int status;
    pid_t waited;
    do {
        waited = waitpid(child, &status, 0);
    } while (waited == -1 && errno == EINTR);
    close(master);
    if (waited != child || !matched ||
        !WIFEXITED(status) || WEXITSTATUS(status) != 0) {
        fprintf(stderr, "PTY data exchange failed on %s\n", name);
        return 1;
    }
    printf("%s %s\n", message, name);
    return 0;
}
